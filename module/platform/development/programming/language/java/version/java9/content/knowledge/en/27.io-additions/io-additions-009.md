# More Specific Return Types in ByteBuffer Call Chains

## Objectives

Since Java 9, state-mutating methods inherited from `Buffer` in `ByteBuffer` have a more specific return type: `ByteBuffer` instead of `Buffer`.

This change uses **covariant return types**. It preserves the static type of the object across method chains, allowing subsequent calls to `ByteBuffer`-specific methods without casting.

The change lies in the API return types. The methods still operate on the same buffer and follow the same position, limit, and mark rules as before.

## 1. Buffer and ByteBuffer

`Buffer` is the abstract base class representing a stateful data region. `ByteBuffer` extends `Buffer` to read and write byte data.

A buffer has these primary states:

- **capacity:** total number of elements the buffer can hold.
- **limit:** current read or write limit; operations must not exceed limit.
- **position:** index of the next element to be read or written.
- **mark:** saved index to return to via `reset()`.

Methods such as `position(int)`, `limit(int)`, `mark()`, `reset()`, `clear()`, `flip()`, and `rewind()` are declared on the `Buffer` class. In Java 8, the return type of these methods was `Buffer`.

Because `ByteBuffer` is a subclass, Java 9 added overrides with the return type `ByteBuffer`. As a result, the result of a call can still be used as a ByteBuffer in the immediately following expression.

## 2. What Is a Covariant Return Type?

A covariant return type allows an overriding method to return a more specific subtype than the return type declared in the superclass method.

Simple example:

~~~java
class Parent {
    Parent reset() {
        return this;
    }
}

class Child extends Parent {
    @Override
    Child reset() {
        return this;
    }
}
~~~

`Child.reset()` overrides `Parent.reset()`, yet returns `Child`, which is a subtype of `Parent`. This is a valid override in Java.

Applied to ByteBuffer:

- The method in the base class Buffer returns Buffer.
- ByteBuffer overrides that method and returns ByteBuffer.
- Code calling the method on an expression of type ByteBuffer gets ByteBuffer back at compile time.

This change does not allocate a new buffer. Methods like `position(int)`, `limit(int)`, and `flip()` still mutate the state of the target object and return a reference to that same object.

## 3. ByteBuffer Methods with More Specific Return Types Since Java 9

Important overrides include:

| Method | Effect | Return type in ByteBuffer since Java 9 |
|---|---|---|
| `position(int newPosition)` | Sets the next read/write position | `ByteBuffer` |
| `limit(int newLimit)` | Sets the read/write limit | `ByteBuffer` |
| `mark()` | Saves the current position | `ByteBuffer` |
| `reset()` | Restores the marked position | `ByteBuffer` |
| `clear()` | Prepares the buffer for new writes | `ByteBuffer` |
| `flip()` | Switches from write mode to reading the written data | `ByteBuffer` |
| `rewind()` | Sets position to 0 to re-read | `ByteBuffer` |

These methods already existed before; the change in Java 9 is the more specific return type on the ByteBuffer class. Read/write methods like `put(byte)`, `putInt(int)`, and `get()` retain their own contracts: write methods return ByteBuffer for chaining, while `get()` returns a byte.

## 4. Before Java 9: Call Chains Lost the ByteBuffer Type

In Java 8, a call to `flip()` is typed with the return type `Buffer`. Therefore, the following code does not compile at source level Java 8:

~~~java
ByteBuffer buffer = ByteBuffer.allocate(8)
        .putInt(0x01020304)
        .flip();
~~~

The compiler reports an error because the final result has static type `Buffer`, which cannot be assigned directly to a `ByteBuffer` variable.

A Java 8-compatible way is to split operations into separate statements:

~~~java
ByteBuffer buffer = ByteBuffer.allocate(8);
buffer.putInt(0x01020304);
buffer.flip();
~~~

This works because `flip()` is invoked as a statement and its return value does not need to be assigned to a ByteBuffer variable.

## 5. Since Java 9: Preserving the ByteBuffer Type in Call Chains

With covariant return type overrides, you can write:

~~~java
ByteBuffer buffer = ByteBuffer.allocate(8)
        .putInt(0x01020304)
        .flip()
        .position(1)
        .limit(3);
~~~

Each state-mutating method returns ByteBuffer, so the next call in the chain still sees ByteBuffer methods.

You can continue calling `mark()`, `position(int)`, `reset()`, `clear()`, or `rewind()` in the same chain:

~~~java
buffer.position(1)
        .mark()
        .position(2)
        .reset();
~~~

After the chain above, position returns to the marked position 1.

The important point is that the compiler preserves the static type ByteBuffer throughout the expression. This is the main benefit of the Java 9 API change.

## 6. Understanding State Operations When Chaining

Chaining does not change the semantics of the methods. You must understand buffer state to avoid calling them in the wrong order.

### position(int)

Sets the next read or write position. The new value must be between 0 and the current limit. When position is moved below the saved mark, the mark is discarded.

### limit(int)

Sets a new limit between 0 and capacity. If the new limit is smaller than the current position, position is also adjusted down to the new limit. A mark beyond the new limit is discarded.

