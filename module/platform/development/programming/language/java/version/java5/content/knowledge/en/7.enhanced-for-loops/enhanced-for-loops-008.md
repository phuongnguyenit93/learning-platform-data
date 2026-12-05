# Mutating Elements vs. Replacing Collection Entries

The **for-each** loop (or *enhanced for*) was introduced in Java 5 and remains a very common way to iterate over arrays and collections. An easy-to-confuse point is that when the loop variable references an object, you can **mutate that object's state**, yet **assigning a different object to the loop variable does not replace the element in the collection**.

Two operations that look quite similar:

```java
for (Product product : products) {
    product.setPrice(100);                  // Sửa đối tượng đang được tham chiếu.
}

for (Product product : products) {
    product = new Product("NEW", 100);      // Chỉ gán lại biến cục bộ product.
}
```

In the illustrative snippet, suppose `Product` is a class with a `setPrice` method and a corresponding constructor. The first loop changes the state of the `Product` objects held by the list; the second loop **does not replace** the elements in `products`. This lesson explains why, how to perform each requirement properly, and caveats when collections are modifiable or unmodifiable.

## 1. How Does for-each Work with Elements?

General syntax of for-each:

```java
for (ElementType element : source) {
    // Xử lý element.
}
```

`source` must be an array or an object implementing `Iterable` appropriately. For a collection implementing `Iterable`, Java uses the `Iterator` mechanism to iterate sequentially over elements. A loop:

```java
for (String value : names) {
    System.out.println(value);
}
```

can be thought of as conceptually equivalent to:

```java
import java.util.Iterator;

for (Iterator<String> it = names.iterator(); it.hasNext(); ) {
    String value = it.next();
    System.out.println(value);
}
```

This illustrates the collection traversal mechanism, not a mechanical translation applied to every expression: for-each on **arrays** uses element positions, while a source expression may be evaluated according to specific language rules. The point to remember is that **the variable `value` is merely a local variable receiving the element's value on each iteration**, not a “slot” allowing you to replace a position in the source by assignment.

For primitive types like `int`, the loop variable receives a copy of the value. For reference types like `Product`, the loop variable receives **a copy of the reference** to the object, not an independent copy of the object.

## 2. Mutating Element Object State: Changes Observable Through the Collection

Consider a class with mutable state (*mutable object*):

```java
public class Product {
    private final String code;
    private int price;

    public Product(String code, int price) {
        this.code = code;
        this.price = price;
    }

    public String getCode() {
        return code;
    }

    public int getPrice() {
        return price;
    }

    public void setPrice(int price) {
        this.price = price;
    }
}
```

When a list stores `Product`, the elements inside the list are **references to objects**:

```java
import java.util.ArrayList;
import java.util.List;

List<Product> products = new ArrayList<Product>();
products.add(new Product("A", 100));
products.add(new Product("B", 200));

for (Product product : products) {
    product.setPrice(product.getPrice() + 10);
}

System.out.println(products.get(0).getPrice()); // 110
System.out.println(products.get(1).getPrice()); // 210
```

On each iteration:

1. The list holds a reference to a `Product` object.
2. The local variable `product` receives a copy of that reference.
3. Calling `product.setPrice(...)` **changes the `price` field of the object itself**.
4. Because the list still references the same object, reading again via `products.get(i)` sees the new value.

Conceptual diagram:

```text
products[0] ───────┐
                   ▼
              Product A (price = 100)
                   ▲
product ───────────┘

Sau product.setPrice(110):
products[0] và product vẫn trỏ tới Product A (price = 110).
```

**Condition:** the object must have mutable state through an appropriate API. `String`, `Integer`, and immutable value types have no setter that changes the content of that object itself. Mutating an object's state can also affect other references holding the same object, not just the current list.

### 2.1. Multiple Positions Referencing the Same Object

```java
Product shared = new Product("SHARED", 50);
List<Product> products = new ArrayList<Product>();
products.add(shared);
products.add(shared);

for (Product product : products) {
    product.setPrice(product.getPrice() + 10);
}

System.out.println(shared.getPrice());           // 70
System.out.println(products.get(0).getPrice());  // 70
System.out.println(products.get(1).getPrice());  // 70
```

