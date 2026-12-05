# Units, dimensions, and dimensional consistency checks

In the **Mathematical Language** chapter, this lesson presents how to describe a quantity by its value, unit, and dimension; how to convert units; and how to check whether a formula is dimensionally consistent. This is an important tool when modeling data, analyzing algorithms, and reading measured numbers in computer systems.

The lesson belongs to the `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS` module. The module builds the mathematical foundation for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics, while developing the ability to reason about correctness, analyze algorithm growth, and model problems with mathematical notation and structures. Stating units and dimensions explicitly makes quantitative models meaningful, avoiding calculations that are syntactically valid yet wrong in terms of quantities.

After this lesson, learners will be able to:

- Distinguish quantity, measured value, unit, and dimension.
- Identify base quantities and the dimensions of several derived quantities.
- Convert units using appropriate conversion factors, including decimal and binary prefixes commonly encountered in computing.
- Use dimensional rules to check addition, multiplication, division, and dimensional homogeneity of both sides of a formula.
- Detect unit errors in examples involving speed, runtime, storage capacity, and data throughput.
- Understand the limitation of dimensional checks: a dimensionally consistent formula is not necessarily mathematically correct or an accurate real-world model.

## 1. Quantity, measured value, unit, and dimension

A **quantity** is a property that can be measured or determined by a quantitative convention. Examples: execution time, length, mass, temperature, data capacity, and data transfer rate.

When expressing a measurement, four concepts should be distinguished:

| Concept | Meaning | Example |
|---|---|---|
| Quantity | The property under consideration | Runtime of a program |
| Measured value | The number representing the level of the quantity in a unit | `250` |
| Unit | The standard used to express and compare values | milliseconds (`ms`) |
| Dimension | The quantitative nature of the quantity, independent of the choice of unit | Time, denoted `T` |

Therefore, `250 ms` and `0.25 s` are two ways of expressing the same duration. The numerical values differ, while the quantity and dimension remain unchanged.

We can write a measurement in the form:

\[
Q = q\,u,
\]

where `Q` is the quantity, `q` is the numerical value, and `u` is the unit. For example, `t = 3 s` means the time quantity `t` has numerical value 3 when expressed in seconds.

**Units and dimensions are not the same.** Meters (`m`), kilometers (`km`), and miles (`mi`) are different units of length, yet all have the dimension of length, denoted `L`. Seconds (`s`), minutes (`min`), and hours (`h`) are different units of time, yet all have the dimension of time `T`.

Dimension answers the question “what kind of quantity is this?”, whereas unit answers the question “by which measurement standard is that quantity currently expressed?”. Two quantities with the same dimension can still carry different physical or semantic meanings; this will be clarified in the section on limitations of dimensional analysis.

## 2. The SI system of units and base dimensions

The International System of Units (SI) defines seven base units. Each base unit corresponds to a base dimension commonly used in dimensional analysis.

| Base quantity | Dimension symbol | SI unit | Unit symbol |
|---|---|---|---|
| Length | `L` | meter | `m` |
| Mass | `M` | kilogram | `kg` |
| Time | `T` | second | `s` |
| Electric current | `I` | ampere | `A` |
| Thermodynamic temperature | `Θ` | kelvin | `K` |
| Amount of substance | `N` | mole | `mol` |
| Luminous intensity | `J_v` | candela | `cd` |

In many problems in computer science and basic mechanics, the three dimensions `L`, `M`, `T` suffice to describe quantities such as velocity, acceleration, force, and energy. Other domains may also need the dimensions of electric current, temperature, amount of substance, or luminous intensity.

A derived dimension can be expressed as a product of powers of the base dimensions:

\[
[Q] = L^a M^b T^c I^d \Theta^e N^f J_v^g.
\]

The notation `[Q]` denotes the dimension of quantity `Q`; the exponents indicate how the quantity depends on each base dimension. Negative exponents represent dimensions appearing in the denominator of the product expression, such as `T⁻¹` for inverse time.

