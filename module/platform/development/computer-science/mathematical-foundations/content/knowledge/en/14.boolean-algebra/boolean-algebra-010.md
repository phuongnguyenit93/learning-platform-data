# Applications to conditionals, bitmasks, and digital circuits

Boolean algebra is not merely a way of writing true and false propositions. In programs, it helps combine conditions to decide whether a branch is executed. At the data representation level, Boolean operations on individual bits allow storing multiple flags in a single integer and updating them using bitmasks. In hardware, those same operations are implemented by logic gates to form digital circuits.

These three applications share the same \(0/1\) foundation, yet operate at different levels: program conditionals operate on logical values; bitmasks operate on individual binary positions of a machine word; digital circuits transform binary signals into outputs or next states. Distinguishing these levels properly helps avoid conditional bugs, bit-manipulation bugs, and circuit design errors.

## 1. Review of Boolean operations

A Boolean variable takes only one of two values:

\[
\mathbb B=\{0,1\},
\]

where 0 denotes false and 1 denotes true.

The three basic operations are:

- **NOT**: inverts the value, denoted \(\neg A\).
- **AND**: true when both inputs are true, denoted \(A\land B\).
- **OR**: true when at least one input is true, denoted \(A\lor B\).

| \(A\) | \(B\) | \(\neg A\) | \(A\land B\) | \(A\lor B\) | \(A\oplus B\) |
|---:|---:|---:|---:|---:|---:|
| 0 | 0 | 1 | 0 | 0 | 0 |
| 0 | 1 | 1 | 0 | 1 | 1 |
| 1 | 0 | 0 | 0 | 1 | 1 |
| 1 | 1 | 0 | 1 | 1 | 0 |

XOR equals 1 when the two inputs differ. This is an important operation in bitmasks and adder circuits.

Some useful algebraic laws:

\[
\neg(\neg A)=A
\]

\[
A\land1=A,\qquad A\lor0=A
\]

\[
A\land0=0,\qquad A\lor1=1
\]

\[
\neg(A\land B)=\neg A\lor\neg B
\]

\[
\neg(A\lor B)=\neg A\land\neg B.
\]

The last two identities are De Morgan's laws, commonly used to transform and simplify conditions.

## 2. Combining conditions in programs

A program condition can be viewed as a Boolean function: taking state or input data and returning true/false. The AND, OR, and NOT operations help combine smaller conditions into a larger decision rule.

For example, an action is allowed only if the user is logged in and has permission:

\[
Allowed=Authenticated\land HasPermission.
\]

| Logged in | Has permission | Allowed |
|---:|---:|---:|
| 0 | 0 | 0 |
| 0 | 1 | 0 |
| 1 | 0 | 0 |
| 1 | 1 | 1 |

In pseudocode:

~~~text
if authenticated AND hasPermission:
    performAction()
~~~

A compound condition must accurately reflect the business rule. If only one of the two conditions is checked using OR, the program will allow either someone not logged in who has the permission flag, or someone logged in without permission.

### 2.1. AND: all conditions must be true

AND is appropriate when all requirements are mandatory:

\[
CanSubmit=HasForm\land IsValid\land IsBeforeDeadline.
\]

Only when the form exists, the data is valid, and it is before the deadline is the submit action allowed.

### 2.2. OR: only one condition needs to be true

OR is appropriate when there are multiple independent ways to satisfy a requirement:

\[
CanRecover=HasEmail\lor HasRecoveryPhone.
\]

A user can recover their account if they have an email or a recovery phone number.

### 2.3. NOT: negating a condition

NOT inverts the state of a condition:

\[
IsUnavailable=\neg IsAvailable.
\]

In programs, negating a compound expression requires attention to De Morgan's laws. Example:

\[
\neg(A\land B)\equiv(\neg A)\lor(\neg B).
\]

"Not both A and B are true" means at least one of the two conditions is false; it does not mean both are false.

### 2.4. XOR: exactly one of the two is true

XOR is appropriate when two choices must differ:

\[
ExactlyOne=A\oplus B.
\]

For example, a form requires choosing exactly one of two notification methods. If both are selected or neither is selected, the XOR condition returns false.

## 3. Short-circuit conditions and evaluation order

In many programming languages, logical AND and OR operators can use **short-circuit evaluation**:

- For AND, if the left side is false, the entire expression is guaranteed false; the right side does not need to be evaluated.
- For OR, if the left side is true, the entire expression is guaranteed true; the right side does not need to be evaluated.