The list has **two positions but only one object**. Each iteration mutates the same object again, so the price increases twice. When designing update operations, understand whether a collection contains independent references or multiple references pointing to the same object.

## 3. Reassigning the for-each Variable: Does Not Replace the Collection Entry

Compare this with reassigning the loop variable:

```java
List<Product> products = new ArrayList<Product>();
products.add(new Product("A", 100));

Product original = products.get(0);

for (Product product : products) {
    product = new Product("REPLACED", 999);
    System.out.println(product.getCode()); // REPLACED
}

System.out.println(products.get(0).getCode()); // A
System.out.println(products.get(0) == original); // true
```

The statement `product = new Product(...)` only changes **the reference currently held in the local variable `product`**. It does not call `List.set`, does not change positions in `products`, and does not make the original object disappear.

```text
Trước phép gán:
products[0] ──────► Product A
product ──────────► Product A

Sau product = new Product("REPLACED", 999):
products[0] ──────► Product A
product ──────────► Product REPLACED
```

Java always passes **by value** (*pass-by-value*). For objects, the value passed or assigned is the reference; assigning a new reference to a variable does not update another variable/component that previously held the same old reference.

**Do not confuse** reassigning `product` with calling `product.setPrice(...)`: assignment changes the reference variable, whereas the setter changes the object that the reference points to.

## 4. To Replace an Entry in a `List`: Use `set(index, value)`

If the goal is to place a **different** object at the same position, operate on the list's index:

```java
import java.util.ArrayList;
import java.util.List;

List<Product> products = new ArrayList<Product>();
products.add(new Product("A", 100));
products.add(new Product("B", 200));

Product oldFirst = products.get(0);

for (int i = 0; i < products.size(); i++) {
    Product current = products.get(i);
    products.set(i, new Product(current.getCode(), current.getPrice() + 10));
}

System.out.println(products.get(0).getPrice()); // 110
System.out.println(oldFirst.getPrice());        // 100
System.out.println(products.get(0) == oldFirst); // false
```

`List.set(index, newElement)` **replaces the reference at the specified position** and returns the old element. It does not alter the old object's state: if another variable still holds the reference `oldFirst`, that variable still points to the old object with price 100.

`set` is an element replacement operation that does not change the list's size. However, `List.set` is an **optional** operation per the `List` contract; list implementations that do not support modification will throw `UnsupportedOperationException`.

With `ArrayList`, index-based traversal is suitable. With some lists like `LinkedList`, repeated access via `get(i)` can be significantly costly; in that case consider `ListIterator` to traverse and replace.

## 5. Replacing Entries While Iterating with `ListIterator.set`

For-each makes reading each element concise, yet **does not give direct access to the current position for replacement**. If you need a traversal loop capable of replacing the element at the position just visited, `ListIterator<T>` is the right tool:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.ListIterator;

List<Product> products = new ArrayList<Product>(
        Arrays.asList(
                new Product("A", 100),
                new Product("B", 200)));

ListIterator<Product> it = products.listIterator();
while (it.hasNext()) {
    Product current = it.next();
    Product replacement =
            new Product(current.getCode(), current.getPrice() + 10);
    it.set(replacement);
}

System.out.println(products.get(0).getPrice()); // 110
System.out.println(products.get(1).getPrice()); // 210
```

`it.next()` returns the next element and identifies the element just traversed; `it.set(replacement)` **replaces the element just returned** with the new object. Reading from the list after the loop sees the new references.

Points to note:

- Standard `Iterator<T>` **does not have** a `set` method; `ListIterator<T>` provides entry replacement capability.
- `ListIterator.set` is only valid according to the appropriate iterator state, after `next()` or `previous()` and provided no `remove`/`add` operation has invalidated the condition for calling `set`. Calling out of sequence can throw `IllegalStateException`.
- Not every list supports `set`. An unmodifiable list may throw `UnsupportedOperationException`.
- `set` on an iterator and `set` on a list perform **slot replacement**; they differ from an object's setter such as `product.setPrice(...)`.

If the operation only aims to mutate the existing object's state, for-each is usually shorter and easier to understand. Choose `ListIterator.set` when the business requirement is genuinely **replacing objects** in a `List`.

## 6. Distinguishing Entry Replacement from Structural Collection Modification

Three kinds of operations must be separated:

| Operation | What Changes? | Example |
| --- | --- | --- |
| **Mutating an object** | Internal state of the object; the reference in the list stays the same | `product.setPrice(200)` |
| **Replacing an entry** | Reference at a `List` position; size usually stays the same | `products.set(i, other)`, `it.set(other)` |
| **Structural modification** | Adding/removing elements or altering structure per collection rules | `products.add(other)`, `products.remove(i)` |

With `ArrayList`, direct structural changes while an `Iterator`/for-each is iterating can cause the iterator to detect modification and throw `ConcurrentModificationException`:

```java
for (Product product : products) {
    // Cách viết nguy hiểm khi dùng ArrayList:
    // if (product.getPrice() == 0) {
    //     products.remove(product);
    // }
}
```

This exception can occur **even on a single thread**, without requiring two threads running concurrently. The *fail-fast* detection mechanism of many iterators is a best-effort bug-detection attempt, **not a guarantee that an exception will always be thrown** and not a thread-safe synchronization mechanism.

To remove elements while iterating over a list that supports removal, use the iterator itself:

```java
import java.util.Iterator;