Dimension symbols are formal labels inside square brackets. Therefore, `N` in the dimension formula here denotes amount of substance, whereas `N` written after a force value is the unit symbol for newton; `J_v` denotes luminous intensity and is distinguished from the unit symbol for joule (`J`).

### 2.1. Some common derived quantities

| Quantity | Defining relation or formula | Dimension | SI unit |
|---|---|---|---|
| Area | length × length | `L²` | `m²` |
| Volume | length × length × length | `L³` | `m³` |
| Velocity | length / time | `LT⁻¹` | `m/s` |
| Acceleration | velocity / time | `LT⁻²` | `m/s²` |
| Density | mass / volume | `ML⁻³` | `kg/m³` |
| Force | mass × acceleration | `MLT⁻²` | newton (`N`) |
| Pressure | force / area | `ML⁻¹T⁻²` | pascal (`Pa`) |
| Work or energy | force × length | `ML²T⁻²` | joule (`J`) |
| Power | energy / time | `ML²T⁻³` | watt (`W`) |
| Frequency | cycles / time | `T⁻¹` | hertz (`Hz`) |

For example, from the average velocity formula `v = s/t`, where `s` is length and `t` is time, we have:

\[
[v] = \frac{L}{T} = LT^{-1}.
\]

Acceleration is the change in velocity per unit time, so:

\[
[a] = \frac{LT^{-1}}{T} = LT^{-2}.
\]

From the law `F = ma`, the dimension of force is:

\[
[F] = M \cdot LT^{-2} = MLT^{-2}.
\]

Derived SI units such as newton, joule, and watt have special names, yet can still be broken down into base units: `1 N = 1 kg·m/s²`, `1 J = 1 kg·m²/s²`, and `1 W = 1 kg·m²/s³`.

## 3. Derived units and unit conversion rules

### 3.1. Converting units using conversion factors

Two units measuring the same dimension can be converted back and forth using a conversion factor. That factor represents a ratio equal to 1, because the numerator and denominator are two ways of expressing the same amount.

Example:

\[
1\,\text{km} = 1000\,\text{m},
\qquad
1\,\text{h} = 3600\,\text{s}.
\]

Convert `72 km/h` to `m/s`:

\[
72\,\frac{\text{km}}{\text{h}}
\times \frac{1000\,\text{m}}{1\,\text{km}}
\times \frac{1\,\text{h}}{3600\,\text{s}}
= 20\,\frac{\text{m}}{\text{s}}.
\]

The units `km` and `h` cancel in the numerator and denominator, leaving `m/s`. This style of writing helps verify both the numerical arithmetic and the units.

A safe unit-conversion procedure:

1. Write down the initial value together with its unit.
2. Choose conversion factors so that the unit to be eliminated appears in the opposite position (numerator/denominator).
3. Multiply the factors and cancel the units.
4. Check that the final unit matches the requirement and that the numerical value is reasonable.

One should not merely replace the unit symbol while omitting the factor. For example, `1 km` does not equal `1 m`; when converting from kilometers to meters, the numerical value must be multiplied by 1000.

### 3.2. SI prefixes

SI prefixes express powers of 10. Some common prefixes:

| Prefix | Symbol | Factor |
|---|---|---:|
| kilo | `k` | `10³` |
| mega | `M` | `10⁶` |
| giga | `G` | `10⁹` |
| tera | `T` | `10¹²` |
| milli | `m` | `10⁻³` |
| micro | `µ` | `10⁻⁶` |
| nano | `n` | `10⁻⁹` |

Uppercase and lowercase letters have different meanings: `m` is milli, whereas `M` is mega. Thus `MB` and `mB` are not the same notation.

### 3.3. Bytes, bits, and binary prefixes

In computer systems, one must distinguish bits, bytes, and multiples of bytes:

- `1 byte (B) = 8 bit (b)`.
- Under decimal SI prefixes, `1 kB = 1000 B`, `1 MB = 1 000 000 B`, `1 GB = 10⁹ B`.
- Under binary prefixes, `1 KiB = 1024 B`, `1 MiB = 1 048 576 B`, `1 GiB = 2³⁰ B`.

