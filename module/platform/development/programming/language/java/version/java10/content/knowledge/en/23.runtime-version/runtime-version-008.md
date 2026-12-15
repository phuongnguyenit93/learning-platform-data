# Runtime.Version: `equals`, `equalsIgnoreOptional`, and `hashCode` in Java 10+

## 1. Objectives and Core Principles

When Java needs to determine **whether two runtime versions are the same version**, `java.lang.Runtime.Version` provides two different definitions of "equality":

1. **`equals(Object)`**: two versions are equal when they represent the **same full version**, including the **optional information `OPT`**.
2. **`equalsIgnoreOptional(Object)`**: compares versions **ignoring only the optional build identification info `OPT`**; all other parts must still be equivalent.

`hashCode()` is the **standard hash function of the object**, matching the `equals(Object)` contract. **There is no `hashCodeIgnoreOptional()` in the `Runtime.Version` API**. This is especially important when using versions as keys in a `HashMap` or elements in a `HashSet`.

Intuitive example:

~~~java
Runtime.Version a = Runtime.Version.parse("21.0.2+13-LTS");
Runtime.Version b = Runtime.Version.parse("21.0.2+13-vendor");

System.out.println(a.equals(b));               // false
System.out.println(a.equalsIgnoreOptional(b)); // true
~~~

`a` and `b` share the same numeric components `21.0.2` and BUILD `13`, yet their `OPT` values are `LTS` and `vendor` respectively:

~~~text
21.0.2+13-LTS
│     │  └──── OPT = LTS
│     └─────── BUILD = 13
└───────────── VNUM = 21.0.2

21.0.2+13-vendor
│     │  └──── OPT = vendor
│     └─────── BUILD = 13
└───────────── VNUM = 21.0.2
~~~

**Conclusion:** `equalsIgnoreOptional` is **not** a loose comparison that "only compares the main Java number." It **still evaluates numeric version components, PRE, and BUILD**. Only OPT is ignored.

`Runtime.Version` was introduced in Java 9, while the time-based release versioning model and component names `FEATURE/INTERIM/UPDATE/PATCH` were established in Java 10 under **JEP 322**. The `equals`, `equalsIgnoreOptional`, `hashCode`, and corresponding comparison methods **remain current APIs**.

## 2. Quick Recap of Version Structure — Especially `OPT`

A standard version string accepted by `Runtime.Version.parse` has numeric part `VNUM`, optionally followed by `PRE`, `BUILD`, and `OPT`. The syntax takes these forms:

~~~text
$VNUM(-$PRE)?+$BUILD(-$OPT)?
$VNUM-$PRE(-$OPT)?
$VNUM(+-$OPT)?
~~~

| Component | Example | Meaning |
| --- | --- | --- |
| `VNUM` | `21.0.2` | Numeric version components |
| `PRE` | `ea` in `21-ea+13` | Pre-release label |
| `BUILD` | `13` in `21+13` | Build number |
| `OPT` | `LTS` in `21+13-LTS` | Additional build identifying info |

Distinctions to memorize:

~~~text
21-ea        → PRE=ea, BUILD absent, OPT absent
21+-ea       → PRE absent, BUILD absent, OPT=ea
21+13        → PRE absent, BUILD=13, OPT absent
21+13-LTS    → PRE absent, BUILD=13, OPT=LTS
21-ea+13     → PRE=ea, BUILD=13, OPT absent
~~~

You cannot simply split the string on `-` and assume the trailing label is PRE, because `-LTS` after BUILD is OPT. The API provides standard getters:

~~~java
Runtime.Version version =
        Runtime.Version.parse("21.0.2-ea+13-LTS");

System.out.println(version.version());              // [21, 0, 2]
System.out.println(version.pre().orElse("<none>"));  // ea
System.out.println(version.build().orElse(-1));      // 13
System.out.println(version.optional().orElse("?"));  // LTS
~~~

`pre()` and `optional()` return `Optional<String>`; `build()` returns `Optional<Integer>`; `version()` returns an unmodifiable `List<Integer>`. Absence yields an empty `Optional` — **distinct from having BUILD=0**.

An OPT label like `LTS` itself is **version-string metadata**; `equalsIgnoreOptional` ignores this label for comparison purposes, but does not prove two JDK vendors have equivalent patches, licenses, support commitments, or quality.

## 3. `equals(Object)` — Full Equality

Signature:

~~~java
public boolean equals(Object obj)
~~~

Two `Runtime.Version` instances are equal under `equals` when they represent the **same version string under the `Runtime.Version` model**. That includes all components recognized by the parser, **including `OPT`**.

~~~java
var a = Runtime.Version.parse("21.0.2+13-LTS");
var same = Runtime.Version.parse("21.0.2+13-LTS");
var otherOptional = Runtime.Version.parse("21.0.2+13-vendor");

System.out.println(a.equals(same));          // true
System.out.println(a.equals(otherOptional)); // false
~~~

**Not reference comparison:** `a` and `same` were created by two separate `parse` calls, yet they are **equal by value**.

Do not write `a == same` to determine whether they are the same version. `Runtime.Version` is a **value-based class**; using reference equality `==`, `System.identityHashCode(...)`, or identity-based monitor synchronization should be avoided. Values are compared with `equals`.

