# Distinguishing Java Declared Type from Object Runtime Type

In Java, a variable has a **declared type** and the object the variable references has a **runtime type**. These two types can differ when using inheritance and polymorphism.

For example:

~~~java
Animal animal = new Dog();
~~~

- The declared type of the `animal` variable is `Animal`. The compiler uses this type to check which methods and fields code is allowed to access.
- The runtime type of the object is `Dog`. The JVM uses the runtime type when performing dynamic method dispatch, and Jackson typically relies on the runtime type to serialize values under its default dynamic typing mechanism.

This distinction is critical when working with Jackson. Serialization can see subclass properties, but during deserialization from JSON back to a parent type or interface, Jackson needs to know which subclass to instantiate. Plain JSON only contains field names and values; it does not automatically carry the Java class information to instantiate.

## 1. Declared Type and Runtime Type in Java

### 1.1. Declared Type

The declared type is the type written when declaring a variable, parameter, field, or return type:

~~~java
Animal animal;
List<Animal> animals;
void feed(Animal animal) { }
Animal findAnimal() { ... }
~~~

This type determines:
- Which methods and fields the compiler allows accessing.
- Which method overload is selected at compile time.
- The data type the API exposes to callers.
- Static type checks and valid conversions.

If `Animal` only declares `makeSound()`, code using the `animal` variable can call `makeSound()`. If `Dog` has a `fetch()` method that `Animal` does not declare, the compiler will not allow calling it directly:

~~~java
Animal animal = new Dog();

// Valid if makeSound() is declared in Animal.
animal.makeSound();

// Does not compile if fetch() only exists in Dog.
// animal.fetch();
~~~

To call `Dog`-specific methods, a safe type check or cast is required.

### 1.2. Runtime Type of an Object

The runtime type is the class of the instance created at runtime:

~~~java
Animal animal = new Dog();

System.out.println(animal.getClass().getName());
~~~

The output is the `Dog` class name (including its package when printed via `getName()`).

A parent-type variable can reference multiple subtypes:

~~~java
Animal first = new Dog();
Animal second = new Cat();
~~~

Both variables share the declared type `Animal`, while their runtime types are `Dog` and `Cat`, respectively.

### 1.3. Dynamic Method Dispatch

When calling an overridden instance method, the JVM selects the implementation based on the object's runtime type:

~~~java
abstract class Animal {
    public abstract String makeSound();
}

class Dog extends Animal {
    @Override
    public String makeSound() {
        return "Woof";
    }

    public void fetch() {
        System.out.println("Dog fetches the ball");
    }
}

class Cat extends Animal {
    @Override
    public String makeSound() {
        return "Meow";
    }
}
~~~

~~~java
Animal animal = new Dog();

System.out.println(animal.makeSound());
~~~

The output is `Woof`, because the actual object is a `Dog`. The compiler verifies that `makeSound()` exists in `Animal`; the JVM invokes `Dog`'s overridden implementation.

This is polymorphism in Java: code can operate through the parent type while actual behavior comes from the subclass.

### 1.4. Fields and Static Methods Do Not Have Dynamic Dispatch Like Instance Methods

Do not generalize dynamic dispatch to all class members. Hidden fields (field hiding) and static methods are resolved by the reference/declared type at compile time, not by runtime type like overridden instance methods.

~~~java
class Parent {
    public String label = "parent";

    public static String category() {
        return "Parent";
    }
}

class Child extends Parent {
    public String label = "child";

    public static String category() {
        return "Child";
    }
}
~~~

~~~java
Parent value = new Child();

System.out.println(value.label);
System.out.println(value.category());
~~~

These expressions resolve against `Parent` and print `Parent`'s values. Therefore, when explaining polymorphism, be clear that you are referring to overridden instance methods.

## 2. Declared Type and Runtime Type During Jackson Serialization

Jackson Databind normally uses the runtime type to find the appropriate serializer when serializing an object under default dynamic typing.

For example:

~~~java
abstract class Animal {
    private String name;

    public Animal() {
    }

    public Animal(String name) {
        this.name = name;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }
}

class Dog extends Animal {
    private boolean trained;