Hence, `1 MB` and `1 MiB` differ. When reading specifications for disks, memory, file sizes, or bandwidth, check whether the vendor uses decimal or binary prefixes and whether it measures bits or bytes.

For example, a link with speed `100 Mbit/s` is equivalent to at most `12.5 MB/s` under ideal unit conversion:

\[
100\,\frac{\text{Mbit}}{\text{s}}
\times \frac{1\,\text{byte}}{8\,\text{bit}}
= 12.5\,\frac{\text{MB}}{\text{s}}.
\]

This is the unit-conversion limit. Actual file download speed can be lower due to protocol overhead, latency, congestion, encoding, and other transmission costs.

### 3.4. Temperature and offset conversions

Not every unit conversion is merely multiplying by a ratio. Celsius and kelvin temperatures share the same temperature dimension, yet have different zero points:

\[
T_{K} = t_{^\circ C} + 273.15.
\]

For **temperature differences**, an increase of `1 °C` equals an increase of `1 K`. However, when converting an absolute temperature value, one must add the offset `273.15`; one cannot merely multiply by a factor. This is why it is necessary to distinguish a point quantity (temperature at a state) from a temperature difference.

## 4. Dimensional rules for operations

The notation `[A]` denotes the dimension of quantity `A`. The rules below help determine which operations are dimensionally meaningful.

### 4.1. Addition and subtraction

Only quantities of the same dimension can be added or subtracted. Before adding, they must be converted to the same unit or a unified unit representation.

Valid example:

\[
2\,\text{m} + 30\,\text{cm}
= 2\,\text{m} + 0.3\,\text{m}
= 2.3\,\text{m}.
\]

Invalid example:

\[
3\,\text{m} + 4\,\text{s}.
\]

Length and time are two different kinds of quantities and therefore cannot be added directly. Similarly, one cannot take `5 MB + 2 s` to produce a meaningful quantity.

In terms of dimensions:

\[
[A+B] = [A] = [B]
\]

when addition is defined. The same rule applies to subtraction.

### 4.2. Multiplication and division

When multiplying two quantities, their dimensions are multiplied together; when dividing, the dimension in the denominator has its exponents subtracted:

\[
[AB] = [A][B],
\qquad
\left[\frac{A}{B}\right] = \frac{[A]}{[B]}.
\]

For example, length multiplied by length forms area with dimension `L²`. Data capacity divided by time forms data transfer rate, having the semantic dimension of information over time.

### 4.3. Powers and roots

For a dimensionless exponent `r`:

\[
[A^r] = [A]^r.
\]

For instance, squaring length gives dimension `L²`; the square root of area has dimension `L` when the quantity lies in the allowed domain.

### 4.4. Exponential, logarithmic, and trigonometric functions

In standard mathematical expressions such as `exp(x)`, `ln(x)`, `sin(x)`, and `cos(x)`, the argument must be a dimensionless number. Therefore, the expression `e^t` where `t` is time with dimension `T` is invalid unless normalized. A valid form is:

\[
e^{-t/\tau},
\]

where `t` and `τ` are both time, so the ratio `t/τ` is dimensionless.

Angles in the SI system are regarded as dimensionless quantities, and the radian unit (`rad`) has dimension 1. Nevertheless, when expressing an angle, one should still write `rad` or degrees (`°`) explicitly so the reader knows how to interpret it. Trigonometric functions in analytical formulas usually take angles in radians.

## 5. Dimensional homogeneity of an equation

A valid physical or quantitative equation must have the same dimension on both sides. This rule is called **dimensional homogeneity**.

If:

\[
A = B,
\]

then a necessary condition is:

\[
[A] = [B].
\]

For example, the uniform-motion distance formula:

\[
s = vt
\]

has right-hand side dimension:

\[
[vt] = (LT^{-1})T = L = [s].
\]

Both sides have the same dimension of length, so the formula is dimensionally consistent.

For the kinetic energy formula:

\[
E_k = \frac{1}{2}mv^2,
\]

the coefficient `1/2` is dimensionless and:

\[
[mv^2] = M(LT^{-1})^2 = ML^2T^{-2},
\]