### `equals(null)` and Wrong-Type Objects

~~~java
var v = Runtime.Version.parse("21+13-LTS");

System.out.println(v.equals(null));          // false
System.out.println(v.equals("21+13-LTS"));   // false
~~~

A `String` with the same text is not a `Runtime.Version`. Call `Runtime.Version.parse(...)` when converting a **valid version string** into an object before comparing it with another `Runtime.Version`.

### Do Not Confuse with `toString()` or Normalizing a Product Name

`Runtime.Version.toString()` returns the represented version string. It does **not** include all metadata about vendor, JVM name, OS name, installation path, patch policy, or distribution details.

If two strings have different OPT, `equals` distinguishes them according to version-string info. Yet **`equals` is not a check that two runtimes share the same binary or security status**; verifying those requires info outside the version string.

## 4. `equalsIgnoreOptional(Object)` — Ignoring Only `OPT`

Signature:

~~~java
public boolean equalsIgnoreOptional(Object obj)
~~~

This method preserves type checking and version component comparison while **ignoring the optional build information `OPT`**.

~~~java
var a = Runtime.Version.parse("21.0.2+13-LTS");
var b = Runtime.Version.parse("21.0.2+13-vendor");
var noOptional = Runtime.Version.parse("21.0.2+13");

System.out.println(a.equalsIgnoreOptional(b));          // true
System.out.println(a.equalsIgnoreOptional(noOptional)); // true
~~~

In both comparisons above, **VNUM, PRE, and BUILD are identical**; only OPT changed or was omitted entirely.

### What `equalsIgnoreOptional` Does NOT Ignore

**1. Does not ignore BUILD**

~~~java
var a = Runtime.Version.parse("21.0.2+13-LTS");
var b = Runtime.Version.parse("21.0.2+14-vendor");

System.out.println(a.equalsIgnoreOptional(b)); // false
~~~

`13` and `14` are two different BUILDs. `IgnoreOptional` does not mean "ignore build."

**2. Does not ignore PRE**

~~~java
var a = Runtime.Version.parse("21.0.2+13-LTS");
var b = Runtime.Version.parse("21.0.2-ea+13-LTS");

System.out.println(a.equalsIgnoreOptional(b)); // false
~~~

`b` has PRE `ea`, while `a` has no PRE, so they are not equivalent even when ignoring OPT.

**3. Does not ignore VNUM numeric parts**

~~~java
var a = Runtime.Version.parse("21.0.2+13-LTS");
var b = Runtime.Version.parse("21.0.3+13-vendor");

System.out.println(a.equalsIgnoreOptional(b)); // false
~~~

`UPDATE` differs between `21.0.2` and `21.0.3`, so ignoring OPT does not make the two versions equal.

**4. Does not turn `null` or wrong-type input into a valid version**

~~~java
var v = Runtime.Version.parse("21.0.2+13-LTS");

System.out.println(v.equalsIgnoreOptional(null)); // false
System.out.println(
        v.equalsIgnoreOptional("21.0.2+13-LTS"));  // false
~~~

Like `equals`, the method requires the other object to be a `Runtime.Version`. When the argument is another type, no automatic string parsing occurs.

### When Should OPT Be Ignored?

Useful when asking: "Do two builds have the **same version numbers, PRE, and BUILD**, while differing extra labels do not matter for this task?"

Examples:

- Grouping log lines sharing `21.0.2+13` despite different build labels like `LTS` or `vendor`, **if the application deliberately chooses to ignore OPT**.
- Comparing runtimes at the VNUM/PRE/BUILD level when policy only specifies those components.
- Organizing equivalence reports around a "version core," excluding optional identifying strings.

Do not ignore OPT when distributor identification itself is required to distinguish packages or debug issues. And **do not conclude two builds are byte-for-byte identical** solely from `equalsIgnoreOptional=true`.

## 5. Comparison Table of Cases

Assume `a` is `21.0.2+13-LTS`:

| Object `b` | `a.equals(b)` | `a.equalsIgnoreOptional(b)` | Reason |
| --- | --- | --- | --- |
| `21.0.2+13-LTS` | `true` | `true` | All components match |
| `21.0.2+13-vendor` | `false` | `true` | Differs only in OPT |
| `21.0.2+13` | `false` | `true` | Only missing OPT |
| `21.0.2+14-LTS` | `false` | `false` | BUILD differs |
| `21.0.2-ea+13-LTS` | `false` | `false` | PRE differs |
| `21.0.3+13-LTS` | `false` | `false` | VNUM differs |
| `null` | `false` | `false` | Not a Version |
| `"21.0.2+13-LTS"` of type String | `false` | `false` | Wrong object type |

The table clearly shows the relationship: **`a.equals(b) == true` always implies `a.equalsIgnoreOptional(b) == true`**. The converse is **false**, because two strings can differ in OPT.

When an application switches from full comparison to ignoring OPT, it **broadens the equivalence group** by merging optional labels; it must never merge versions differing in BUILD/PRE/VNUM.

## 6. `hashCode()` — Contract of `equals`, NOT `equalsIgnoreOptional`