    public Dog() {
    }

    public Dog(String name, boolean trained) {
        super(name);
        this.trained = trained;
    }

    public boolean isTrained() {
        return trained;
    }

    public void setTrained(boolean trained) {
        this.trained = trained;
    }
}
~~~

A variable declared with the parent type holding a `Dog` object:

~~~java
Animal animal = new Dog("Milo", true);

ObjectMapper mapper = new ObjectMapper();
String json = mapper.writeValueAsString(animal);

System.out.println(json);
~~~

With standard dynamic serialization configuration, the JSON can contain both the inherited property `name` and `Dog`'s own property `trained`:

~~~json
{
  "name": "Milo",
  "trained": true
}
~~~

This shows that the declared type `Animal` does not necessarily restrict the output to only `Animal`'s properties. Jackson can recognize the actual object as `Dog` and use `Dog`'s serializer.

### 2.1. Properties Whose Declared Type Is a Parent Class

Consider another object:

~~~java
public class Zoo {
    private Animal resident;

    public Animal getResident() {
        return resident;
    }

    public void setResident(Animal resident) {
        this.resident = resident;
    }
}
~~~

Assign a `Dog` object:

~~~java
Zoo zoo = new Zoo();
zoo.setResident(new Dog("Milo", true));

String json = mapper.writeValueAsString(zoo);
~~~

Under standard dynamic typing, Jackson can serialize `resident` according to its runtime type `Dog` and write the properties `Dog` exposes.

This allows a field with a parent type to hold multiple kinds of child objects. However, having extra subclass properties in the JSON output does not mean Jackson recorded information to identify the subclass when reading it back.

### 2.2. Serialization Does Not Automatically Guarantee Round-Trip

Suppose the serialized JSON is:

~~~json
{
  "name": "Milo",
  "trained": true
}
~~~

If read back with the parent type:

~~~java
Animal restored = mapper.readValue(json, Animal.class);
~~~

Jackson lacks enough information to know whether to instantiate `Dog` or another subclass. `Animal` is abstract and cannot be instantiated directly. Even if `Animal` were a concrete class, Jackson would not automatically infer that the original object was a `Dog` solely from the presence of the `trained` property.

Successful serialization and deserialization back into the right subtype are two separate requirements.

If a round-trip through a parent class/interface is needed, the JSON must carry type information, or the application must provide another subtype selection rule.

## 3. Jackson Deserialization Needs a Target Type

### 3.1. Reading into a Known Concrete Type

If the caller knows the exact target type is `Dog`, no discriminator is needed:

~~~java
Dog dog = mapper.readValue(json, Dog.class);
~~~

Jackson instantiates `Dog` and maps the corresponding properties. This is the simple case because the desired runtime type is supplied via the target type.

### 3.2. Reading into a Parent Class or Interface

If the caller only knows the `Animal` type:

~~~java
Animal animal = mapper.readValue(json, Animal.class);
~~~

Jackson needs to know which concrete class to instantiate. If `Animal` is an abstract class or interface, the mapper cannot instantiate it from the declared type alone.

Common solutions:
- Add a discriminator to JSON using `@JsonTypeInfo`.
- Register subtypes and use logical type names.
- Use a custom deserializer or abstract type mapping when custom rules apply.
- Read into a `JsonNode` and decide the target class based on the data.
- If the contract already specifies a concrete class, call `readValue` with that class.

Do not assume Jackson will automatically pick a subtype based on subclass-specific property names. Inferring types from field presence can be ambiguous and fragile as schemas evolve.

## 4. Using @JsonTypeInfo to Preserve Subtype Information

A common way to deserialize polymorphically is adding a discriminator property to the JSON. Jackson uses that value to select the subclass.

~~~java
import com.fasterxml.jackson.annotation.JsonSubTypes;
import com.fasterxml.jackson.annotation.JsonTypeInfo;

@JsonTypeInfo(
        use = JsonTypeInfo.Id.NAME,
        include = JsonTypeInfo.As.PROPERTY,
        property = "kind"
)
@JsonSubTypes({
        @JsonSubTypes.Type(value = Dog.class, name = "dog"),
        @JsonSubTypes.Type(value = Cat.class, name = "cat")
})
public abstract class Animal {
    private String name;