Iterator<Product> it = products.iterator();
while (it.hasNext()) {
    Product product = it.next();
    if (product.getPrice() == 0) {
        it.remove(); // Xóa phần tử vừa được trả về bởi next().
    }
}
```

`Iterator.remove` is an optional operation: some iterators do not support it and may throw `UnsupportedOperationException`. If wanting to **add** elements while iterating over a `List`, consider `ListIterator.add`, with its corresponding state rules and mutability support.

**Subtle point:** `ArrayList.set(i, value)` normally does not count as a *structural* modification and usually does not trigger the iterator's `modCount` check to fail. Even so, calling `list.set(...)` directly inside for-each is misleading because the loop variable already received the element prior to replacement; prefer an indexed loop or `ListIterator.set` so intent is clear.

## 7. With `String` and Immutable Types, Changing Values Requires Replacing Entries

`String` is an immutable type: `toUpperCase()` creates a different string result when needed, **without modifying** the old string object:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

List<String> names = new ArrayList<String>(
        Arrays.asList("an", "binh"));

for (String name : names) {
    name = name.toUpperCase(); // Gán lại biến cục bộ; danh sách không đổi.
}

System.out.println(names); // [an, binh]
```

To store transformed results in the list:

```java
for (int i = 0; i < names.size(); i++) {
    names.set(i, names.get(i).toUpperCase());
}

System.out.println(names); // [AN, BINH]
```

Or create a **new result list**, useful when you do not want to modify the source list:

```java
List<String> upper = new ArrayList<String>();
for (String name : names) {
    upper.add(name.toUpperCase());
}
```

In cases where data may be `null`, clearly specify how to handle it before calling `toUpperCase()`. With immutable objects like `String` or `Integer`, transformations return a new value; updating the collection means replacing entries or building a new collection.

## 8. Arrays Share a Similar Distinction

For-each applies to arrays as well. With primitive arrays, the loop variable is a copy of the value:

```java
int[] numbers = {1, 2, 3};

for (int number : numbers) {
    number = number * 10;
}

System.out.println(numbers[0]); // 1, không đổi.

for (int i = 0; i < numbers.length; i++) {
    numbers[i] = numbers[i] * 10;
}

System.out.println(numbers[0]); // 10
```

With object arrays, you can mutate the object's content, but you cannot replace an array slot by assigning the for-each variable:

```java
Product[] products = {new Product("A", 100)};

for (Product product : products) {
    product.setPrice(150);        // Sửa trạng thái đối tượng.
    product = new Product("B", 200); // Không thay products[0].
}

System.out.println(products[0].getCode());  // A
System.out.println(products[0].getPrice()); // 150

products[0] = new Product("B", 200); // Thay ô mảng thật sự.
```

This reinforces the rule: for-each **does not create a proxy variable assignable directly into the source's slot**, whether the source is an array or a collection.

## 9. An Unmodifiable Collection Does Not Mean Immutable Elements

There are two independent questions:

1. **Can elements be added, removed, or replaced in the collection?**
2. **Are the element objects themselves mutable in state?**

An unmodifiable list can still hold references to mutable objects. For example:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<Product> mutableList = new ArrayList<Product>();
mutableList.add(new Product("A", 100));
List<Product> view = Collections.unmodifiableList(mutableList);

