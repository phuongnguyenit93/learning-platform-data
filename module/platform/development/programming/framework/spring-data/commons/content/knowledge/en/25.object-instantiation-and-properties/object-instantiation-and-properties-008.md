# Inheritance, Shadowed Properties, and Type Conflicts

In the **Object Instantiation and Properties** chapter of Spring Data Commons, inheritance is not only about reusing constructors and getters. A subclass object can contain two fields with the same name declared in two different classes. Without a clear property model in the mapper, reading data can produce two divergent states within the same object or drop an expected property from mapping.

This lesson explains three layers of concerns: Java's inheritance rules, how Spring Data identifies persistent properties, and how store modules map them to fields or columns. Distinguishing these three layers helps avoid using annotations to mask design flaws.

The primary scope is Java object models and Spring Data's shared mapping mechanism. Examples using Commons annotations apply to modules that use that infrastructure directly. JPA entity inheritance, field access, and property access rules must still be evaluated according to the JPA provider.

## 1. Field Hiding Differs from Method Overriding

Consider the following pure Java example, without mapping annotations yet:

```java
class BaseDocument {

    private CharSequence label;

    BaseDocument(CharSequence label) {
        this.label = label;
    }

    public CharSequence getLabel() {
        return label;
    }

    public void setLabel(CharSequence label) {
        this.label = label;
    }

    public CharSequence baseLabelSnapshot() {
        return label;
    }
}

class Article extends BaseDocument {

    private String label;

    Article(String label) {
        super(label);
        this.label = label;
    }

    @Override
    public String getLabel() {
        return label;
    }

    public void setLabel(String label) {
        this.label = label;
    }
}
```

Inside a single `Article` instance, two separate state slots exist:

```text
BaseDocument part of the object:
    BaseDocument.label : CharSequence

Article part of the object:
    Article.label      : String
```

A field in a subclass does not replace the storage slot of a superclass field. For a `private` field, the subclass cannot access the superclass field directly, yet that field still exists in the object's state. This is the kind of situation commonly described as field hiding or shadowing when discussing mapping.

By contrast, instance methods can be overridden. `Article.getLabel()` overrides `BaseDocument.getLabel()` and uses a covariant return type: `String` is a subtype of `CharSequence`.

Meanwhile, the two setters have different signatures:

```java
setLabel(CharSequence label)
setLabel(String label)
```

The setter accepting `String` is an overload, not an override of the setter accepting `CharSequence`. Adding `@Override` to the `String` setter in the example would cause the compiler to report that it does not override a corresponding superclass method.

| Member | What actually happens |
| --- | --- |
| Two fields with the same name | May be two independent state slots |
| Getter with same signature, valid subtype return | Can be method overriding |
| Setter with different parameter type | Is an overload; does not automatically synchronize the two fields |
| Subclass constructor calling `super(...)` | Initializes superclass state at object creation time |

## 2. One Object Can Give Two Different Answers

With the classes above, consider these calls:

```java
Article article = new Article("initial");
BaseDocument baseReference = article;

baseReference.setLabel(new StringBuilder("base-only"));

System.out.println(article.getLabel());
System.out.println(baseReference.getLabel());
System.out.println(article.baseLabelSnapshot());
```

The observed values are:

```text
initial
initial
base-only
```

Why:

1. `baseReference.setLabel(...)` invokes the method taking `CharSequence`, which assigns the field inside `BaseDocument`.
2. `getLabel()` is overridden, so calls through both reference variables dispatch to `Article`'s getter.
3. `baseLabelSnapshot()` reads `BaseDocument`'s own field directly, so it sees the other value.

Now call next:

```java
article.setLabel("child-only");
```

The `String` setter updates `Article`'s field; it does not automatically update the superclass field. From this point onward, the two fields continue holding two different values.

The issue arose at the Java level, before Spring Data read or wrote any record. Mapping only works with the existing model; it does not automatically infer that two fields must stay synchronized.