    public Animal() {
    }

    public Animal(String name) {
        this.name = name;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }
}
~~~

Subclasses:

~~~java
public class Dog extends Animal {
    private boolean trained;

    public Dog() {
    }

    public Dog(String name, boolean trained) {
        super(name);
        this.trained = trained;
    }

    public boolean isTrained() {
        return trained;
    }

    public void setTrained(boolean trained) {
        this.trained = trained;
    }
}
~~~

~~~java
public class Cat extends Animal {
    private int lives;

    public Cat() {
    }

    public Cat(String name, int lives) {
        super(name);
        this.lives = lives;
    }

    public int getLives() {
        return lives;
    }

    public void setLives(int lives) {
        this.lives = lives;
    }
}
~~~

When serializing `Dog` through a variable of type `Animal`:

~~~java
Animal animal = new Dog("Milo", true);
String json = mapper.writeValueAsString(animal);
~~~

The JSON can carry the discriminator:

~~~json
{
  "kind": "dog",
  "name": "Milo",
  "trained": true
}
~~~

When reading:

~~~java
Animal restored = mapper.readValue(json, Animal.class);

System.out.println(restored.getClass().getSimpleName());
~~~

Jackson reads `kind = dog`, finds the registered `Dog` subtype, and instantiates a `Dog` object. The caller still receives the declared type `Animal`, but the actual object after reading is `Dog`.

### 4.1. Id.NAME and Logical Subtype Names

`JsonTypeInfo.Id.NAME` uses a logical name such as `dog` or `cat` instead of a full class name.

Subtypes can be declared directly in `@JsonSubTypes` or by placing `@JsonTypeName` on the subclass:

~~~java
@JsonTypeName("dog")
public class Dog extends Animal {
    // Dog's properties.
}
~~~

The logical type name is part of the JSON contract. Choose stable, understandable names that are not coupled to internal application packages.

If a class is refactored or moved to another package, JSON can still keep `kind = dog` as long as the subtype mapping continues to register that name.

### 4.2. include = As.PROPERTY

With `As.PROPERTY`, the discriminator is represented as a property inside the JSON object:

~~~json
{
  "kind": "cat",
  "name": "Mimi",
  "lives": 9
}
~~~

Jackson uses `kind` to select `Cat`. By default, the discriminator serves subtype selection and is not necessarily assigned to a Java field of the same name.

If the application needs to keep the discriminator as a regular data property, consider the `visible` attribute of `@JsonTypeInfo`. Only enable it if the model truly needs to access that value; otherwise, letting Jackson manage the metadata is simpler.

### 4.3. Placing Type Metadata on the Parent Class or Property

`@JsonTypeInfo` can be placed on a base class/interface so that subtypes of that type share the same policy.

It can also be placed on a specific property:

~~~java
public class EventEnvelope {

    @JsonTypeInfo(
            use = JsonTypeInfo.Id.NAME,
            include = JsonTypeInfo.As.PROPERTY,
            property = "eventType"
    )
    @JsonSubTypes({
            @JsonSubTypes.Type(value = UserCreated.class, name = "user-created"),
            @JsonSubTypes.Type(value = UserDeleted.class, name = "user-deleted")
    })
    private DomainEvent event;

    // Getters and setters.
}
~~~

Placing it on a property is useful when only one branch of an object graph needs polymorphism. Ensure the subtypes are registered within the scope of that metadata.

## 5. Distinguishing Declared Types in Collections and Generics

A collection can be declared with a parent type:

~~~java
List<Animal> animals = new ArrayList<>();
animals.add(new Dog("Milo", true));
animals.add(new Cat("Mimi", 9));
~~~

The declared type of the collection is `List<Animal>`. The runtime types of the individual elements are `Dog` and `Cat`, respectively.

When serializing, Jackson can use the runtime type of each element under default dynamic typing. If deserializing back to `List<Animal>` is needed, each element must carry subtype information or have a specific type selection mechanism.