Signature:

~~~java
public int hashCode()
~~~

`Runtime.Version.hashCode()` returns a hash value serving structures like `HashMap` and `HashSet`. Java's `Object.hashCode` contract specifies:

> If two objects are equal according to `equals(Object)`, they must have the same hash code within the same execution.

Things that **must not** be inferred:

- Two versions **unequal under `equals`** are not required to have distinct hash codes; **hash collisions** can happen.
- Two versions **equal under `equalsIgnoreOptional`** are not guaranteed to have equal hash codes by the `equalsIgnoreOptional` contract.
- There is no `Runtime.Version.hashCodeIgnoreOptional()` method in the current API.
- The specific numeric value of `hashCode()` is not a version code; do not persist it for cross-system exchange or hardcode it in cross-JDK tests.
- `hashCode()` is **not** a cryptographic hash; do not use it to verify JDK file integrity, digital signatures, or builds.

### Testing the Contract Properly

~~~java
var a = Runtime.Version.parse("21.0.2+13-LTS");
var same = Runtime.Version.parse("21.0.2+13-LTS");

System.out.println(a.equals(same)); // true
System.out.println(
        a.hashCode() == same.hashCode()); // true
~~~

Two `parse` calls can create two objects, yet `equals` is `true` so their hash codes **must** match. That is an invariant worth testing.

### The Ignore-OPT Case

~~~java
var a = Runtime.Version.parse("21.0.2+13-LTS");
var b = Runtime.Version.parse("21.0.2+13-vendor");

System.out.println(a.equalsIgnoreOptional(b)); // true
System.out.println(a.equals(b));               // false
~~~

Here you **must not** assert:

~~~java
// No contract guarantees:
// a.hashCode() == b.hashCode()
// Merely because a.equalsIgnoreOptional(b) == true.
~~~

When hashing, `HashMap` and `HashSet` apply the **`equals`** contract, not an alternative comparison method like `equalsIgnoreOptional`. If you want to hash by "ignoring OPT," create a **normalized key with its own `equals/hashCode`** or pick a data structure supporting an appropriate comparison strategy.

### Do Not Equate Hash with Identity

`Runtime.Version` is **value-based**. `System.identityHashCode(v)` or `v == other` reflects object identity, which callers of this class are advised not to rely on. `v.hashCode()` is a hash of the **value under `equals`**, not a tool for determining whether two variables reference the same instance.

## 7. Implications for `HashSet` and `HashMap`

### `HashSet<Runtime.Version>` Keeps Two Versions Differing Only in OPT as Two Elements

~~~java
import java.util.HashSet;
import java.util.Set;

var a = Runtime.Version.parse("21.0.2+13-LTS");
var b = Runtime.Version.parse("21.0.2+13-vendor");

Set<Runtime.Version> versions = new HashSet<>();
versions.add(a);
versions.add(b);

System.out.println(versions.size()); // 2
~~~

Why is it 2?

`HashSet` uses `hashCode` and `equals` to determine duplicate elements. Because `a.equals(b)` is `false`, they are **two distinct values** to `HashSet`, even though `a.equalsIgnoreOptional(b)` is `true`.

`HashSet` does not somehow "discover" `equalsIgnoreOptional` and choose to use it.

### `contains` Also Checks Using `equals`

~~~java
Set<Runtime.Version> set = new HashSet<>();
set.add(a);

System.out.println(set.contains(b)); // false
~~~

If the application needs an equality relation that disregards OPT, that statement **does not fulfill** that intent.

### `HashMap<Runtime.Version, Value>` Also Distinguishes OPT

~~~java
import java.util.HashMap;
import java.util.Map;

Map<Runtime.Version, String> notes = new HashMap<>();
notes.put(a, "first");

System.out.println(notes.get(b)); // null
~~~

`notes.get(b)` is `null` because `b` does not equal `a` under `equals`, and only key `a` exists in the map. This is not because `HashMap` "lacks Java 10 support"; it is the general `Map` key contract.

**Do not try to force two version objects to have identical hash codes** with workarounds. Colliding hash codes do not make `equals` true; the map will still store two distinct keys in the same bucket.

## 8. Natural Comparison and Ignoring `OPT`

`Runtime.Version` implements `Comparable<Runtime.Version>`. It has two ways to sort:

~~~java
int full = a.compareTo(b);
int ignoringOpt = a.compareToIgnoreOptional(b);
~~~

According to documentation:

- `compareTo` checks **VNUM → PRE → BUILD → OPT** in sequence.
- `compareToIgnoreOptional` checks similarly while **omitting OPT**.

Consistency is vital:

~~~text
a.compareTo(b) == 0
     ↔ a.equals(b)

a.compareToIgnoreOptional(b) == 0
     ↔ a.equalsIgnoreOptional(b)
~~~

This is why the Javadoc advises **pairing the comparison method with its matching equality method**.

Example:

~~~java
var a = Runtime.Version.parse("21.0.2+13-LTS");
var b = Runtime.Version.parse("21.0.2+13-vendor");

System.out.println(a.compareTo(b) != 0);              // true
System.out.println(a.compareToIgnoreOptional(b) == 0); // true
~~~