Example in Java:

~~~java
if (user != null && user.isActive()) {
    process(user);
}
~~~

If user equals null, the left side is false so user.isActive() is not called. This avoids accessing a method on a null reference.

In contrast, bitwise AND and bitwise OR on integer values operate on individual bits. In Java, the & and | operators can also be applied to Booleans, but they always evaluate both sides without short-circuiting. Therefore, choose the operator according to the exact intended meaning:

| Purpose | AND | OR | NOT |
|---|---|---|---|
| Short-circuit Boolean conditions in Java | && | \|\| | ! |
| Bit-level operations on integers | & | \| | ~ |

Do not replace && with & in conditions where the right side depends on whether the left side has already performed a safety check.

## 4. What is a bitmask?

An integer can be viewed as a sequence of bits. A **bitmask** is a bit pattern used to select, test, or modify specific positions in that sequence.

For example, consider an 8-bit word:

\[
x=00101101_2.
\]

Bit positions are numbered from right to left, starting at 0:

| Position | 7 | 6 | 5 | 4 | 3 | 2 | 1 | 0 |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Bit value | 0 | 0 | 1 | 0 | 1 | 1 | 0 | 1 |

The bit at position \(i\) has weight \(2^i\). Therefore:

\[
00101101_2=2^5+2^3+2^2+2^0=45.
\]

A mask selecting only bit 2 has the form:

\[
00000100_2.
\]

A mask can be created by shifting bit 1 left by \(i\) positions:

\[
mask=1\ll i=2^i.
\]

## 5. Basic bitwise operations

Bitwise operations operate independently on each pair of bits at the same position.

### 5.1. Bitwise AND

| Bit A | Bit B | A AND B |
|---:|---:|---:|
| 0 | 0 | 0 |
| 0 | 1 | 0 |
| 1 | 0 | 0 |
| 1 | 1 | 1 |

AND with a mask keeps the selected bits and clears the remaining bits:

\[
x\ \&\ mask.
\]

Example:

~~~text
    00101101
AND 00001100
  = 00001100
~~~

The result keeps only bits 2 and 3 of the original value.

### 5.2. Bitwise OR

OR returns 1 at a position if at least one of the two bits equals 1. OR with a mask is used to set the selected bits:

\[
x\ |\ mask.
\]

Example:

~~~text
    00100001
 OR 00001100
  = 00101101
~~~

### 5.3. Bitwise XOR

XOR returns 1 when the two bits differ. XOR with a mask toggles the bits where the mask is 1:

\[
x\oplus mask.
\]

Example:

~~~text
    00101101
XOR 00001100
  = 00100001
~~~

Applying XOR with the same mask twice restores the original value:

\[
(x\oplus mask)\oplus mask=x.
\]

### 5.4. Bitwise NOT

Bitwise NOT inverts all bits in the data type:

\[
\sim x.
\]

Unlike Boolean NOT which inverts a single logical value, bitwise NOT inverts all bits of an integer. For signed types in two's complement representation, the result also depends on the type width and signed-number interpretation.

## 6. Setting, clearing, toggling, and testing a bit

Suppose \(x\) is a bit value and \(i\) is the position to manipulate. Create the mask:

\[
mask=1\ll i.
\]

Then use the following four patterns:

| Operation | Expression | Meaning |
|---|---|---|
| Set bit \(i\) | \(x\ |\ mask\) | Set bit \(i\) to 1 |
| Clear bit \(i\) | \(x\ \&\ \sim mask\) | Set bit \(i\) to 0 |
| Toggle bit \(i\) | \(x\oplus mask\) | Flip 0 to 1 or 1 to 0 |
| Test bit \(i\) | \((x\ \&\ mask)\ne0\) | Determine whether bit \(i\) is currently 1 |

Example with \(x=00101101_2\), operating on bit 2:

- Set bit 2: \(00101101\ |\ 00000100=00101101\), since that bit is already 1.
- Clear bit 2: \(00101101\ \&\ 11111011=00101001\).
- Toggle bit 2: \(00101101\oplus00000100=00101001\).
- Test bit 2: \(x\ \&\ 00000100=00000100\ne0\), so the bit is set.

## 7. Bitmask implementation example

The Java example below stores read, write, and execute permissions in the lowest three bits:

~~~java
final int READ    = 1 << 0; // 0001
final int WRITE   = 1 << 1; // 0010
final int EXECUTE = 1 << 2; // 0100