### mark() and reset()

`mark()` saves the current position. `reset()` restores position to the mark. If no valid mark exists or the mark was discarded due to state changes, `reset()` throws `InvalidMarkException`.

### clear()

Sets position to 0, limit to capacity, and discards the mark. This prepares the buffer for writing new data. `clear()` does not erase or zero out the underlying bytes; old data remains in memory but is no longer treated as active content by the buffer state.

### flip()

Used after writing to prepare for reading: limit is set to the current position, position returns to 0, and the mark is discarded. Only the newly written data falls within the readable region.

### rewind()

Sets position to 0 and discards the mark, while keeping limit unchanged. Used when re-reading the current data region.

Because these methods have distinct effects, avoid combining them into long chains if readers would find it hard to follow the state before and after each step.

## 7. Complete Runnable Example

File `ByteBufferChainDemo.java`:

~~~java
import java.nio.ByteBuffer;

public class ByteBufferChainDemo {
    public static void main(String[] args) {
        ByteBuffer buffer = ByteBuffer.allocate(8)
                .putInt(0x01020304)
                .put((byte) 0x05)
                .flip()
                .position(1)
                .limit(4)
                .mark()
                .position(2)
                .reset();

        System.out.println("position after reset: " + buffer.position());
        System.out.println("limit: " + buffer.limit());
        System.out.println("next byte: " + buffer.get());
        System.out.println("position after get: " + buffer.position());

        buffer.clear().position(2).limit(6).rewind();
        System.out.println("position after rewind: " + buffer.position());
        System.out.println("limit after rewind: " + buffer.limit());
    }
}
~~~

Compile and run with JDK 17 or later:

~~~bash
javac --release 17 -Xlint:all ByteBufferChainDemo.java
java ByteBufferChainDemo
~~~

Expected output:

~~~text
position after reset: 1
limit: 4
next byte: 2
position after get: 2
position after rewind: 0
limit after rewind: 6
~~~

Explanation:

1. `putInt(0x01020304)` writes four bytes, then `put((byte) 0x05)` writes one more byte.
2. `flip()` sets limit to 5 and position to 0 for reading.
3. `position(1)` and `limit(4)` select the byte region at indices 1 through 3.
4. `mark()` saves position 1; after position moves to 2, `reset()` restores position to 1.
5. `get()` reads the byte at index 1, which has value 2 under ByteBuffer's default big-endian byte order.
6. `clear()` resets write state; subsequent calls adjust position and limit, then rewind to the start of the current read region.

## 8. Checking the Difference via Source Level

You can use the same code snippet to observe the difference between the Java 8 and Java 9 APIs.

With Java 8:

~~~bash
javac --release 8 ByteBufferChainDemo.java
~~~

The chained assignment to ByteBuffer fails to compile because several methods are typed as returning Buffer.

With Java 9 or later:

~~~bash
javac --release 9 ByteBufferChainDemo.java
java ByteBufferChainDemo
~~~

The code compiles because the overrides in ByteBuffer return ByteBuffer. If a project needs Java 8 source-level compatibility, split state operations into separate statements or cast deliberately after understanding the return type.

## 9. Common Mistakes and Design Notes

| Situation | Cause | How to handle |
|---|---|---|
| Assigning the result of `flip()` to ByteBuffer when compiling at source level Java 8 | The return type was Buffer then | Split statements or raise source level to Java 9+ |
| Thinking covariant returns create a new buffer | Confusing return type with view-creating operations | Remember these state methods mutate the same object |
| Calling `reset()` without marking first | No valid mark exists | Call mark first or handle InvalidMarkException |
| Calling `get()` and chaining as if it returned ByteBuffer | `get()` returns a byte | Only chain methods returning ByteBuffer |
| Calling `clear()` and assuming data was erased | clear only resets position, limit, and mark | Overwrite data if clearing content is needed; handle sensitive data per requirements |
| Overly long chains obscuring read/write state transitions | Multiple consecutive state mutations | Split into named statements and comment when needed |
| Chaining while forgetting current bounds | position must stay within valid limit bounds | Verify capacity, limit, and position before setting state |

Chaining fits short, readable configuration steps. For complex read/write pipelines, separate writing, flipping, reading, and rewinding into clear steps for easier testing.

## 10. Checklist to Remember

- Java 9 added covariant overrides in ByteBuffer for state methods inherited from Buffer.
- Key methods include position(int), limit(int), mark(), reset(), clear(), flip(), and rewind().
- The more specific return type is ByteBuffer instead of Buffer.
- The change preserves static type ByteBuffer across call chains and removes the need for casts when chaining.
- The methods still mutate the state of the same buffer.
- clear() does not erase data; flip() prepares written data for reading; rewind() re-reads the current region.
- reset() requires a valid mark.
- get() returns a byte and cannot be chained like methods returning ByteBuffer.
- Check source level if the project needs Java 8 compatibility.
- Prefer short, readable chains whose state transitions are easy to verify.

Covariant return types in ByteBuffer make the API more fluent since Java 9: state operations return the exact ByteBuffer type, so they can be composed directly while retaining the concrete type at compile time.