Do not mix an "already equal" check under `equalsIgnoreOptional` with a sorting algorithm using `compareTo` and expect the same grouping behavior.

### Do Not Confuse `compareToIgnoreOptional` with Comparing FEATURE Only

Two versions with the same FEATURE, yet different BUILDs, still differ under `compareToIgnoreOptional`:

~~~java
var b13 = Runtime.Version.parse("21.0.2+13-LTS");
var b14 = Runtime.Version.parse("21.0.2+14-vendor");

System.out.println(
        b13.compareToIgnoreOptional(b14) < 0); // true
~~~

If business logic only cares about compatibility **by FEATURE**, use `feature()` or an appropriate policy. Do not describe "ignore OPT" as "ignore all build metadata."

## 9. `TreeSet` with an `OPT`-Ignoring Comparator: Convenient, but Know the Limits

`TreeSet` uses its comparator's ordering to decide whether **two elements share the same sort key**. You can pass:

~~~java
import java.util.TreeSet;

TreeSet<Runtime.Version> versions =
        new TreeSet<>(Runtime.Version::compareToIgnoreOptional);

var a = Runtime.Version.parse("21.0.2+13-LTS");
var b = Runtime.Version.parse("21.0.2+13-vendor");

versions.add(a);
versions.add(b);

System.out.println(versions.size()); // 1
System.out.println(versions.contains(b)); // true
~~~

`compareToIgnoreOptional(a,b) == 0`, so `TreeSet` treats the two values as occupying the same position in the sorted structure and keeps only one representative. **It does not turn `a.equals(b)` into true**, nor does it alter `hashCode`.

**Warning regarding the `Set` contract:** The Java Collections Framework recommends that comparators used for sorted sets be **consistent with `equals`**. The ignore-OPT comparator is **inconsistent** with `Runtime.Version.equals`, so this `TreeSet` may sort as desired while no longer obeying the full `equals`-based `Set` contract. Operations interacting with other collections, equality checks, or conversions can produce surprises.

Therefore, if an application genuinely needs **a set of builds ignoring OPT** and wants to use standard `HashSet`/`HashMap`, it is better to create a custom **normalized key type** as shown next. Use the ignore-OPT comparator primarily when you fully understand and accept comparator-consistent semantics, not as a general substitute for `equals`.

### `TreeMap` Is Similar

`TreeMap` also distinguishes keys via its comparator. With the ignore-OPT comparator, `put(a, value1)` followed by `put(b, value2)` will update the value at the same comparison slot rather than creating two entries. If you need both to retain exact versions and know they share a "version core," store a data structure reflecting both layers of identity.

## 10. Solution for HashMap/HashSet When OPT Must Be Ignored: A Normalized Key Type

If business logic wants versions to be equal when **VNUM, PRE, and BUILD match** regardless of OPT, define a **key** type whose own `equals/hashCode` also ignores OPT.

With Java 17+, you can use a `record` to get `equals` and `hashCode` automatically covering exactly the declared fields:

~~~java
import java.util.List;

record CoreVersion(
        List<Integer> numbers,
        String pre,
        Integer build) {

    static CoreVersion of(Runtime.Version v) {
        return new CoreVersion(
                List.copyOf(v.version()),
                v.pre().orElse(null),
                v.build().orElse(null));
    }
}
~~~

**This is an illustrative `record` declaration**, without a standalone `main`. `record` became a standard feature in Java 16, so the example requires **JDK 17+**; the `Runtime.Version` methods being learned still belong to the Java 10+ API.

Key fields:

1. `numbers`: `VNUM` list of numeric components.
2. `pre`: PRE label or `null` if absent.
3. `build`: BUILD or `null` if absent — **distinct from BUILD=0**.

**OPT is not declared**, so the record automatically compares/hashes on the components **excluding OPT**. `List.copyOf(v.version())` yields an unmodifiable numeric list; `version()` already returns an unmodifiable list, yet defensive copying makes the key's intent clear.

~~~java
var a = Runtime.Version.parse("21.0.2+13-LTS");
var b = Runtime.Version.parse("21.0.2+13-vendor");

System.out.println(CoreVersion.of(a).equals(CoreVersion.of(b)));
// true
~~~

### HashSet Using CoreVersion

~~~java
var keys = new java.util.HashSet<CoreVersion>();

keys.add(CoreVersion.of(a));
keys.add(CoreVersion.of(b));

System.out.println(keys.size()); // 1
~~~

Now `HashSet` uses `CoreVersion.equals` and `CoreVersion.hashCode` generated from the record fields. Both **simultaneously ignore OPT** because the key type omits that field, keeping the hashing and equality contracts **consistent**.

This is a key difference from using `Runtime.Version` directly as a key and trying to work around it externally with `equalsIgnoreOptional`.

### Case of Absent BUILD vs. BUILD=0

~~~java
var absent = CoreVersion.of(Runtime.Version.parse("21"));
var zero = CoreVersion.of(Runtime.Version.parse("21+0"));

System.out.println(absent.equals(zero)); // false
~~~

Here `build=null` and `build=0` differ. That aligns with the intent "ignore OPT while preserving BUILD." Calling `v.build().orElse(0)` when constructing the key would **accidentally merge** two distinct cases.