~~~java
String json = mapper.writeValueAsString(animals);
~~~

To read generic types, use `TypeReference`:

~~~java
List<Animal> restored = mapper.readValue(
        json,
        new TypeReference<List<Animal>>() {}
);
~~~

`TypeReference` retains the generic type information `List<Animal>` so Jackson knows the root is a collection and the element declared type is `Animal`.

However, `TypeReference` does not by itself tell Jackson whether each element is a `Dog` or `Cat`. Subtype information must still come from `@JsonTypeInfo`, a custom deserializer, or another application rule.

Example JSON with a discriminator per element:

~~~json
[
  {
    "kind": "dog",
    "name": "Milo",
    "trained": true
  },
  {
    "kind": "cat",
    "name": "Mimi",
    "lives": 9
  }
]
~~~

Jackson can read this into `List<Animal>` with the first element as `Dog` and the second as `Cat` when the subtype mapping is declared.

## 6. Declared Type Can Control Serialization When Using Static Typing

By default, Jackson usually uses dynamic typing to find the serializer matching the runtime object. However, an application can request serializer selection based on the declared type.

For example:

~~~java
public class Zoo {
    @JsonSerialize(typing = JsonSerialize.Typing.STATIC)
    private Animal resident;

    public Animal getResident() {
        return resident;
    }

    public void setResident(Animal resident) {
        this.resident = resident;
    }
}
~~~

With static typing, Jackson resolves the serializer according to the property's declared type `Animal`. Properties that only exist on `Dog` may not appear in the output, depending on the specific serializer and configuration.

A mapper-level option is `MapperFeature.USE_STATIC_TYPING`. When enabled, Jackson prefers the declared type in applicable cases rather than automatically choosing the serializer from the runtime type.

~~~java
ObjectMapper mapper = JsonMapper.builder()
        .enable(MapperFeature.USE_STATIC_TYPING)
        .build();
~~~

Static typing can be useful when you want output to conform to a stable base type contract. However, check its impact on interfaces/abstract types, custom serializers, generic types, and type metadata. Do not enable global static typing just to address a single property if an annotation or narrowly configured writer is sufficient.

### 6.1. @JsonSerialize(as = ...) and Specified Serialization Types

The `JsonSerialize` annotation has an `as` attribute to instruct Jackson to view a value through a specific type during serialization:

~~~java
@JsonSerialize(as = Animal.class)
private Animal resident;
~~~

This declaration can constrain the selected serializer to the specified type. The outcome depends on the type, serializer, and accompanying polymorphic configuration; test the actual JSON before relying on it as a contract.

Do not confuse:
- Java declared type is information in source code.
- Runtime type is the actual class of the object.
- Static typing is a choice about how Jackson selects serializers.
- `@JsonTypeInfo` is metadata helping Jackson identify subtypes in JSON when polymorphic deserialization is needed.

These four concepts are related but solve different questions.

## 7. Safe Type Casting to Access Subclass-Specific Behavior

In Java, if a variable has a parent type but you need to call a subclass-specific method, you can use `instanceof` pattern matching:

~~~java
Animal animal = new Dog("Milo", true);

if (animal instanceof Dog dog) {
    System.out.println(dog.isTrained());
    dog.fetch();
}
~~~

The `instanceof` check confirms the runtime object can be treated as a `Dog`. The pattern variable `dog` has type `Dog` inside the true branch.

This is useful when code genuinely needs subtype-specific behavior. If business logic frequently checks many subtypes, consider designing polymorphic methods on the base class/interface to avoid relying on numerous casts.

Jackson does not automatically invoke subtype-specific methods merely because a Java variable has a parent type. Jackson uses metadata, serializers, and recognized properties to convert data.

## 8. When Is a Concrete Type Enough, and When Is Polymorphic Metadata Needed?