// Không được thay phần tử qua view:
// view.set(0, new Product("B", 200)); // Ném UnsupportedOperationException.

for (Product product : view) {
    product.setPrice(150); // Hợp lệ: đối tượng Product vẫn mutable.
}

System.out.println(view.get(0).getPrice()); // 150
```

`Collections.unmodifiableList` has existed for a long time and is still used in modern Java. It provides **a view disallowing list modification through that reference**, but does not automatically copy or freeze the state of objects inside. If `mutableList` continues to be modified elsewhere, `view` may reflect those changes.

Since **Java 9**, `List.of(...)` provides an unmodifiable list with shorter creation syntax; yet `List.of` disallowing structural/element replacement also **does not make mutable objects inside immutable**. `List.of` is not a Java 5 API; the Java 5-syntax examples in this lesson use `Collections.unmodifiableList`.

To genuinely protect data state, design immutable elements, create defensive copies, or control access according to business requirements.

## 10. Special Caution When Mutating `Set` Elements and `Map` Keys

For-each can iterate over a `Set<Product>`, and calling a setter on an object still mutates the object's state. However, **be especially cautious if the modified field participates in `equals()` or `hashCode()`**:

```java
for (Product product : productSet) {
    // Chỉ nên làm nếu price không ảnh hưởng equals/hashCode của phần tử
    // hoặc cấu trúc dữ liệu được thiết kế để xử lý thay đổi đó.
    product.setPrice(product.getPrice() + 10);
}
```

With hash-based `Set`s like `HashSet`, mutating data used to compute `hashCode` after the element has been added can cause `contains` or `remove` to fail to find the element as expected. Similarly, mutating the state of **a key already placed in a `HashMap`** can break lookup if that field participates in `equals/hashCode`.

With `TreeSet` and `TreeMap`, mutating state used for comparison/sorting can also violate invariants of the already-built structure. A safer design is to use immutable identifying attributes for keys/elements, or explicitly remove and re-add using the appropriate API when identity must change.

For `Map`, if you need to **replace the value associated with a key**, call `map.put(key, newValue)` or use `Map.Entry.setValue` when the view/implementation supports it, rather than reassigning the local variable while iterating `entrySet()`:

```java
import java.util.HashMap;
import java.util.Map;

Map<String, Integer> counts = new HashMap<String, Integer>();
counts.put("A", Integer.valueOf(1));

for (Map.Entry<String, Integer> entry : counts.entrySet()) {
    entry.setValue(Integer.valueOf(entry.getValue().intValue() + 1));
}

System.out.println(counts.get("A")); // 2
```

`Map.Entry.setValue` is an optional operation; some entry types do not support it and may throw `UnsupportedOperationException`. The example uses `HashMap` to illustrate a supported case.

## 11. Complete Java 5 Example: Mutating State and Replacing Entries

The program `ForEachMutationDemo.java` below is self-contained and uses Java 5 APIs still used today. The printed output lets you observe two different operations on the same list.

```java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.ListIterator;

public class ForEachMutationDemo {
    static final class Product {
        private final String code;
        private int price;

        Product(String code, int price) {
            this.code = code;
            this.price = price;
        }

        String getCode() {
            return code;
        }

        int getPrice() {
            return price;
        }

        void setPrice(int price) {
            this.price = price;
        }

        public String toString() {
            return code + ":" + price;
        }
    }