### Be Careful with Mutable Record Components

In `CoreVersion`, the fields are an unmodifiable `List<Integer>`, immutable `String`, and `Integer`. It is suitable as a hash key. For other records having mutable components like `ArrayList`, simply being a `record` does not guarantee immutability; defensive copying and proper `equals/hashCode` design remain necessary.

## 11. Complete, Runnable Java Program with Deterministic Stdout

Save the file **`VersionEqualityDemo.java`** and compile with **JDK 17+**. The program uses `record` to illustrate a normalized key; all `Runtime.Version` APIs used have been present since Java 10 or earlier.

~~~java
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.TreeSet;

public class VersionEqualityDemo {

    record Core(List<Integer> nums, String pre, Integer build) {
        static Core of(Runtime.Version v) {
            return new Core(
                    List.copyOf(v.version()),
                    v.pre().orElse(null),
                    v.build().orElse(null));
        }
    }

    public static void main(String[] args) {
        Runtime.Version a =
                Runtime.Version.parse("21.0.2+13-LTS");
        Runtime.Version b =
                Runtime.Version.parse("21.0.2+13-vendor");
        Runtime.Version same =
                Runtime.Version.parse("21.0.2+13-LTS");
        Runtime.Version noOpt =
                Runtime.Version.parse("21.0.2+13");
        Runtime.Version differentBuild =
                Runtime.Version.parse("21.0.2+14-LTS");
        Runtime.Version early =
                Runtime.Version.parse("21.0.2-ea+13-LTS");

        System.out.println("a=" + a);
        System.out.println("aEqualsB=" + a.equals(b));
        System.out.println(
                "aIgnoreOptB=" + a.equalsIgnoreOptional(b));
        System.out.println(
                "aEqualsSame=" + a.equals(same));

        System.out.println(
                "sameHashForEqual="
                + (a.hashCode() == same.hashCode()));
        System.out.println(
                "stableHash=" + (a.hashCode() == a.hashCode()));

        System.out.println("aEqualsNull=" + a.equals(null));
        System.out.println(
                "ignoreOptNull=" + a.equalsIgnoreOptional(null));
        System.out.println(
                "aEqualsString=" + a.equals("21.0.2+13-LTS"));
        System.out.println(
                "ignoreOptString="
                + a.equalsIgnoreOptional("21.0.2+13-LTS"));

        System.out.println(
                "strictCompareNonZero=" + (a.compareTo(b) != 0));
        System.out.println(
                "ignoreOptCompareZero="
                + (a.compareToIgnoreOptional(b) == 0));

        System.out.println(
                "ignoreOptNoOpt=" + a.equalsIgnoreOptional(noOpt));
        System.out.println(
                "strictNoOpt=" + a.equals(noOpt));
        System.out.println(
                "ignoreOptOtherBuild="
                + a.equalsIgnoreOptional(differentBuild));
        System.out.println(
                "ignoreOptEarly=" + a.equalsIgnoreOptional(early));

        var versions = new HashSet<Runtime.Version>(
                List.of(a, b));

        System.out.println("hashSetSize=" + versions.size());

        var onlyA = new HashSet<Runtime.Version>(
                List.of(a));

        System.out.println(
                "hashSetLookupOtherOpt=" + onlyA.contains(b));

        var cache = new HashMap<Runtime.Version, String>();
        cache.put(a, "first");

        System.out.println(
                "mapLookupOtherOpt=" + cache.get(b));

        var strictSorted = new TreeSet<Runtime.Version>();
        strictSorted.add(a);
        strictSorted.add(b);

        System.out.println(
                "treeSetStrictSize=" + strictSorted.size());

        var ignoreSorted = new TreeSet<Runtime.Version>(
                Runtime.Version::compareToIgnoreOptional);

        ignoreSorted.add(a);
        ignoreSorted.add(b);

        System.out.println(
                "treeSetIgnoreSize=" + ignoreSorted.size());
        System.out.println(
                "treeSetIgnoreContainsB=" + ignoreSorted.contains(b));

        var keys = new HashSet<Core>();
        keys.add(Core.of(a));
        keys.add(Core.of(b));

        System.out.println(
                "coreKeysEqual=" + Core.of(a).equals(Core.of(b)));
        System.out.println(
                "coreKeySetSize=" + keys.size());
        System.out.println(
                "coreDiffBuild="
                + !Core.of(a).equals(Core.of(differentBuild)));
    }
}
~~~

Run:

~~~bash
javac VersionEqualityDemo.java
java VersionEqualityDemo
~~~

**`stdout` verified on JDK 24:**

~~~text
a=21.0.2+13-LTS
aEqualsB=false
aIgnoreOptB=true
aEqualsSame=true
sameHashForEqual=true
stableHash=true
aEqualsNull=false
ignoreOptNull=false
aEqualsString=false
ignoreOptString=false
strictCompareNonZero=true
ignoreOptCompareZero=true
ignoreOptNoOpt=true
strictNoOpt=false
ignoreOptOtherBuild=false
ignoreOptEarly=false
hashSetSize=2
hashSetLookupOtherOpt=false
mapLookupOtherOpt=null
treeSetStrictSize=2
treeSetIgnoreSize=1
treeSetIgnoreContainsB=true
coreKeysEqual=true
coreKeySetSize=1
coreDiffBuild=true
~~~