which matches the dimension of energy.

Conversely, a hypothetical formula `s = v + t` is inconsistent because the left side has dimension `L`, whereas the right side adds a velocity `LT⁻¹` to a time `T`. Dimensional checking catches the error even when all symbols and the addition operator are syntactically valid in a programming language.

## 6. Procedure for checking consistency of a formula

When reading or constructing a quantitative formula, one can apply the following procedure:

1. **Identify quantities:** state the meaning of each variable, including input quantities, output quantities, and constants.
2. **Record units:** specify the unit used for each variable; do not guess from variable names.
3. **Convert to a consistent unit system:** especially when adding, subtracting, or comparing values.
4. **Write dimensions:** replace each variable with its corresponding dimensional expression.
5. **Check each operation:** addition/subtraction must share the same dimension; multiplication/division and exponentiation must follow dimensional rules.
6. **Compare both sides:** every term in a sum and both sides of an equality must be consistent.
7. **Check meaning and domain of applicability:** examine units, quantity type, sign, domain constraints, and reasonableness of the result.

A small checklist is often helpful:

| Question | Sign to check |
|---|---|
| Which quantity does each variable represent? | Clear variable names and descriptions |
| Do values share the same unit system when addition/subtraction is needed? | No mixing `ms` with `s` or `MB` with `MiB` without conversion |
| Do terms in a sum have the same dimension? | No adding time to length or data |
| Do both sides of an equation have the same dimension? | Simplified dimensions match |
| Are arguments of exponential/logarithmic/trigonometric functions dimensionless? | Appropriate normalization is present |
| Does the result make sense in the real-world domain? | Value, sign, and magnitude are reasonable |

## 7. Examples in computer science

### 7.1. Computing runtime from processing rate

Suppose a task must process `2 400 000` elements and the system processes `120 000` elements per second. The ideal time is:

\[
t = \frac{2\,400\,000\;\text{elements}}
         {120\,000\;\text{elements}/\text{s}}
  = 20\,\text{s}.
\]

The unit “elements” cancels out, leaving seconds. If the rate were stated as `120 000 elements/minute`, the result would differ; therefore one cannot ignore the unit in the denominator.

In practice, processing speed may vary with input size, cache, I/O, load level, and hardware configuration. The calculation above is only an estimate under the constant-rate assumption.

### 7.2. Computing data read throughput

A program reads `240 MB` of data in `6 s`. The average throughput is:

\[
R = \frac{240\,\text{MB}}{6\,\text{s}}
  = 40\,\text{MB/s}.
\]

If another program reports `40 Mbit/s`, that figure is not equivalent to `40 MB/s`: because `1 byte = 8 bit`, `40 Mbit/s` is equivalent to only `5 MB/s` under decimal unit conversion. Distinguishing lowercase `b` and uppercase `B` avoids an eightfold error.

### 7.3. Checking a storage capacity formula

An array has `n` elements, each element occupying `w` bytes. The raw data size is:

\[
S = n\,w.
\]

Here `n` is the number of elements (countable), and `w` has unit byte/element if described semantically, so `S` has unit byte. If `n = 1000` elements and `w = 4 byte/element`, the raw size is `4000 byte`.

In an actual program, total memory may also include object headers, memory alignment, references, spare capacity, and management structures. The formula describes only the assumed data portion, so the memory model being used must be stated clearly.

### 7.4. Algorithm growth analysis and units

When analyzing complexity, it is necessary to specify what quantity is being measured:

- **Operation count:** usually counted in steps or primitive operations. This is a count, not execution time in seconds.
- **Execution time:** measured in `s`, `ms`, or another time unit and depends on the runtime environment.
- **Memory:** measured in bytes, KiB, MiB, or another capacity unit.
- **Throughput:** measures the amount of work or data processed per unit time, e.g., `request/s` or `MB/s`.

The notation `O(n)` describes the growth rate with respect to input size in a chosen model; it does not automatically mean `n` seconds. If `n` is the number of elements and `T(n)` is time measured in seconds, the hidden constant in a linear bound must carry appropriate units so that the right side has the dimension of time. If `T(n)` is an operation count, the output quantity is again a count. Keep the measurement model clear when interpreting results.