This is also why checking only a single getter is not enough to conclude that the object's entire state was reconstructed properly.

## 3. From Java Fields to Persistent Properties

Spring Data builds metadata for persistent entities and persistent properties. Metadata describes which properties are considered for persistence, their types, and their corresponding access paths.

Do not conflate these concepts:

| Concept | Example | Role |
| --- | --- | --- |
| Java field | `BaseDocument.label` | State slot in a specific declaring class |
| Accessor method | `Article.getLabel()` | Read or write behavior via method |
| Persistent property | `label` property in metadata | Unit processed by mapping infrastructure |
| Name in datastore | `article_label` field or column | Physical representation decided by store module |

Two distinct Java fields with the same name do not automatically create two distinct storage names. Conversely, renaming a field in the datastore does not merge two Java fields into one state slot.

When duplicate names appear in a hierarchy, two questions must be resolved:

- How does the infrastructure recognize the relationship between these properties?
- If both carry state that needs persistence, can the module distinguish the storage name and access path of each property?

## 4. Type Compatibility Determines How Overrides Are Understood

When detecting overridden properties, Spring Data checks the assignability of the subclass property type to the corresponding superclass property type.

The direction to remember is:

```java
superPropertyType.isAssignableFrom(subPropertyType)
```

Examples:

```java
CharSequence.class.isAssignableFrom(String.class); // true
Number.class.isAssignableFrom(Integer.class);     // true
Integer.class.isAssignableFrom(String.class);    // false
```

| Type in superclass | Type in subclass | Assignable from subclass type to superclass type? |
| --- | --- | --- |
| `String` | `String` | Yes |
| `CharSequence` | `String` | Yes |
| `Number` | `Integer` | Yes |
| `Integer` | `String` | No |

When types are incompatible in this direction, Spring Data does not register them as a valid override relationship; the superclass property is treated as transient when determining the mapping for that subclass.

"Treated as transient" here is a metadata-processing outcome; it does not mean the framework added `@Transient` to source code or deleted the Java field. The superclass field still exists and superclass methods can still read it.

When types are compatible, an override relationship may be recognized. That does not mean two physical fields merge automatically, nor does it guarantee every module stores two independent values under the same name without conflict.

Therefore, type compatibility is a condition for understanding metadata, not design advice to use broad supertypes like `Object` everywhere to make problems go away.

## 5. Type Conflicts: Valid Java Code Yet Mapping Differs from Intent

Consider an example using only fields to highlight the conflict:

```java
class NumericBase {
    protected Integer value;
}

class TextChild extends NumericBase {
    protected String value;
}
```

Java allows both field declarations. However, `String` is not assignable to `Integer`, so they do not form a type-compatible override relationship under the mapping rule just described.

If you expect both the numeric value in the superclass and the text value in the subclass to be preserved when reading `TextChild`, merely giving them the same name `value` is not enough. The superclass property may have been excluded from the subclass's persistent mapping by the type-conflict rule.

Adding two getters with the same name is not a valid fix either:

```text
NumericBase.getValue() returns Integer
TextChild.getValue() returns String
```

The two return types lack a valid covariant relationship, so such an override declaration is illegal in Java. Distinguish what Java permits for fields from what Java permits for methods.

A clearer fix is to use meaningful names:

```java
class NumericBase {
    protected Integer numericValue;
}

class TextChild extends NumericBase {
    protected String textValue;
}
```

Now the model clearly expresses two distinct properties. The mapper no longer has to reconcile a single name representing two concepts and two incompatible types.

## 6. Duplicate Storage Names Can Cause Data Loss or Confusion

Even when Java types are compatible, problems remain if two independent values map to the same storage name.

For example, suppose business intent is:

```text
Source label   = "Imported catalogue"
Display label  = "Book Catalogue"
```