How to interpret the results:

1. `aEqualsB=false` while `aIgnoreOptB=true` — the two builds differ only in OPT.
2. `aEqualsSame=true`, `sameHashForEqual=true` — pairs equal under `equals` must share the same hash code.
3. `stableHash=true` — the test instance does not change its value within the same run; tests **do not depend on a specific numeric hash value**.
4. `aEqualsNull=false` and `ignoreOptNull=false` — passing null to either equality method returns false, rather than throwing NPE as ordering comparison with null does.
5. `aEqualsString=false` and `ignoreOptString=false` — an unparsed String is not a `Runtime.Version`.
6. `strictCompareNonZero=true` and `ignoreOptCompareZero=true` — the two ordering methods match the two equality definitions.
7. `ignoreOptNoOpt=true` — only absent OPT is ignored; `ignoreOptOtherBuild=false` and `ignoreOptEarly=false` — differing BUILD and PRE still make them unequal.
8. `hashSetSize=2`, `hashSetLookupOtherOpt=false`, and `mapLookupOtherOpt=null` — standard hash collections use `equals/hashCode`, not `equalsIgnoreOptional`.
9. `treeSetStrictSize=2`, `treeSetIgnoreSize=1` — the comparator alters the "same sort slot" relationship; keep in mind the warning about comparators inconsistent with `equals`.
10. `coreKeysEqual=true` and `coreKeySetSize=1` — the `record Core` key ignores OPT **in both equality and hashCode**, making it much better suited when hashing by version core.

The program only parses fixed version strings, so the output does not depend on the running runtime's Java feature number. It avoids printing raw hash values or the installed runtime's build string to avoid depending on implementation details.

## 12. Handling Null, Invalid Versions, and Exceptions

### `equals` / `equalsIgnoreOptional` Accept `Object`

Both methods accept `Object`:

~~~java
boolean e1 = a.equals(null);               // false
boolean e2 = a.equalsIgnoreOptional(null); // false
~~~

Do not confuse them with the two ordering comparison methods:

~~~java
// The following calls can throw NullPointerException:
a.compareTo(null);
a.compareToIgnoreOptional(null);
~~~

Handle null early when building comparison policies:

~~~java
if (candidate == null) {
    // Reject, skip, or handle according to business contract.
}
~~~

### `Runtime.Version.parse` Accepts Valid Strings

~~~java
Runtime.Version good = Runtime.Version.parse(
        "21.0.2+13-LTS");
~~~

When input is invalid, `Runtime.Version.parse` throws `IllegalArgumentException` (and subclasses like `NumberFormatException` on numeric overflow). A null argument to `parse` throws `NullPointerException`.

~~~java
try {
    Runtime.Version parsed =
            Runtime.Version.parse(userInput);
    // Only compare after parsing succeeds.
} catch (IllegalArgumentException ex) {
    // Invalid version data: handle per business logic.
}
~~~

This is **an illustrative snippet inside a method**, where `userInput` is an application-supplied input string. If `userInput` can be null, check for or handle `NullPointerException` separately.

**Do not try to parse an entire line of `java --version` output** with `Runtime.Version.parse`: the message line may contain JVM name, vendor, build string, and other text outside the version-string grammar. When you need the version of the running runtime, use `Runtime.version()`.

### Do Not Confuse Current Names with Legacy Naming

From Java 10 onward, use `feature()`, `interim()`, `update()`, and `patch()` for numeric components. Avoid `major()`, `minor()`, and `security()`, which were marked deprecated in Java 10. Choosing `equalsIgnoreOptional` **does not** replace compatibility checks or security patch verification.

## 13. Equality Contracts and Tests Worth Writing

A good test suite should distinguish **the two equality definitions** and avoid treating hash codes as exact identifiers.

### Testing Full Value Equality

~~~java
var a = Runtime.Version.parse("21.0.2+13-LTS");
var same = Runtime.Version.parse("21.0.2+13-LTS");

assert a.equals(same);
assert a.hashCode() == same.hashCode();
assert a.compareTo(same) == 0;
~~~

The Java `assert` statement is only evaluated when assertions are enabled (`java -ea`); in real test suites, use JUnit or your testing framework's assertions so they always run.

### Testing Ignoring OPT

~~~java
var a = Runtime.Version.parse("21.0.2+13-LTS");
var b = Runtime.Version.parse("21.0.2+13-vendor");

assert !a.equals(b);
assert a.equalsIgnoreOptional(b);
assert a.compareToIgnoreOptional(b) == 0;
~~~

**Do not add** this to tests:

~~~java
// Invalid as an API invariant:
// assert a.hashCode() == b.hashCode();
~~~

Being equal under an **optional method** does not require hashing identically under the standard **`equals` contract**.

### Testing That BUILD, PRE, and VNUM Still Matter

~~~java
var a = Runtime.Version.parse("21.0.2+13-LTS");