int permissions = 0;

// Bật quyền đọc và ghi
permissions |= READ | WRITE;

// Kiểm tra có quyền đọc hay không
boolean canRead = (permissions & READ) != 0;

// Tắt quyền ghi
permissions &= ~WRITE;

// Đảo trạng thái quyền thực thi
permissions ^= EXECUTE;
~~~

The permissions are stored in a single integer. If READ and WRITE are both set, the binary value is 0011.

### 7.1. Testing a group of bits

To test whether all bits in a mask are set, compare the AND result with the mask itself:

\[
(permissions\ \&\ required)=required.
\]

Example:

~~~java
int required = READ | WRITE;
boolean hasAll = (permissions & required) == required;
~~~

To test whether at least one bit in a group is set:

\[
(permissions\ \&\ options)\ne0.
\]

The two checks have different meanings. Comparing nonzero only requires one common bit; comparing equal to the mask requires every selected bit to be present.

### 7.2. Multi-bit masks

A mask does not have to contain only a single 1 bit. Example:

\[
mask=00001111_2
\]

selects the lower four bits. AND with this mask extracts the values of the lower four bits; OR with this mask sets all lower four bits; AND with the complement of the mask clears all four of those bits.

## 8. Bit shifts and manipulating bit groups

Left shift \(x\ll k\) moves bits left by \(k\) positions, corresponding to multiplying by \(2^k\) under conditions of no bit loss and ignoring data-type overflow:

\[
x\ll k\approx x\cdot2^k.
\]

Arithmetic right shift typically preserves the sign bit; logical right shift fills 0s on the left. Exact syntax depends on the language. In Java:

- x << k: left shift.
- x >> k: signed right shift.
- x >>> k: zero-fill right shift.

Example:

~~~text
00101100 << 2 = 10110000
00101100 >> 2 = 00001011
~~~

Shift operations are useful when extracting bit fields, packing multiple small values into a word, and decoding binary formats.

When using fixed-width integer types, check:

- Whether the bit index is within a valid range.
- Whether shifted-out bits are lost.
- Whether the integer type is signed or unsigned.
- How the language handles negative numbers and shifts.

## 9. Representing sets using bitmasks

Suppose a universe has \(m\) elements:

\[
U=\{u_0,u_1,\ldots,u_{m-1}\}.
\]

We can represent a subset \(S\subseteq U\) by an \(m\)-bit integer. Bit \(i\) equals 1 if \(u_i\in S\), and 0 otherwise.

For example, with:

\[
U=\{A,B,C,D\},
\]

the bitmask \(1010_2\) represents the set \(\{B,D\}\) if the least significant bit corresponds to \(A\).

Set operations become bit operations:

| Set operation | Bit operation |
|---|---|
| Union \(S\cup T\) | OR |
| Intersection \(S\cap T\) | AND |
| Difference \(S\setminus T\) | AND with NOT of mask \(T\) |
| Symmetric difference \(S\triangle T\) | XOR |
| Complement \(U\setminus S\) | NOT within exactly \(m\) bits |

Example:

~~~text
S = 1010
T = 1100

S OR T  = 1110   // hợp
S AND T = 1000   // giao
S XOR T = 0110   // hiệu đối xứng
~~~

When taking the complement in an \(m\)-element universe, the result must be masked to exactly \(m\) bits. NOT on an integer type normally inverts the entire type width, not just the \(m\) bits in use.

Bitmasks are particularly useful when the universe is small, such as permission sets, attribute sets, visited states, or subsets in dynamic programming.

## 10. Boolean algebra in digital circuits

In digital circuits, each logic signal is modeled by 0 or 1. A logic gate implements a Boolean operation; connecting gates forms a circuit.

### 10.1. Basic gates

- **NOT gate:** has one input, inverts the signal.
- **AND gate:** output 1 when all inputs equal 1.
- **OR gate:** output 1 when at least one input equals 1.
- **XOR gate:** output 1 when the two inputs differ.
- **NAND/NOR:** the negations of AND/OR respectively.

| Gate | Output expression |
|---|---|
| NOT | \(Y=\neg A\) |
| AND | \(Y=A\land B\) |
| OR | \(Y=A\lor B\) |
| XOR | \(Y=A\oplus B\) |
| NAND | \(Y=\neg(A\land B)\) |
| NOR | \(Y=\neg(A\lor B)\) |

NAND and NOR are universal gates: using only a single gate type in each design can still build any finite Boolean function.

