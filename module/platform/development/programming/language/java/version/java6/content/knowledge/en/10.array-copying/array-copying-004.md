# Copying Primitive Arrays and Reference Arrays

## 1. Start with the Question: What Do the Array's Elements Hold?

When you need to preserve a copy of data before editing it, you often assume "creating a new array makes it independent." This is true at the level of the element slots, but not enough if those slots hold references to mutable objects.

Two layers must be distinguished:

- **The array object:** holds the element slots and has a fixed length.
- **The value in each slot:** a primitive value for `int[]`, `boolean[]`, etc.; a reference value for `String[]`, `Customer[]`, `int[][]`, etc.

Every Java array is an object. A variable of an array type holds a reference to that array object. Therefore, even `int[]` is not a "primitive value"; only its direct elements are `int`. [Array rules in the JLS](https://docs.oracle.com/javase/specs/jls/se25/html/jls-10.html)

In this lesson, a **primitive array** is an array whose direct component type is primitive, such as `int[]`; a **reference array** is an array whose direct component type is a reference type, such as `Person[]` or `int[][]`.

## 2. Variable Assignment Is Not Copying Array Contents

```java
int[] original = {10, 20};
int[] alias = original;
alias[0] = 99;
// original[0] is also 99 because both variables point to the same array.
```

This is an illustrative snippet that can be placed inside a Java method. Assignment only copies the reference value from `original` to `alias`; no new array object is created.

```text
original ----+
             +----> array [99, 20]
alias -------+
```

To get independent element slots, you must create another target array and copy into it. `Arrays.copyOf`, array `clone()`, or `System.arraycopy` into a new array can do that; the meaning of the copied elements still depends on the component type.

## 3. Primitive Arrays: Values Are Copied to New Slots

With `int[]`, each slot holds an `int` value. When a copy is created, the two arrays have different slots that initially hold equal corresponding values.

```java
int[] original = {10, 20};
int[] copy = java.util.Arrays.copyOf(original, original.length);
copy[0] = 99;
// original is still [10, 20]; copy is [99, 20].
```

```text
original ---> first array  [10, 20]
copy -------> second array [99, 20]
```

Changing `copy[0]` does not change `original[0]`. No element object is shared between the two slots, because the value in the slot is an integer. The same reasoning applies to `byte[]`, `short[]`, `long[]`, `float[]`, `double[]`, `char[]`, and `boolean[]`.

That does not mean the copy stays synchronized with the source. If `original[1]` is changed later, `copy[1]` keeps the value that was copied earlier. These are two independent element containers, not views tracking each other.

## 4. Reference Arrays: New Array, but Element Objects May Be Shared

Consider a mutable `Box` class with an `int value` field. When copying `Box[]`, each target slot receives the reference value from the source slot. No constructor is automatically invoked to create a new `Box`.

```text
boxes ---------> array A: [ref-X, ref-Y]
                             |      |
                             v      v
                          Box X   Box Y
                             ^      ^
                             |      |
referenceCopy -> array B: [ref-X, ref-Y]
```

This is a **shallow copy**: the outer array is new, while the objects pointed to by its elements can initially still be shared. Copying a reference value is not the same as copying the target object.

There are two kinds of changes to separate clearly:

| Operation on the copy | What actually changes? | Is the source affected? |
| --- | --- | --- |
| `copy[0] = anotherBox` | Replaces the reference value in one slot of the copied array | Does not change the corresponding slot of the source array |
| `copy[0].value = 99` | Modifies the object pointed to by the slot | Yes, if the source still points to that same object |
| `copy[0] = null` | Clears the reference in the copy's slot | Does not automatically clear the reference in the source |

If an element is `null`, the copy of that element is also `null`. No object is created in place of a null reference.

`String[]` can make sharing harder for learners to notice because `String` is immutable: you cannot modify the contents of an existing `String` object. Assigning `copy[0] = "new"` only changes the copy's slot. This does not prove that `String` objects were cloned; sharing immutable values is normally completely appropriate.

`Integer[]` is also a reference array. The fact that `Integer` represents a number does not turn the slots of `Integer[]` into primitive slots like those in `int[]`.

## 5. Complete Demonstration, Runnable on Java 17+

The following program observes three levels: copying integers, copying `Box` references, and creating independent `Box` instances according to the class contract. Afterward, it inspects two-dimensional arrays and runtime array types.

Save the complete code as `PrimitiveReferenceCopyDemo.java`:

```java
import java.util.Arrays;

public class PrimitiveReferenceCopyDemo {
    static final class Box {
        int value;

        Box(int value) {
            this.value = value;
        }

        Box(Box other) {
            this.value = other.value;
        }

        @Override
        public String toString() {
            return Integer.toString(value);
        }
    }

    static Box[] copyBoxes(Box[] source) {
        Box[] result = new Box[source.length];
        for (int i = 0; i < source.length; i++) {
            result[i] = source[i] == null ? null : new Box(source[i]);
        }
        return result;
    }

    static int[][] copyRows(int[][] source) {
        int[][] result = new int[source.length][];
        for (int i = 0; i < source.length; i++) {
            result[i] = source[i] == null ? null : source[i].clone();
        }
        return result;
    }

    public static void main(String[] args) {
        int[] numbers = {1, 2};
        int[] numberCopy = Arrays.copyOf(numbers, numbers.length);
        numberCopy[0] = 9;
        System.out.println("primitive-source=" + Arrays.toString(numbers));
        System.out.println("primitive-copy=" + Arrays.toString(numberCopy));

        Box[] boxes = {new Box(10), new Box(20), null};
        Box[] referenceCopy = Arrays.copyOf(boxes, boxes.length);
        referenceCopy[0].value = 99;
        referenceCopy[1] = new Box(77);
        System.out.println("reference-source=" + Arrays.toString(boxes));
        System.out.println("reference-copy=" + Arrays.toString(referenceCopy));
        System.out.println("shared-first=" + (boxes[0] == referenceCopy[0]));
        System.out.println("shared-second=" + (boxes[1] == referenceCopy[1]));

        Box[] independent = copyBoxes(boxes);
        independent[0].value = 5;
        System.out.println("deep-source=" + Arrays.toString(boxes));
        System.out.println("deep-copy=" + Arrays.toString(independent));

        int[][] matrix = {{1, 2}, {3, 4}};
        int[][] outerCopy = matrix.clone();
        outerCopy[0][0] = 8;
        int[][] rowCopy = copyRows(matrix);
        rowCopy[1][1] = 90;
        System.out.println("matrix-source=" + Arrays.deepToString(matrix));
        System.out.println("matrix-independent=" + Arrays.deepToString(rowCopy));

        System.out.println("expanded-primitive="
                + Arrays.toString(Arrays.copyOf(numbers, 4)));
        System.out.println("expanded-reference="
                + Arrays.toString(Arrays.copyOf(boxes, 4)));

        Number[] source = new Integer[] {1, 2};
        Number[] sameRuntimeType = Arrays.copyOf(source, 3);
        System.out.println("component="
                + sameRuntimeType.getClass().getComponentType().getSimpleName());
        try {
            sameRuntimeType[2] = 3.5;
        } catch (ArrayStoreException e) {
            System.out.println("narrow-store=ArrayStoreException");
        }
        Number[] widened = Arrays.copyOf(source, 3, Number[].class);
        widened[2] = 3.5;
        System.out.println("widened=" + Arrays.toString(widened));
    }
}
```

Compile and run:

```shell
javac -encoding UTF-8 PrimitiveReferenceCopyDemo.java
java PrimitiveReferenceCopyDemo
```

Output:

```text
primitive-source=[1, 2]
primitive-copy=[9, 2]
reference-source=[99, 20, null]
reference-copy=[99, 77, null]
shared-first=true
shared-second=false
deep-source=[99, 20, null]
deep-copy=[5, 20, null]
matrix-source=[[8, 2], [3, 4]]
matrix-independent=[[8, 2], [3, 90]]
expanded-primitive=[1, 2, 0, 0]
expanded-reference=[99, 20, null, null]
component=Integer
narrow-store=ArrayStoreException
widened=[1, 2, 3.5]
```

### Reading the Primitive and Reference Parts

`numberCopy[0] = 9` only modifies the copy, so the source remains `[1, 2]`.

`referenceCopy[0].value = 99` goes through the shared reference to the first `Box`, so both arrays see 99. Conversely, `referenceCopy[1] = new Box(77)` only replaces the second slot of the copy; the source still holds `Box(20)`.

`shared-first=true` confirms that the first two slots still point to the same object. `shared-second=false` confirms that assigning a new object made the second slots point to different objects.

`copyBoxes` creates a new array and creates a new `Box` for each non-`null` element. Because the `Box` class in the example has only one `int` field, copying that field is enough to produce independent data for this model. Changing `independent[0].value` to 5 does not go back and modify the source holding 99.

## 6. Multidimensional Arrays Are a Common Trap

`int[][]` is not an array whose direct slots are all `int`. The slots of the outer array hold references to inner `int[]` arrays; those subarrays can have different lengths or be `null`.

When calling `matrix.clone()`, only the outer array is newly created. The rows are still shared. Therefore, `outerCopy[0][0] = 8` in the example also changes the first row of `matrix` to `[8, 2]`. The clone contract of multidimensional arrays does not automatically clone subarrays. [Array members and clone](https://docs.oracle.com/javase/specs/jls/se25/html/jls-10.html#jls-10.7)

`copyRows` in the example creates a new outer array and then clones each non-`null` primitive row. After that step, modifying a numeric slot in a row of `rowCopy` does not affect the source row.

However, do not apply that conclusion unconditionally to `Person[][]`. Cloning each row only creates new row arrays; the slots inside each row still hold references to `Person`. If `Person` is mutable, you need to determine whether each `Person` must also be copied.

The case where multiple source slots point to **the same row** also needs an explicit contract. The current `copyRows` method creates a copy for each row position, so it does not preserve row-sharing relationships in the source. Being independent from the source and preserving all internal sharing relationships are two different requirements.

## 7. Choosing the Right Copying Tool

| Tool | Who creates the target array? | Keeps or changes length? | Automatically copies element objects? |
| --- | --- | --- | --- |
| `array.clone()` | The call creates a new array | Keeps length and actual array type | No |
| `Arrays.copyOf(array, newLength)` | The method creates a new array | Length per `newLength` | No |
| `Arrays.copyOfRange(array, from, to)` | The method creates a new array | Length per requested range | No |
| `System.arraycopy(...)` | Caller provides target array | Does not change target length | No |
| Loop and element copy constructor/method | Application decides | As needed | Possibly, if application code actually does so |

For one-dimensional arrays, `clone()` is a concise option if you only need a new array of the same length; the return type of an array clone expression allows assignment back to the exact array type. That does not mean you must make the element class implement `Cloneable`: cloning an array does not call `clone()` on individual element objects. [The clone contract](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Object.html#clone())

`System.arraycopy` is useful when you want to copy into an existing position of a target array, including overlapping source/target regions in the same array. For reference arrays, it still only copies reference values. [System.arraycopy documentation](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/System.html#arraycopy(java.lang.Object,int,java.lang.Object,int,int))

### Extended Slots Are Filled with Default Values

If `Arrays.copyOf` requests an array longer than the source, the new portion receives default values: `0` for `int`, `false` for `boolean`, `null` for reference types. A shorter length keeps only the corresponding leading portion. A negative `newLength` causes `NegativeArraySizeException`; a `null` source is not treated as an empty array. [copyOf overloads in Arrays](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Arrays.html)

In the program, expanding `{1, 2}` to length 4 produces `[1, 2, 0, 0]`; expanding a length-3 `Box[]` to 4 adds a `null` slot. It does not automatically create `Box(0)` for the new slot.

`copyOfRange` is not a deep-copy mechanism either; selecting a different range only changes which source slots are transferred to the target. When using that tool, you also have to check the method's own `from`/`to` index rules rather than inferring them from string slicing or other APIs.

## 8. Declared Type Cannot Change the Actual Array Type

In the last part of the program:

```java
Number[] source = new Integer[] {1, 2};
Number[] sameRuntimeType = Arrays.copyOf(source, 3);
```

The variable has the declared type `Number[]`, but the actual source object is `Integer[]`. This `copyOf` overload creates a copy with the same actual array type as the source; the new array still only accepts elements compatible with `Integer`.

That is why `sameRuntimeType[2] = 3.5` compiles via the `Number[]` type, but fails at runtime with `ArrayStoreException`. When you want an actual `Number[]` array, use the overload with a target type:

```java
Number[] widened = Arrays.copyOf(source, 3, Number[].class);
widened[2] = 3.5;
```

Changing the target array type does not clone element objects. The first two integers are still copied as references to the `Integer` objects. In the example they are immutable values, so sharing them creates no content-mutation issue.

Primitive arrays have no analogous array-type widening from `int[]` to `long[]`. `System.arraycopy` does not automatically convert each `int` to `long` either. If you need value type conversion, write a loop or choose an appropriate conversion tool; that is a data-conversion step, not just copying an array.

## 9. Deep Copying Must Follow the Data Contract

No single line of `Arrays.copyOf` automatically knows how deep the application wants to clone. With a `Customer` containing a mutable `Address`, a constructor that only assigns `this.address = other.address` still leaves both customers sharing the address.

When designing an independent copy, determine:

1. Which objects are mutable and must be separated?
2. Which immutable values can be safely shared?
3. Is `null` valid or must it be rejected?
4. If two source slots point to the same object, must the copy preserve that relationship?
5. If the object graph has cycles, how does the copying strategy handle them so it does not loop infinitely?

`copyBoxes` in the program only solves a very small `Box` model. If two source slots point to the same `Box`, the method creates two separate `Box` instances in the target. This may be right or wrong depending on business semantics; do not call it a general solution for copying arbitrary object graphs.

Do not deep-copy just because the name sounds safer. Sharing immutable data usually saves memory and keeps the model simple. Choose the level of isolation required by callers rather than automatically cloning every reachable object.

## 10. Notes for API Boundaries and Testing

### Protecting the Array Does Not Mean Protecting the Elements

A getter returning `Arrays.copyOf(internal, internal.length)` prevents callers from replacing slots in the internal array through the returned array. However, if the elements are mutable objects, callers can still modify shared objects through `result[0].set...`.

Similarly, a constructor that copies the input array prevents callers from modifying source slots afterward and changing the retained array. It does not yet isolate mutable element objects. You must establish both the array ownership contract and the element ownership contract.

### Do Not Use Array equals to Prove Contents

`a == b` checks whether two references point to the same array. `a.equals(b)` on arrays does not compare individual elements either. When checking contents, use `Arrays.equals` for one-dimensional arrays or `Arrays.deepEquals` appropriately for nested arrays.

However, equal contents do not prove isolation. After checking initial values, mutate one side and check whether the other side remains unchanged per the contract. For reference arrays, test both slot replacement and element-object mutation.

### Do Not Treat Copying as an Atomic Snapshot Across Threads

If another thread is modifying the source array or element objects during copying, having a new target array does not guarantee a consistent point-in-time snapshot. You need synchronization rules or immutable data matching the application's consistency requirements.

### Do Not Assume a Failed Copy Into an Existing Array Automatically Rolls Back

With `System.arraycopy` between reference arrays, if an element cannot be stored in the target array type, earlier elements may already have been copied before `ArrayStoreException` occurs. Do not treat a failed call as a transaction that automatically reverts to the initial state; if you need to publish results only upon completion, consider copying/validating into an appropriate temporary array first.

## 11. Exercises for Distinguishing Copy Levels

- With `int[]`, compare the assignment `b = a` and `b = a.clone()`. After `b[0] = 7`, in which case does the source change?
- Add a `Box` and place that same reference in two source slots. Call `copyBoxes`; does the current copy still preserve the relationship of two slots sharing the same object?
- Replace `Box` with a type that only has immutable state. When is copying the outer array sufficient for callers' needs?
- Create an `int[][]` with one `null` row and one empty row. Verify that `copyRows` preserves both states and keeps the other rows independent.
- In the runtime array-type example, replace the source `Integer[]` with an actual `Number[]` and predict whether `sameRuntimeType[2] = 3.5` still throws an error.

Before every copy, answer clearly: do you need to separate the **reference variable**, the **array slots**, or also the **state of the objects that the elements point to**? Those three requirements lead to different code.