If both map to the same `label` field or column, a single stored value cannot represent both meanings on its own. Overwriting, mapping errors, or specific duplicate resolution depend on the module and configuration; do not rely on an implicit write order.

Decide up front:

1. Is this genuinely one shared property that should have only one place storing state?
2. Or are these two independent properties needing two names and two stored values?
3. Or is one property merely computed data or temporary state that needs no persistence?

Choose the fix based on that decision. Merely adding a different column-name annotation without understanding the two Java state slots can leave behind a hard-to-reason-about model.

## 7. Preferred Approach: Property Names Reflecting Two Meanings

The example below models an entry with a source label and a localized entry with a display label. The two properties are named distinctly right in the Java model.

The example focuses on reading objects via Spring Data's mapping mechanism. It is not an entity inheritance configuration for JPA.

### 7.1. Superclass Holding Shared State

```java
package com.example.catalog;

import org.springframework.data.annotation.Id;

import java.util.Objects;

public abstract class SourceEntry {

    @Id
    private final String id;

    private final String sourceLabel;

    protected SourceEntry(String id, String sourceLabel) {
        this.id = id;
        this.sourceLabel = Objects.requireNonNull(
                sourceLabel, "sourceLabel must not be null");
    }

    public String getId() {
        return id;
    }

    public String getSourceLabel() {
        return sourceLabel;
    }
}
```

### 7.2. Subclass Adding Its Own Property

```java
package com.example.catalog;

import org.springframework.data.annotation.PersistenceCreator;

import java.util.Objects;

public final class LocalizedEntry extends SourceEntry {

    private final String displayLabel;

    // Create new instance in application.
    public LocalizedEntry(String sourceLabel, String displayLabel) {
        this(null, sourceLabel, displayLabel);
    }

    // Rehydrate state from stored data.
    @PersistenceCreator
    public LocalizedEntry(
            String id,
            String sourceLabel,
            String displayLabel) {
        super(id, sourceLabel);
        this.displayLabel = Objects.requireNonNull(
                displayLabel, "displayLabel must not be null");
    }

    public String getDisplayLabel() {
        return displayLabel;
    }
}
```

The selected constructor receives both inherited and subclass-specific properties and forwards values explicitly to the superclass constructor. There is no ambiguous `label` parameter trying to represent two fields with the same name.

The logical data to rehydrate is:

```text
id           = "entry-42"
sourceLabel  = "Imported catalogue"
displayLabel = "Book Catalogue"
```

This describes property values, not necessarily physical field names in a specific datastore.

Constructor parameter names must be retained in compilation metadata or provided via a suitable supported mechanism. `@PersistenceCreator` selects the creator; it does not fix missing parameter names or conflicting mappings on its own.

The example also does not claim every module automatically supports full ID write operations for an immutable object. Write paths and ID updates must be evaluated per module in use.

## 8. If There Should Only Be One Property, Do Not Redeclare the Field

Not every case needs two properties. If the label in the superclass and subclass share the same meaning, keep a single source of state:

```java
class LabeledDocument {

    private final String label;

    protected LabeledDocument(String label) {
        this.label = label;
    }

    public String getLabel() {
        return label;
    }
}

class ArticleDocument extends LabeledDocument {

    private final String body;

    ArticleDocument(String label, String body) {
        super(label);
        this.body = body;
    }

    public String getBody() {
        return body;
    }
}
```

The subclass can add behavior or additional properties without declaring a second `label` field.

If the subclass needs to format the label differently, consider a computed method with a distinct name. Do not reuse the same persistent property name for raw data and display data if they have different contracts.

For instance, you can use `formatLabelForDisplay()` at the presentation layer or a DTO projection. Formatting read results does not require altering the storage model via field hiding.

## 9. Using @Transient Intentionally

When a field is only temporary state or truly should not be stored, Commons' annotation can be used in mapping mechanisms that support it:

```java
import org.springframework.data.annotation.Transient;

class ImportedBase {

    @Transient
    protected String label;
}

class DisplayEntry extends ImportedBase {

    protected String label;
}
```

This snippet illustrates the intent to exclude the superclass declaration from persistence; it does not merge the two fields into one. If superclass methods still read the excluded field, you still must define what value that field receives after object creation.

Place the annotation on the exact declaration and inspect the module's actual metadata. Do not assume annotating one same-named field automatically excludes or synchronizes every field across the hierarchy.

Distinguish:

| Mechanism | Meaning to verify |
| --- | --- |
| `org.springframework.data.annotation.Transient` | Excludes property from supported Spring Data mapping infrastructure |
| `jakarta.persistence.Transient` | Persistence rule within JPA scope |
| Java `transient` keyword | Has meaning for Java serialization; how a mapping framework treats it must be checked separately |

Do not use an annotation from one module or framework and assume every other framework yields the same outcome.

## 10. Module-Specific Field and Column Names

If both properties must be stored, the store module may provide annotations for distinct physical names. Conceptually:

```text
Java property sourceLabel  → field/column source_label
Java property displayLabel → field/column display_label
```

In MongoDB, you may see:

```java
import org.springframework.data.mongodb.core.mapping.Field;

@Field("source_label")
private String sourceLabel;
```

In Spring Data JDBC relational mapping, you may see:

```java
import org.springframework.data.relational.core.mapping.Column;

@Column("display_label")
private String displayLabel;
```

The two snippets belong to different module contexts. They do not require attaching both annotations to one model to make it compatible across all datastores.

Giving distinct storage names prevents collisions in the datastore. Giving distinct Java names also keeps constructors, getters, setters, and business code semantically clear. In many situations, both decisions are needed.

If a schema already contains data, renaming fields or columns also affects migrations and compatibility with running application versions. Do not treat it as a mere variable rename in source code.

## 11. Property Access Does Not Automatically Resolve Two Shadowed States

Spring Data has metadata controlling property access, such as:

```java
import org.springframework.data.annotation.AccessType;

@AccessType(AccessType.Type.PROPERTY)
class SomeMappedType {
    // Corresponding getter and setter.
}
```

Choosing property access does not create an independent path to populate two same-named fields in two classes. Getters may be overridden; setters may be overridden or merely overloaded like in the opening example.

You cannot expect the infrastructure to inspect the name `label` and figure out when to call the superclass setter versus the subclass setter to store two distinct values. In particular, property access provides no general way to separately set a shadowed super-property through a same-named accessor contract.

If there is genuinely only one state, one setter can maintain it according to the designed contract. If there are two independent states, two property names and two clear access paths are much easier to control.

Likewise, switching to field access does not automatically clarify two meanings sharing one name. Field access only changes the access path; it does not replace decisions about names, types, and the number of values to persist.

## 12. IDs, Auditing, and Inherited Metadata

Superclasses are often used to hold shared properties such as ID, creation time, and updater. This is especially where redeclaring the same name in subclasses should be avoided.

Example of questionable intent:

```text
BaseEntity.id : Long
SpecialEntity.id : String
```

Decide the entity's true identifier type rather than expecting two `id` declarations to merge. Type differences can also interact with override detection rules and the module's identifier annotations.

Similarly, if `createdAt` in the superclass and `createdAt` in the subclass are two fields, auditing has no responsibility to synchronize two state slots merely because they share a name.

Questions to answer:

- Which ID property does persistent metadata ultimately recognize?
- Which declaration does auditing update per module configuration?
- Which property's value does the constructor read?
- Which state slot does the getter used by services or projections inspect?

A clearer solution is usually to define the shared property once, let subclasses use it, and only introduce a new name when there is a new business meaning.

Java inheritance also does not automatically configure storing multiple subtypes in one collection, table, or polymorphic hierarchy. Type discriminators, inheritance strategies, and subtype materialization are a separate set of decisions depending on the datastore.