### 10.2. Combinational circuits

A **combinational circuit** is a circuit whose output depends only on the current inputs, not on the history of previous inputs.

For example, a 2-to-1 multiplexer has two data inputs \(D_0,D_1\), one select signal \(S\), and output:

\[
Y=(\neg S\land D_0)\lor(S\land D_1).
\]

| \(S\) | \(D_0\) | \(D_1\) | \(Y\) |
|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 |
| 0 | 0 | 1 | 0 |
| 0 | 1 | 0 | 1 |
| 0 | 1 | 1 | 1 |
| 1 | 0 | 0 | 0 |
| 1 | 0 | 1 | 1 |
| 1 | 1 | 0 | 0 |
| 1 | 1 | 1 | 1 |

When \(S=0\), \(Y=D_0\); when \(S=1\), \(Y=D_1\). The Boolean expression and the truth table describe the exact same behavior.

### 10.3. Half adder

A half adder adds two bits \(A,B\), producing a sum bit \(S\) and a carry bit \(C\):

\[
S=A\oplus B,\qquad C=A\land B.
\]

| \(A\) | \(B\) | Sum \(S\) | Carry \(C\) |
|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 |
| 0 | 1 | 1 | 0 |
| 1 | 0 | 1 | 0 |
| 1 | 1 | 0 | 1 |

XOR produces the sum bit because the sum of two bits equals 1 when they differ. AND produces the carry bit because only the case \(1+1\) generates a carry of 1.

### 10.4. Sequential circuits

Unlike combinational circuits, a **sequential circuit** has stored state. The output or next state depends on the current state and inputs:

\[
State_{next}=F(State_{current},Input).
\]

Memory elements such as latches and flip-flops store bits across clock cycles. Boolean algebra describes the output function and state-transition function, while timing models determine when the state is updated.

## 11. From conditions to circuits and back

A logical requirement can be turned into a Boolean expression, a truth table, and then a gate circuit. Typical procedure:

1. Identify the input signals and the 0/1 meaning of each signal.
2. Write the output rule in natural language.
3. Convert the rule into a Boolean expression.
4. Build a truth table to verify all input combinations.
5. Simplify the expression using Boolean laws if fewer gates are needed.
6. Convert the expression into a logic gate diagram.
7. Verify the circuit again using a truth table or simulation.

For example, an alarm activates when the door is open \(D=1\) and the system is armed \(A=1\), unless maintenance mode is active \(M=1\):

\[
Alarm=D\land A\land\neg M.
\]

The truth table has 8 rows because there are three variables. The alarm turns on only at row \(D=1,A=1,M=0\). The corresponding circuit consists of a NOT gate for \(M\), then ANDing the three signals \(D,A,\neg M\) (or chaining two-input AND gates).

## 12. Boolean laws for simplifying conditions and circuits

A Boolean expression can take many forms while having the same truth table. The following laws are commonly used for simplification:

**Idempotence**

\[
A\land A=A,\qquad A\lor A=A.
\]

**Complement**

\[
A\land\neg A=0,\qquad A\lor\neg A=1.
\]

**Distributivity**

\[
A\land(B\lor C)=(A\land B)\lor(A\land C),
\]

\[
A\lor(B\land C)=(A\lor B)\land(A\lor C).
\]

**Absorption**

\[
A\lor(A\land B)=A,
\]

\[
A\land(A\lor B)=A.
\]

**De Morgan**

\[
\neg(A\land B)=\neg A\lor\neg B,
\]

\[
\neg(A\lor B)=\neg A\land\neg B.
\]

Example:

\[
(A\land B)\lor(A\land\neg B)
=A\land(B\lor\neg B)
=A.
\]

The original expression needs two AND gates and one OR gate, whereas the simplified expression only requires connecting signal \(A\) directly. In software, a shorter expression can also be more readable, though it should not be simplified to the point of obscuring business meaning.

## 13. Notes on implementing bitmasks

Bitmasks are compact and fast, but several conventions must be followed:

1. **Consistent bit numbering:** state clearly whether bit 0 is the least significant bit or another convention is used.
2. **Width masking:** if only \(m\) bits are used, mask out-of-range bits when taking a complement.
3. **Index checking:** do not shift by a position outside the type width or outside the defined bit set.
4. **Watch signed numbers:** arithmetic and logical right shifts behave differently.
5. **Use parentheses:** expressions like \((flags\ \&\ mask)\ne0\) avoid operator-precedence mistakes.
6. **Do not arbitrarily mix Booleans with integers:** Boolean types and bit types follow different rules.
7. **Define permissions clearly:** constant names for each bit help avoid hard-to-read magic numbers.