| Situation | Target Read Type | Discriminator Needed? |
|---|---|---|
| JSON is always `Dog` | `Dog.class` | No |
| JSON can be `Dog` or `Cat`, caller only knows `Animal` | `Animal.class` | Yes, or a custom subtype resolver |
| JSON is `List<Dog>` | `TypeReference<List<Dog>>` | Not needed for subtype if all elements are `Dog` |
| JSON is `List<Animal>` with multiple subtypes | `TypeReference<List<Animal>>` | Needs subtype information or equivalent rule |
| Property declared as `Animal` but may hold multiple subclasses | Property type `Animal` | Needs metadata to deserialize back to the right subtype |
| Application only needs to read a few fields without creating subclasses | `JsonNode` | Can decide manually after reading discriminator |

If the concrete type is known, pass the concrete type to `readValue`. If the contract permits multiple subtypes through a parent type, publish the subtype identification mechanism clearly.

## 9. Unknown Subtypes and Fallback Policies

If JSON sends an unregistered discriminator:

~~~json
{
  "kind": "bird",
  "name": "Rio"
}
~~~

While the mapping only registers `dog` and `cat`, Jackson normally reports an error for the unrecognized type id. This choice helps catch data outside the known contract.

You can configure `defaultImpl` in `@JsonTypeInfo` to use a default class in certain cases:

~~~java
@JsonTypeInfo(
        use = JsonTypeInfo.Id.NAME,
        include = JsonTypeInfo.As.PROPERTY,
        property = "kind",
        defaultImpl = UnknownAnimal.class
)
~~~

A fallback should only be used if `UnknownAnimal` has clear semantics and the application knows how to handle it. Never map an unknown subtype to a subtype authorized to perform sensitive actions.

If the system needs forward compatibility with new subtypes from newer servers, design the unknown policy deliberately: reject, keep the payload as a tree, or create a dedicated unknown type for safe handling.

## 10. Security in Polymorphic JSON Deserialization

Type metadata influences which classes Jackson instantiates. Therefore, untrusted JSON must never arbitrarily specify Java class names to instantiate.

Several principles:
- Prefer `JsonTypeInfo.Id.NAME` with an explicitly registered list of subtypes.
- Use stable logical type names such as `dog`, `cat`, or `user-created`.
- Avoid enabling unrestricted default typing for data from clients or untrusted sources.
- Do not use fully qualified class names as a contract without a clear compatibility reason.
- Register only subtypes the application permits creating.
- Test unknown type ids and mapping failures.
- For long-lived stored data, maintain compatible mappings when refactoring classes.

Jackson includes protections and polymorphic type restrictions depending on the version, but the application must still decide which set of types is allowed to deserialize. A type discriminator is input data, not proof that the requested class is safe.

## 11. Complete Example: Serializing and Deserializing Through a Parent Type

Example using base type `Animal` and two subtypes `Dog` and `Cat`:

~~~java
import com.fasterxml.jackson.annotation.JsonSubTypes;
import com.fasterxml.jackson.annotation.JsonTypeInfo;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.util.List;

@JsonTypeInfo(
        use = JsonTypeInfo.Id.NAME,
        include = JsonTypeInfo.As.PROPERTY,
        property = "kind"
)
@JsonSubTypes({
        @JsonSubTypes.Type(value = Dog.class, name = "dog"),
        @JsonSubTypes.Type(value = Cat.class, name = "cat")
})
abstract class Animal {
    private String name;

    public Animal() {
    }

    public Animal(String name) {
        this.name = name;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }
}

class Dog extends Animal {
    private boolean trained;

    public Dog() {
    }

    public Dog(String name, boolean trained) {
        super(name);
        this.trained = trained;
    }

    public boolean isTrained() {
        return trained;
    }

    public void setTrained(boolean trained) {
        this.trained = trained;
    }

    public void fetch() {
        System.out.println("Fetching");
    }
}

class Cat extends Animal {
    private int lives;

    public Cat() {
    }

    public Cat(String name, int lives) {
        super(name);
        this.lives = lives;
    }

    public int getLives() {
        return lives;
    }

    public void setLives(int lives) {
        this.lives = lives;
    }
}

public class PolymorphicJacksonDemo {