## 8. Dimensionless quantities and cases requiring care

A dimensionless quantity has dimension equal to 1. Examples:

- The ratio of two lengths, such as `a/b`, when `a` and `b` share the same dimension.
- Percentages, probabilities, and pure amplification factors.
- Counts such as number of elements, number of iterations, or number of requests.
- Plane angles in the SI system, expressed in radians.

Being dimensionless does not mean lacking semantics or needing no representation label. A ratio of `0.5` could be a probability, a percentage, a compression ratio, or a conversion factor; one must rely on context to interpret it correctly.

In computer science, counts of items are often treated as dimensionless counts in dimensional analysis. However, “number of bytes”, “number of requests”, and “number of seconds” are still semantically different kinds of quantities. One cannot add a number of requests to a number of bytes merely because both are counts in ordinary phrasing.

Information (bit/byte) is not one of the seven base dimensions of SI. When modeling computer systems, one can treat information as a type of quantity with its own dimensional label, such as `[D]`, to check formulas like:

\[
[\text{data throughput}] = [D]T^{-1}.
\]

This convention is semantically useful, even though `[D]` is not an SI base dimension.

## 9. Limitations of dimensional checking

Dimensional checking is a necessary condition in many quantitative formulas, but not a sufficient condition to prove a formula correct.

**First, many incorrect formulas can still be dimensionally homogeneous.** For instance, both `s = vt` and `s = 2vt` have the dimension of length. Dimensional checking alone cannot determine whether the coefficient `2` is right or wrong; a motion model and physical hypotheses are needed.

**Second, quantities with the same dimension are not necessarily interchangeable in meaning.** Work and torque share the same dimension `ML²T⁻²`, yet describe two different concepts. Likewise, two values that are both dimensionless numbers can still belong to two different semantic domains.

**Third, dimensions cannot check every mathematical property.** A formula can be dimensionally right yet have the wrong sign, wrong boundary conditions, wrong domain, or wrong hypotheses. Nor does it automatically check algorithm correctness or measurement quality.

Therefore, dimensional checking should be combined with mathematical proof, semantic specification, domain checking, boundary-case analysis, and comparison with empirical data when appropriate.

## 10. Writing units clearly in documentation and software

To reduce errors when exchanging data and implementing programs:

- Write the unit right next to the value or in field names with clear conventions, such as `timeoutMs`, `durationSeconds`, `payloadBytes`.
- Do not use a generic name like `time`, `size`, or `rate` if the unit and meaning are undocumented.
- Standardize units at system boundaries; convert where data enters and avoid converting back and forth repeatedly.
- Distinguish bit from byte, MB from MiB, milliseconds from seconds, and absolute values from differences.
- When designing APIs, state units clearly in field descriptions, e.g., `timeout_ms` is time measured in milliseconds.
- When testing, add unit-conversion cases and boundary values to detect wrong multiplication/division factors.

For example, two APIs that both accept a `timeout` field where one API interprets it as milliseconds and the other interprets it as seconds can cause a 1000-fold discrepancy even though both have integer data types. Standardizing units in the API contract ensures data can be interpreted consistently.

## 11. Takeaways

- A measurement must be understood through quantity, numerical value, unit, and dimension.
- Units can change when changing representation; dimension describes the quantitative nature of the quantity.
- Dimensions of derived quantities are deduced from base dimensions via multiplication, division, and powers.
- Addition/subtraction requires quantities of the same dimension and unified units; multiplication/division combines dimensions by algebraic rules.
- Both sides of a quantitative equation must be dimensionally homogeneous; arguments of standard exponential, logarithmic, and trigonometric functions must be dimensionless.
- Distinguishing `bit` from `byte`, decimal SI prefixes from binary prefixes, and time units is essential when measuring computer systems.
- A dimensionally homogeneous formula is not necessarily correct; it must be combined with semantic checks, hypotheses, domain of applicability, and appropriate proofs.