Specifically in Java, the shift distance is taken from the low 5 bits of the shift operand for `int` and the low 6 bits for `long`. Therefore, shifting an `int` by 32 positions actually behaves like shifting by 0 positions; the program must check the index itself if positions are required to lie between 0 and 31. The highest bit of `int` is the sign bit, so a mask at position 31 has a negative value when interpreted as a signed integer, even though bit-level AND/OR/XOR still work. For 64-bit masks, create them by left-shifting `1L` and check positions between 0 and 63.

For example, bit testing in Java should be written as:

~~~java
boolean enabled = (flags & ENABLED_MASK) != 0;
~~~

Do not omit parentheses and rely on operator precedence if the expression combines comparison operators and bitwise operators.

## 14. Common mistakes

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| Using OR when all conditions are mandatory | Just one true condition makes the whole expression true | Use AND |
| Confusing XOR with OR | XOR returns 0 when both inputs equal 1 | Check the case where both are true |
| Confusing bitwise AND with logical AND | One operates on bits, the other is logical and can short-circuit | Choose the operator based on data type and semantics |
| Setting a bit with XOR | If the bit is already 1, XOR clears it | Use OR to ensure the bit is set |
| Clearing a bit with OR and NOT mask | This can turn on many unintended bits | Use AND with the complement of the mask |
| Checking a bit group only by nonzero result | Only ensures at least one bit is set | Compare against the full mask if all bits are required |
| Using integer NOT like Boolean NOT | Bitwise NOT inverts all bits of the integer type | Use logical negation for Booleans, bitwise NOT for integers |
| Forgetting to mask bits when complementing a set | NOT inverts the full machine word width | AND with a mask of exactly \(m\) bits |
| Ignoring sign when shifting bits | Arithmetic right shift may fill with sign bits | Choose logical shift or an appropriate unsigned type |
| Treating sequential circuits like combinational circuits | Outputs may depend on stored state | Model current state and next state |

## 15. Self-check exercises

**Question 1.** Write a Boolean condition so an action is performed only when the user is logged in, has permission, and the account is not locked.

**Question 2.** Distinguish OR and XOR using the case where both inputs equal 1.

**Question 3.** With \(x=00101101_2\), set bit 1, clear bit 3, and toggle bit 5. Write the result after each operation, performed independently on the initial value.

**Question 4.** Write an expression to check that all bits in mask REQUIRED are set in FLAGS.

**Question 5.** A universe has four elements \(U=\{A,B,C,D\}\). If bit 0 corresponds to A, bit 1 to B, bit 2 to C, bit 3 to D, which subset does the bitmask \(1010_2\) represent?

**Question 6.** Write the Boolean expression of a 2-to-1 selector with inputs \(D_0,D_1\) and select signal \(S\).

**Question 7.** Write the sum and carry outputs of a half adder.

**Question 8.** Why is the condition user not null and user.isActive() with short-circuit AND safer than using non-short-circuit AND in Java?

### Suggested answers

1. \(Allowed=Authenticated\land HasPermission\land\neg IsLocked\).
2. OR yields 1 when \(A=B=1\); XOR yields 0 because the two inputs are equal.
3. Set bit 1: \(00101111_2\). Clear bit 3: \(00100101_2\). Toggle bit 5: \(00001101_2\).
4. \((FLAGS\ \&\ REQUIRED)=REQUIRED\).
5. \(\{B,D\}\).
6. \(Y=(\neg S\land D_0)\lor(S\land D_1)\).
7. \(Sum=A\oplus B\), \(Carry=A\land B\).
8. If user is null, the left side is false so short-circuit AND does not evaluate user.isActive(); thereby avoiding accessing a null reference.

## Conclusion

Boolean algebra is used across three interconnected levels: combining conditions to control program flow, manipulating bits with masks, and building digital circuits from logic gates. AND, OR, NOT, and XOR have a unified meaning in the \(0/1\) model, but their usage in conditionals, integers, and hardware must be distinguished. When designing, write expressions and truth tables to confirm rules; when using bitmasks, clearly specify bit positions and bit widths; when designing circuits, distinguish combinational circuits from sequential circuits. These steps help model and verify logical behavior systematically.