    public static void main(String[] args) throws Exception {
        ObjectMapper mapper = new ObjectMapper();

        // Declared type is Animal, runtime type is Dog.
        Animal dog = new Dog("Milo", true);

        String dogJson = mapper.writeValueAsString(dog);
        System.out.println(dogJson);

        // Declared target type when reading is Animal;
        // the discriminator indicates the actual object to create is Dog.
        Animal restoredDog = mapper.readValue(dogJson, Animal.class);

        System.out.println(restoredDog.getClass().getSimpleName());

        if (restoredDog instanceof Dog actualDog) {
            System.out.println(actualDog.isTrained());
            actualDog.fetch();
        }

        // Collection with declared type List<Animal> and multiple runtime subtypes.
        List<Animal> animals = List.of(
                new Dog("Milo", true),
                new Cat("Mimi", 9)
        );

        String listJson = mapper.writeValueAsString(animals);

        List<Animal> restoredAnimals = mapper.readValue(
                listJson,
                new com.fasterxml.jackson.core.type.TypeReference<List<Animal>>() {}
        );

        for (Animal animal : restoredAnimals) {
            System.out.println(animal.getClass().getSimpleName());
        }
    }
}
~~~

In this example:
1. The `dog` variable is declared as `Animal` but holds a `Dog` object.
2. Jackson serializes the object and writes the `kind` discriminator.
3. When reading with `Animal.class`, Jackson uses `kind` to select `Dog`.
4. The caller receives the declared type `Animal`, while the runtime object is `Dog`.
5. `TypeReference` preserves the `List<Animal>` collection type; each element's discriminator restores its corresponding subtype.

## 12. Testing the Difference Between Declared Type and Runtime Type

Test both the JSON output and the runtime type after reading.

~~~java
@Test
void serializesSubtypeAndRestoresRuntimeType() throws Exception {
    Animal original = new Dog("Milo", true);

    String json = mapper.writeValueAsString(original);

    assertTrue(json.contains("\"kind\":\"dog\""));
    assertTrue(json.contains("\"trained\":true"));

    Animal restored = mapper.readValue(json, Animal.class);

    assertInstanceOf(Dog.class, restored);
    assertEquals("Milo", restored.getName());
    assertTrue(((Dog) restored).isTrained());
}
~~~

With a collection:

~~~java
@Test
void restoresDifferentSubtypesInAnimalList() throws Exception {
    List<Animal> original = List.of(
            new Dog("Milo", true),
            new Cat("Mimi", 9)
    );

    String json = mapper.writeValueAsString(original);

    List<Animal> restored = mapper.readValue(
            json,
            new TypeReference<List<Animal>>() {}
    );

    assertInstanceOf(Dog.class, restored.get(0));
    assertInstanceOf(Cat.class, restored.get(1));
}
~~~

Besides valid cases, test unknown discriminators, missing discriminators, and wrong-typed subtype properties. These tests verify that the polymorphic contract behaves as intended when input data varies.

## 13. Key Takeaways

- The declared type is used by the compiler to check how code uses a variable.
- The runtime type is the class of the instance at runtime.
- Overridden instance methods use dynamic dispatch based on runtime type.
- Fields and static methods are not dispatched like instance methods.
- Jackson typically uses the runtime type during serialization under default dynamic typing, so subclass properties can appear even when a variable is declared with the parent type.
- Serialization containing subtype properties does not automatically guarantee deserialization knows which subclass to instantiate.
- When reading into a concrete type, passing the specific `Class` is sufficient.
- When reading into an abstract class/interface or a collection of a parent type, a discriminator or another subtype selection mechanism is needed.
- `@JsonTypeInfo` and `@JsonSubTypes` help publish the subtype mapping.
- `TypeReference` preserves generic types like `List<Animal>`, but does not determine `Dog` or `Cat` for each element on its own.
- Static typing can constrain serializer selection to the declared type; test actual output.
- Prefer logical type names and subtype allowlists when deserializing untrusted data.

Distinguishing between declared type and runtime type explains why Java can operate on multiple subtypes through a single interface, why Jackson can serialize subclass-specific properties, and why deserializing back requires explicit type information. The declared type describes the contract used by code; the runtime type describes the object in memory. When exchanging data through JSON, the application must decide what information must be preserved to restore the right subtype.