assert !a.equalsIgnoreOptional(
        Runtime.Version.parse("21.0.2+14-vendor"));

assert !a.equalsIgnoreOptional(
        Runtime.Version.parse("21.0.2-ea+13-vendor"));

assert !a.equalsIgnoreOptional(
        Runtime.Version.parse("21.0.3+13-vendor"));
~~~

These tests ensure the code does not accidentally implement an "ignore-build" or "ignore-pre-release" broader than intended.

### Testing Collections According to Key Semantics

With `HashSet<Runtime.Version>`, expect two versions differing only in OPT **to be two distinct elements**. With `HashSet<CoreVersion>`, expect them to be merged via `CoreVersion.equals/hashCode`. Do not mix expectations across the two classes.

## 14. Real-World Design Scenarios

### Scenario A — Exact Runtime Inventory

Problem: you want to distinguish **two full version strings** for logging, detailed build statistics, and debugging differences across OPT labels.

**Solution:**

~~~java
Map<Runtime.Version, String> buildNotes = new HashMap<>();
buildNotes.put(Runtime.Version.parse("21.0.2+13-LTS"), "A");
buildNotes.put(Runtime.Version.parse("21.0.2+13-vendor"), "B");
~~~

The `Map` preserves two distinct keys. This is right when OPT must be distinguished.

### Scenario B — Grouping Versions by VNUM/PRE/BUILD

Problem: reporting dictates **no need to distinguish OPT**, yet builds 13 and 14 must remain separate.

**Solution:** use `CoreVersion.of(v)` as the HashMap/HashSet key, as in section 10. The record's `equals/hashCode` are self-consistent. When grouping, maintain a policy to retain **all original version strings** as values if traceability is needed, rather than discarding vendor label traces.

### Scenario C — Deciding Whether an API Feature Is Supported

Problem: the program needs an API introduced in Java 17 and only needs to check the **feature release**.

**Solution:**

~~~java
boolean supported = Runtime.version().feature() >= 17;
~~~

`equalsIgnoreOptional` is unsuitable here because it still requires all other components, such as BUILD and UPDATE, to match. Running on Java 17+ also does not by itself guarantee the environment has every required module, permission, or security update.

### Scenario D — Filtering Out Pre-Release Builds

Problem: policy only accepts runtimes whose version string **carries no PRE**.

~~~java
boolean noPreLabel = Runtime.version().pre().isEmpty();
~~~

This is a check defined on the version string, not an independent certificate of vendor quality or support status. `equalsIgnoreOptional` does not ignore PRE and cannot replace this release-policy logic.

### Scenario E — Sorting a List While Retaining All Exact Builds

Problem: you want to group builds sharing the same core while still keeping both OPT labels.

**Solution:** use a `List<Runtime.Version>` and sort with the appropriate comparator; equal comparator results do not drop elements when sorting a list.

~~~java
var versions = new java.util.ArrayList<Runtime.Version>(
        java.util.List.of(a, b));

versions.sort(Runtime.Version::compareToIgnoreOptional);
// The List still holds 2 elements even though the comparator returns 0.
~~~

If sorting inside a `TreeSet`, a comparator returning 0 prevents one element from being added. **Sorting** and **deduplication** are two separate goals; choose the data structure matching each goal.

## 15. Common Errors to Avoid

| Mistake | Why It Is Wrong | Fix |
| --- | --- | --- |
| "`equalsIgnoreOptional` also ignores BUILD." | Only OPT is ignored. | Check VNUM/PRE/BUILD. |
| "`equalsIgnoreOptional` is always the same as `equals`." | Differs when OPT differs/is absent. | Choose the equality definition matching the problem. |
| "`hashCode` also ignores OPT because an IgnoreOptional method exists." | `hashCode` follows standard `equals` contract. | Use a normalized key if hashing without OPT. |
| "Different hashes mean two Runtime.Versions differ in core." | Hash uses standard equals; core can match despite differing OPT. | Use `equalsIgnoreOptional`/`CoreVersion`. |
| "Equal hashes guarantee equals is true." | Hash collisions can occur. | Check `equals`. |
| "HashSet automatically picks equalsIgnoreOptional." | HashSet uses `equals`. | Change key type or pick an appropriate structure. |
| "Passing an IgnoreOptional comparator to TreeSet is equivalent to HashSet." | Comparator may be inconsistent with standard equals. | Understand SortedSet contract; use a core key if needed. |
| "`compareToIgnoreOptional` ignores all metadata." | Still compares PRE/BUILD. | Read the Javadoc carefully. |
| "`==` compares two Versions accurately." | `Runtime.Version` is value-based. | Use `equals`. |
| "Hash code is a build number or JDK package fingerprint." | Hash code has no security-identifying semantics. | Use exact version codes and metadata. |
| "Ignoring OPT is enough to conclude same vendor/security patch." | OPT is just extra string info; much other data exists. | Verify distributor and release notes. |
| "Two Versions only need the same feature to be equal." | UPDATE/PATCH/PRE/BUILD/OPT may differ. | Use `feature()` separately if that is the real criterion. |
| "String arguments are auto-parsed by equalsIgnoreOptional." | The method takes Object and only compares Versions. | Parse into `Runtime.Version` first. |
| "Using Version as a synchronized lock is safe." | Value-based classes are unsuitable for identity-sensitive locking. | Use a dedicated lock object. |