## 13. Process for Analyzing a Broken Hierarchy

### Step 1: List Every Declaration, Not Just Every Name

For the name `label`, list them as:

```text
BaseDocument.label : CharSequence
Article.label      : String
```

Note which class declares each field and which annotations sit on it. A search result showing only the name `label` is not enough to count state slots.

### Step 2: List Accessors and Full Signatures

Distinguish:

```text
getLabel() : CharSequence / String
setLabel(CharSequence)
setLabel(String)
```

Use `@Override` whenever intending to override a method so the compiler verifies the assumption. Do not add it to an overloaded setter and ignore the compiler error.

### Step 3: Check Type Compatibility Direction

Ask whether the subclass type is assignable to the superclass type. If not, the superclass property is not considered a compatible persistent override in that case.

Do not fix this by widening every type to `Object` just to pass the check. Broader types weaken the domain contract and push errors into data conversion.

### Step 4: Determine One Meaning or Two

- One meaning: keep a single source of state.
- Two meanings both needing persistence: use distinct Java names and storage names.
- One meaning is temporary: exclude it from persistence intentionally and define how to recompute it if needed.

### Step 5: Check the Creator and Remaining Population Paths

The selected constructor must receive all required immutable data and call the appropriate superclass constructor. Remaining properties must have valid population paths for the module.

A `@PersistenceCreator` cannot use a single `label` parameter to represent two independent properties that the metadata model has not distinguished.

### Step 6: Verify via the Real Read Path

Use the module's repository or converter to read data with noticeably different values. Observe both the stored data and the state read by superclass and subclass behavior.

## 14. Integration Scenarios to Verify

The table below is a verification guide for the model in use, not a replacement for module-specific rules.

| Scenario | What to observe |
| --- | --- |
| Property declared only in superclass | Subclass receives the inherited value accurately on read |
| Two same-named fields, compatible types | Metadata and access path match intent; do not assume fields auto-sync |
| Two same-named fields, incompatible types | No accidental loss of superclass property data still needed by application |
| Two meanings both needing storage | Distinct property names and storage names exist |
| Superclass property excluded via `@Transient` | Superclass behavior does not rely on a value assumed to be restored |
| Immutable object with inherited state | Creator forwards full data to superclass constructor |
| Overridden getter and overloaded setter | Reads and writes do not touch two state slots unexpectedly |
| ID or auditing in the hierarchy | Metadata and observed state are consistent |

Use values such as `sourceLabel = "SOURCE"` and `displayLabel = "DISPLAY"`, rather than setting both to `"same"`. Identical values can hide mapping bugs or one value being used for both properties.

A round-trip test helps, yet writing with a broken mapping and reading back with the same mapping can still look consistent. Therefore, when maintaining an existing schema, verify both records with known values and the actual representation inside the datastore.

## 15. Practice Exercise

A system has a superclass `AuditRecord` containing `String status`, while subclass `ShipmentRecord` declares an additional `Integer status`. The superclass uses status to represent data validation outcome; the subclass uses a number to represent shipping stage.

Analyze:

1. Do the two properties truly share one meaning?
2. Is the subclass type assignable to the superclass type?
3. Why might declaring both fields be valid Java yet fail to yield the desired mapping?
4. How should property names and storage names be renamed?
5. What values must the rehydration constructor accept?

A clear design direction is renaming to `auditStatus` and `shipmentStage`, mapping to two separate fields or columns, and passing both values through the subclass creator and corresponding superclass constructor.

If both states have fixed sets of values, you can use two separate enums and configure module-specific conversions. Do not keep the same name `status` solely to force an inheritance relationship when they are two different concepts.

When evaluating a hierarchy, inspect simultaneously **where state is stored in Java, which properties appear in metadata, and what names/values are stored in the datastore**. All three layers must express a single coherent intent; a working getter alone is not enough to prove instantiation and property population are correct.