    public static void main(String[] args) {
        List<Product> products = new ArrayList<Product>();
        products.add(new Product("A", 100));
        products.add(new Product("B", 200));

        Product previousFirst = products.get(0);

        // 1. Sửa trạng thái của chính các đối tượng đang được lưu.
        for (Product product : products) {
            product.setPrice(product.getPrice() + 10);
        }
        System.out.println(products); // [A:110, B:210]
        System.out.println(previousFirst == products.get(0)); // true

        // 2. Chỉ gán lại biến cục bộ, không thay các phần tử.
        for (Product product : products) {
            product = new Product(product.getCode(), 0);
        }
        System.out.println(products); // [A:110, B:210]

        // 3. Thay các phần tử bằng đối tượng mới.
        ListIterator<Product> iterator = products.listIterator();
        while (iterator.hasNext()) {
            Product old = iterator.next();
            iterator.set(new Product(old.getCode(), old.getPrice() * 2));
        }
        System.out.println(products); // [A:220, B:420]
        System.out.println(previousFirst == products.get(0)); // false
        System.out.println(previousFirst.getPrice()); // 110

        // 4. Xóa an toàn qua Iterator, không sửa cấu trúc trực tiếp
        //    bằng products.remove(...) trong for-each.
        Iterator<Product> filter = products.iterator();
        while (filter.hasNext()) {
            if (filter.next().getPrice() > 300) {
                filter.remove();
            }
        }
        System.out.println(products); // [A:220]
    }
}
```

Notice `previousFirst` still references object A **before it was replaced**. After step 3, the list holds a new object A, while `previousFirst` continues pointing to the old A with price 110. That is concrete proof that **replacing an entry** is not synonymous with **mutating the old object**.

## 12. Selection Table by Goal

| Goal | Appropriate Approach | Notes |
| --- | --- | --- |
| Read or process each element | `for (T value : values)` | Clear syntax, no manual iterator management needed |
| Mutate state of an existing mutable object | `for (T value : values) value.update(...)` | All references to the same object observe the change |
| Replace an object in a `List` | `list.set(index, replacement)` | Requires position and a list allowing `set` |
| Replace entries sequentially while iterating a `List` | `ListIterator.set(replacement)` | Requires a valid `next`/`previous` call prior to `set` |
| Remove elements during iteration | `Iterator.remove()` | Iterator/list must support the operation |
| Create new data without mutating the source | Iterate and `add` to a new result collection | Explicitly decide whether deep copying objects is needed |
| Transform strings/immutable values | `list.set(i, transform(list.get(i)))` or create a new list | Reassigning the for-each variable does not alter the source |
| Replace an array element | `array[index] = replacement` | For-each does not allow direct assignment to an array slot |

## 13. Common Errors

**Error 1 — Thinking `element = newValue` modifies the list.** The for-each variable is only a local variable. To replace a `List` slot, use `List.set` or `ListIterator.set`.

**Error 2 — Thinking `element.setX(...)` creates a new element.** The setter mutates the current object's state; anyone holding the old reference also sees the result.

**Error 3 — Removing directly from `ArrayList` inside for-each.** This can cause `ConcurrentModificationException` when the iterator continues iterating. Use `Iterator.remove` or a filtering strategy that creates a new collection.

**Error 4 — Thinking `unmodifiableList` makes all elements immutable.** It only blocks list modification through the view; mutable objects inside the list can still change state.

**Error 5 — Modifying an identifying field of an element inside a `HashSet` or a key of a `HashMap`.** If that field participates in `equals/hashCode`, lookup results may no longer be accurate. Consider designing immutable identifiers.

**Error 6 — Assuming every `List` supports `set` or `remove`.** Some lists are read-only or only support certain modification operations. Rely on the implementation's contract, not on Java syntax.

## 14. Practice Exercises

1. Given `List<String> codes = new ArrayList<String>(Arrays.asList("a", "b"));`, predict the result after `for (String code : codes) { code = code.toUpperCase(); }`. Rewrite using `ListIterator.set` so the list becomes `["A", "B"]`.
2. Create a `List<Product>` of two products, use for-each to increase each product's price by 15. Then replace each `Product` with a new instance having the same code and price increased by 15. Keep a reference to an old object to demonstrate the difference.
3. Add **the same** `Product` to a list twice and then increase the price inside for-each. Explain why the price changes twice and propose how to update each object exactly once when business logic requires it.
4. Write a snippet removing products priced at 0 using `Iterator.remove`; explain why using `products.remove(product)` inside for-each is not a safe choice for `ArrayList`.
5. Explain how calling a setter on an element of `Collections.unmodifiableList` differs from calling `list.set(index, value)`. With `HashSet`, what extra check is needed before mutating a field of an element?

**Remember:** for-each provides a **local variable receiving the element value on each iteration**. If the value is a reference, you can mutate the mutable object it points to; **reassigning the variable does not replace the element in the source**. Replace `List` positions using `set` or `ListIterator.set`, remove during iteration using `Iterator.remove` when supported, and keep object mutation, entry replacement, structural modification, and collection immutability distinct.