## 16. Self-Check Questions

### Question 1 — Differing Only in OPT

Given:

~~~text
a = 21.0.2+13-LTS
b = 21.0.2+13-vendor
~~~

**Question:** What are `a.equals(b)` and `a.equalsIgnoreOptional(b)`?

**Answer:** `false` and `true`. VNUM, PRE (both absent), and BUILD all match; OPT differs.

### Question 2 — Different BUILD

~~~text
a = 21.0.2+13-LTS
b = 21.0.2+14-LTS
~~~

**Question:** Does `equalsIgnoreOptional` return true?

**Answer:** **No**, because BUILD differs. It does not ignore BUILD.

### Question 3 — Different PRE

~~~text
a = 21.0.2+13-LTS
b = 21.0.2-ea+13-LTS
~~~

**Answer:** `equalsIgnoreOptional` returns `false` because one side has `PRE=ea`.

### Question 4 — Hash Contract

Two `Runtime.Version` objects are both parsed from `"21+13-LTS"` and `equals` returns true. Must they have the same `hashCode`?

**Answer:** **Yes**. The `Object.hashCode` contract requires objects equal under `equals` to have the same hash value.

### Question 5 — Ignoring OPT and Hashing

Two versions differing only in OPT have `equalsIgnoreOptional=true`. May we infer their `hashCode` values are equal?

**Answer:** **No**. There is no `hashCodeIgnoreOptional` contract, so hashing by version core requires a normalized key with consistent `equals/hashCode`.

### Question 6 — HashSet

Given `HashSet<Runtime.Version>`, add `a=21+13-LTS` and `b=21+13-vendor`. What is its size?

**Answer:** **2**, because standard `equals` distinguishes OPT.

### Question 7 — TreeSet

Create `new TreeSet<>(Runtime.Version::compareToIgnoreOptional)` and add two builds differing only in OPT. What size can it have under the comparator?

**Answer:** **1**, because the comparator returns 0; however, the comparator is inconsistent with `Runtime.Version`'s standard `equals`, so understand the `Set` contract limitations.

### Question 8 — Proper Hash Key

An application wants builds differing only in OPT to be the same HashMap key. Is it sufficient to just call `equalsIgnoreOptional` in processing code while still storing `Runtime.Version` keys?

**Answer:** **Not sufficient**. HashMap does not use that optional comparison method. Use a key type with VNUM, PRE, BUILD fields and matching `equals/hashCode`, or another data-grouping model.

### Question 9 — Without OPT vs. With OPT

~~~java
var a = Runtime.Version.parse("21+13");
var b = Runtime.Version.parse("21+13-LTS");
~~~

**Answer:** `a.equals(b) == false`, `a.equalsIgnoreOptional(b) == true`.

### Question 10 — Distinguishing Value from Identity

If `a` and `b` are parsed from the same string, should you check `a == b`?

**Answer:** No. `Runtime.Version` is a value-based class; use `equals` to evaluate value, rather than relying on identity.

## 17. Conclusion and Reference Sources

- `Runtime.Version.equals(Object)` compares the **full version string**, including OPT.
- `Runtime.Version.equalsIgnoreOptional(Object)` ignores **only OPT**; VNUM, PRE, and BUILD must still match.
- `Runtime.Version.hashCode()` serves the **`equals(Object)`** contract, not an OPT-ignoring hash variant. **Same equals ⇒ same hash**, whereas **same hash ⇏ same equals**.
- With `HashSet` and `HashMap`, using `Runtime.Version` as a key **keeps versions differing only in OPT distinct**.
- `compareTo` is consistent with `equals`; `compareToIgnoreOptional` is consistent with `equalsIgnoreOptional`. A `TreeSet` using the ignore-OPT comparator merges comparison keys, yet that comparator is inconsistent with `Runtime.Version.equals` under the Set contract.
- When you genuinely need to **hash by version core excluding OPT**, use a **normalized key type** with consistent `equals/hashCode` (such as a Java 17+ record with VNUM, PRE, BUILD).
- Avoid `==` identity comparisons or synchronization on `Runtime.Version` because it is a **value-based class**.
- Two versions comparing equal/ignore-OPT equal **does not** prove they share the same patches, binary, or support policy.

### Official Sources (Still Applicable)

1. [Java SE 26 — `Runtime.Version`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Runtime.Version.html): `equals`, `equalsIgnoreOptional`, `hashCode`, `compareTo`, `compareToIgnoreOptional`, and version component definitions.
2. [Java SE 26 — `Object.hashCode`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Object.html#hashCode()): equality/hashing contract and hash collisions.
3. [Java SE 26 — `HashSet` and `HashMap`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/HashSet.html): hash collections using standard `equals`/`hashCode`.
4. [Java SE 26 — `TreeSet`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/TreeSet.html): comparators, consistency with equals condition, and `SortedSet` contract.
5. [OpenJDK — JEP 322: Time-Based Release Versioning](https://openjdk.org/jeps/322): versioning model from Java 10 and BUILD/OPT components.