# Pre-Execution Code Verification or Checking When Supported by the Environment

An execution environment may inspect a program artifact **before transferring control to that code**. Inspection can confirm the file has a valid format, valid instruction structure, in-bounds references, matching data types, linkable required libraries, or compliance with platform security policies.

However, not every system has the same verifier suite. Some virtual machines can verify bytecode and control flow before running; OS loaders commonly check format, architecture, and loading conditions; static analysis tools can inspect code during development. An ordinary native machine-code file is not necessarily proven safe across all execution paths upfront by the CPU or operating system.

Within **RUNTIME_FUNDAMENTALS**, this topic covers the runtime of programs and software in general, **independent of any specific programming language**. The goal is to understand the layers of checking that can occur before execution, what they confirm, and which risks still require runtime handling.

## 1. What Does "Pre-Execution Checking" Mean?

Before a program begins executing its main logic, the system may perform one or more verification steps. Those steps do not necessarily occur at the same time or inside the same component.

~~~text
Receive program artifact
          │
          ▼
Verify file and integrity
          │
          ▼
Read / parse structure and instructions
          │
          ▼
Check rules, types, and control flow
          │
          ▼
Load code, link libraries, check permissions
          │
          ▼
Apply execution / sandbox policies
          │
          ▼
Transfer control to program code
          │
          ▼
Dynamic checks continue while the program runs
~~~

This is a **conceptual chain**, not a mandatory sequence for every platform. For instance, some format checks happen inside the loader; bytecode verification may happen before generating runnable representations; static analysis may have occurred during product build; signature verification may happen at installation or launch.

### 1.1. Distinguishing Timings

| Timing | Possible Activities | Purpose |
|---|---|---|
| **During development / build** | Parsing, compilation, type checking, static analysis, rule checking | Catch bugs before distributing the product. |
| **When receiving or installing artifact** | Hash checking, signatures, release origin, package policy | Determine whether the artifact is intact and permitted to be accepted. |
| **At load / launch** | Format, architecture, metadata, bytecode, libraries, relocations, permissions | Determine whether the artifact can be loaded and started in the current environment. |
| **At run time** | Bounds checking, permissions, state, dynamic types, resource limits | Detect conditions that emerge only when performing concrete operations. |

Thus, **"pre-execution verification"** may refer to checking before a program's first run or before a late-loaded module/instruction runs. Consult the environment's documentation to know exactly when it checks.

### 1.2. Checking Does Not Equal Proving Total Program Correctness

A verification step reaches conclusions only within **the scope of properties it was designed to check**. For example:

- A valid signature shows the artifact matches content signed by a trusted key, yet does not prove its algorithm is correct.
- A well-formed file can be read by the loader, yet the program may still contain logic bugs.
- Bytecode passing a verifier satisfies the VM's structural and type rules, yet can still compute wrong results.
- Static analysis may flag suspicious data flows, yet cannot predict every external input or state.

**Passing checks** means no violations were detected within that check's scope, under the tool's assumptions and rules. It is not a guarantee that the program has no bugs or cannot cause harm.

## 2. Checking Format, Structure, and Artifact Integrity

### 2.1. Format and Architecture Checks

The loader or ingestion tool can inspect file headers and metadata to verify:

- Whether the file matches a supported format.
- Whether target architecture and artifact kind match.
- Whether described regions or segments stay within file bounds.
- Whether offsets, sizes, alignment, and entry point are valid per format.
- Whether permission flags and load attributes fall within accepted sets.

For example, if metadata declares a segment longer than remaining bytes in the file, the loader can reject the artifact instead of reading out of bounds. If an artifact targets an ISA unsupported by the platform, it can be rejected before application code runs.

Structural checking is especially crucial for untrusted inputs. Parsers and loaders must validate sizes, offsets, and reference tables carefully; a malformed file should never be trusted merely because its extension or name looks valid.

### 2.2. Integrity Checking with Hashes

A **cryptographic hash** computes a checksum from data contents. Given a trusted reference hash, the system can recompute the artifact's hash and compare to detect modified content.

~~~text
Received artifact
       │
       ▼
Compute content hash ──── compare ──── Trusted reference hash
       │                                    │
       └───────────────┬────────────────────┘
                       ▼
                  Does it match?
~~~

Hashes detect unexpected changes when the reference hash is protected. However, if an attacker can replace both the file and reference hash, comparison cannot authenticate provenance. **A hash alone does not prove who released the artifact.**

### 2.3. Digital Signatures and Provenance

Digital signatures help verify that content was signed by the holder of the corresponding private key and remained unmodified after signing, per the algorithm and verification workflow used. To decide whether to trust the signer, the system also needs a **trust chain**, key policies, certificate status, and proper release rules.

A valid signature does not mean a program contains no vulnerabilities or unwanted behavior. It only supports verifying **origin and integrity relative to a trusted identity/key**. Malware can still be signed by a compromised key or an untrusted publisher.

## 3. Parsing and Checking Instruction Structure

### 3.1. What Does a Parser Check?

For text-based code, bytecode, or structured instruction formats, a parser can check:

- Whether syntax elements follow grammar rules.
- Whether instructions have sufficient operands and arguments.
- Whether instruction encodings are valid.
- Whether indices, labels, tables, or references stay within bounds.
- Whether nesting structures and block boundaries are valid.

For example, an instruction expecting three fields when the file provides only two can be rejected during parsing. A jump instruction targeting an offset outside the code region can also be caught before execution.

Parsers usually confirm only **representational structure**. Valid syntax does not prove program semantics are correct; a syntactically valid expression can still divide by zero, access nonexistent data, or produce wrong business output.

### 3.2. Checking Boundaries and Control-Flow Targets

For a virtual machine or bytecode format, a verifier can confirm jump targets point to valid instruction boundaries rather than jumping into the middle of operand encodings or data. It can also verify call instructions reference valid functions or indices per format.

~~~text
Bytecode region (illustrative)

Offset 0:  LOAD_CONST 0
Offset 2:  JUMP_IF_FALSE 8
Offset 4:  CALL 1
Offset 6:  RETURN
Offset 8:  LOAD_CONST 2
Offset 10: RETURN

Verifier can check:
- offset 8 is the start of an instruction;
- jump offset stays inside the code region;
- referenced operands/indices exist.
~~~

Offsets and instructions here are illustrative. Real formats may use instruction indices, labels, jump tables, or other encodings.

## 4. Type Checking and Execution State Consistency

### 4.1. Type Checking and Bytecode Verification

A verifier can track the types or value kinds each instruction consumes and produces. The goal is ensuring instructions are used only in contexts supported by the execution engine.

Conceptual examples:

| Instruction | Illustrative Type Condition |
|---|---|
| Add numbers | Both operands must be numeric values compatible with that addition. |
| Read object field | Operand must be a compatible object reference. |
| Call function | Arguments and return type must match the function signature. |
| Access element | Base value must be an element-accessible region/object. |

Statically typed systems or verified-bytecode engines can enforce many rules before running. Other systems may check partially or rely on dynamic checks when instructions execute.

**Type checking does not necessarily prove all data values are valid.** A numeric variable can still carry a value outside the intended business domain; a string can have the right type yet wrong format; a type-valid object can still be in an unsuitable state for a call.

### 4.2. Stack Tracking in a Stack Machine

For a stack machine, the verifier can simulate the **abstract state** of the operand stack at every instruction: depth and types or value kinds at each slot. It verifies instructions have enough operands, operations receive matching types, and converging branches have compatible states.

Example:

~~~text
PUSH_NUMBER 8
PUSH_NUMBER 2
DIVIDE
RETURN
~~~

The verifier can deduce:

~~~text
After PUSH_NUMBER 8 : [Number]
After PUSH_NUMBER 2 : [Number, Number]
After DIVIDE        : [Number]
After RETURN        : [] or terminal state per machine rules
~~~

Conversely:

~~~text
PUSH_NUMBER 8
ADD
RETURN
~~~

If ADD requires two operands, the program can be rejected due to **stack underflow**. A type-checking verifier can also reject addition if the stack holds two incompatible values.

This is an example of **abstract state checking**, not executing the program with actual input values.

### 4.3. Register Tracking in a Register Machine

For a register machine, the verifier can track which registers have been assigned, what value kinds they hold, and where they can be used. It can detect:

- Reading a register before definition.
- Using a register of the wrong kind for an instruction.
- Referencing out-of-bounds register indices.
- Calling a function with wrong argument count or types relative to its descriptor.
- Control-flow branches targeting invalid locations.

~~~text
LOAD_CONST R1, 10
ADD R2, R1, R3
RETURN R2
~~~

If R3 has not been initialized on any valid path, a verifier enforcing definite-assignment rules can reject the code. If R3 is initialized on one branch but not another, the verifier must analyze state at the merge point.

Exact rules vary by virtual machine. A register machine may permit certain undefined values or provide default initialization; do not project rules of one VM onto every register machine.

### 4.4. Control-Flow Analysis and Merge Points

Verifiers typically must analyze multiple paths rather than simply scanning instructions top to bottom. Where two branches merge, states must remain compatible for subsequent instructions.

~~~text
                 Condition
                /         \
            Branch A     Branch B
                \         /
                Merge point
                     │
              Next instruction
~~~

For a stack VM, stack depth and types at the merge point may need to match. For a register VM, the verifier needs to know whether registers used after the merge point are defined across all paths under consideration.

This analysis typically uses a **control-flow graph (CFG)** and abstract state propagation. It can catch structural bugs that a single test run on one input would miss.

## 5. Static Analysis and Specialized Checks

### 5.1. Static Analysis

**Static analysis** inspects code or program representations without fully executing the program against real input data. Tools can find:

- Potentially uninitialized variables or data regions.
- Unreachable branches or dead code.
- Potentially out-of-bounds index accesses.
- Data flows from untrusted inputs to sensitive operations.
- Potentially leaked resources.
- Missing error or state handling.

Some tools use simple rules; others use data-flow analysis, taint analysis, abstract interpretation, or API modeling.

Static analysis can produce **false positives** (warnings where real paths do not violate rules) or **false negatives** (missing real bugs). Results depend on models, assumptions, configuration, and tool depth.

### 5.2. Memory Safety Checks

Some platforms or verifiers can verify part of memory accesses, such as:

- Memory indices remaining within described bounds.
- References carrying suitable types or permissions.
- Instructions unable to arbitrarily forge valid references from numbers.
- Objects accessed within valid lifetimes per memory model.

Yet this capability is not universal. Native code can perform direct pointer operations that the OS checks only at the page/permission level upon access. Successful loading of a native file does not mean the loader proved every memory read/write is valid.

### 5.3. Resource and Limit Checks

An environment may validate declared limits upfront, such as module size, resource counts, memory permissions, requested maximum stack size, or configured allocation capacity.

Still, actual consumption can depend on input and execution paths. A structurally valid program can still consume excessive memory, open too many files, or spawn too many tasks at run time. Resource limits typically require **dynamic enforcement mechanisms** inside the OS, runtime, or sandbox.

## 6. Loader and Linker Checks Before Transferring Control

Even after an artifact passes a parser or verifier, the loader and linker still have their own conditions to check.

| Item | Possible Checks | Detectable Failures |
|---|---|---|
| Format and architecture | Headers, file kind, ISA, format version | Wrong format, wrong architecture, corrupted file |
| Load regions | Offsets, sizes, alignment, addresses, permissions | Out-of-bounds segments, invalid mappings |
| Entry point | Entry point lies in a valid code region per format | Invalid or non-executable entry point |
| Libraries | Can dependencies and matching versions be found? | Missing library, wrong ABI or architecture |
| Symbols | Can references be resolved? | Undefined symbol, conflict, or version mismatch |
| Relocations | Are relocation types supported and values representable? | Invalid relocation or overflow |
| Page permissions | Can read/write/execute permissions be set per policy? | Policy violation or unmappable region as requested |

These checks confirm the artifact **can be prepared to begin execution in the current environment**. They do not necessarily analyze the semantics of every computation in application code.

### 6.1. Successful Loading Is Not Whole-Program Semantic Verification

For example, the loader can:

- Read the executable file properly.
- Map segments.
- Load required libraries.
- Resolve symbols and relocations.
- Configure page permissions and entry point.

Yet after starting, the program can still:

- Miscompute due to algorithmic bugs.
- Encounter unexpected inputs.
- Divide by zero.
- Access vanished resources.
- Call failing remote services.
- Enter an infinite loop.

Therefore, **loader validation** and **program verification** occupy different scopes.

## 7. Execution Policies, Signatures, and Sandboxing

### 7.1. Execution Approval Policies

Beyond technical validity, a platform may decide whether an artifact is allowed to run. Policies may rely on:

- Publisher origin or signature.
- Allowed software lists (*allowlist*).
- User identity and process privileges.
- Organizational, device, or deployment environment rules.
- Resource kinds and APIs the program seeks to use.

A well-formed, runnable program can still be blocked by policy. That is a **control decision**, not necessarily a code structure defect.

### 7.2. Sandboxes and Capability Limits

A **sandbox** is an environment restricting a program's capabilities to limit impact on the rest of the system. It may restrict:

- Which files or directories can be accessed.
- Allowed network connections or service endpoints.
- Usable devices and APIs.
- Memory, CPU, or execution time quotas.
- Ability to spawn processes, load modules, or alter configuration.

Some sandboxes check declared permissions upfront; actual permissions are typically **enforced at run time**. Thus, admission into a sandbox does not mean all subsequent operations will succeed.

Sandboxes also do not replace structural verification. A malformed artifact should be rejected during parsing; a valid artifact attempting unauthorized actions should be blocked by policies or isolation mechanisms.

## 8. What Can Be Verified Upfront vs. What Needs Dynamic Checking?

| Property | Verifiable Upfront? | Why Runtime Checks May Still Be Needed? |
|---|---|---|
| File format, region sizes, offsets | Usually yes | Files or devices may change; I/O errors can arise when paging later. |
| Architecture and some ISA requirements | Can check declared metadata/features | Code may reach extended instructions only on one branch; environment may differ from assumptions. |
| Bytecode syntax and structure | Yes, if parser/verifier exists | Input data or late-loaded code may require further parsing. |
| Types and stack/register consistency | Yes, with suitable model and rules | Dynamic values, object state, and data errors can still occur. |
| Symbol references and relocations | Usually checked at link/load | Late-loaded modules or symbols used only on first call can fail later. |
| Signatures and integrity | Can check at receipt/install/launch | Additional artifacts may load later; keys/certs/policies can change. |
| Resource access permissions | Can check initial policy | Permissions can change, files can vanish, connections or resources can fail. |
| Correct business output | Provable only with sufficiently strong specs and methods | Real inputs and state vary widely; requires testing and runtime condition checks. |
| Actual CPU/RAM usage | Only estimable or checked against declared caps | Demand depends on data, control flow, and live load. |

Some properties can be strongly proven within bounded models, yet conclusions must not be stretched beyond assumptions. For instance, a verifier proving bytecode cannot forge invalid VM references does not automatically prove native libraries called by the VM are safe too.

### 8.1. Why Cannot All Behavior Be Verified Generally?

Programs can depend on external data, network state, time, user permissions, devices, and modules loaded only in the future. Certain general questions about program behavior also face theoretical decidability limits.

Hence practical systems combine multiple defenses:

- Pre-run structural and type checks.
- Static analysis and testing during development.
- Provenance authentication and artifact admission policies.
- Isolation and least-privilege limits during execution.
- Dynamic checks, logging, and monitoring while the program runs.

No single step replaces all remaining layers.

## 9. Example: An Invalid Bytecode Module

Suppose an execution engine uses a stack machine where the ADD instruction pops two numbers from the operand stack and pushes one result. A module is submitted:

~~~text
MODULE:
  PUSH_NUMBER 12
  ADD
  RETURN
~~~

A parser may accept the structure because every instruction is encoded properly. Yet a verifier tracking the stack observes:

| Instruction | Abstract State After Instruction |
|---|---|
| Start | [] |
| PUSH_NUMBER 12 | [Number] |
| ADD | Invalid: requires two Numbers but only one is present |

The verifier rejects the module before execution because **stack underflow is provable from the instruction structure**. Thanks to this, the engine does not have to execute up to ADD to catch the defect.

If the module is fixed:

~~~text
PUSH_NUMBER 12
PUSH_NUMBER 3
ADD
RETURN
~~~

The verifier can confirm stack consistency per the stated rules. At run time, the arithmetic result is 15. Yet the module may still contain other bugs: e.g., calling a denied external service, waiting indefinitely for a response, or computing a wrong business result. Stack verification addresses only **one class of properties**.

## 10. Example: A Native Artifact Accepted by the Loader Yet Still Failing

Suppose a native file has:

- Well-formed headers and segments.
- Matching CPU ISA.
- Valid code and data region sizes.
- Loadable required libraries and resolved symbols.
- Executable entry point inside a valid code region.

The loader accepts the file, sets up mappings, and transfers control. However, the program may execute:

~~~text
read_count_from_input()
divide_total_by_count()
~~~

If count is zero, the division can trigger an exception or platform-dependent undefined behavior. The loader cannot infer every input value will be nonzero merely from the file's structural validity. The program must check that condition at run time or rely on static proofs/checks suited to its model.

This example shows:

- **Loadable:** the artifact can be prepared and handed control.
- **Verified for certain properties:** tools checked specified rules.
- **Correct in all situations:** a much stronger conclusion that cannot be deduced from the first two.

## 11. Designing an Appropriate Verification Pipeline

When building an execution environment or software ingestion pipeline, checks can be organized around these questions:

| Question | Suitable Measure | Typical Timing |
|---|---|---|
| Was the artifact corrupted or tampered with? | Hash, digital signature, release origin check | Receipt, install, or launch |
| Do file format and architecture match? | Parser/loader validation | Load |
| Does intermediate code obey instruction rules? | Bytecode verifier or validator | Before executing module |
| Is stack/register state consistent? | Control-flow, type, and definite-assignment checks | Code verification |
| Can dependent components connect? | Linker, symbol resolution, ABI/version checks | Build, load, or module load |
| Is the program allowed to use resources? | Policy, capabilities, sandbox, OS permissions | Before and during run time |
| Are live inputs and state valid? | Runtime checks, data validation, error handling | During run time |
| Does behavior meet requirements? | Testing, analysis, monitoring, scoped verification | Development and operations |

Not every system needs every measure to the same extent. An embedded device may rely on fixed firmware and firmware-image verification on update; a virtual machine may verify bytecode on every load; a desktop OS may emphasize loaders, signatures, permissions, and sandboxing.

### 11.1. Selection Principles

1. **Verify as early as possible once information is available.** Format and structure can be checked before allocating execution resources.
2. **Verify at the right responsible layer.** Loader checks load conditions; verifier checks VM rules; policy engine controls permissions; application checks business conditions.
3. **Do not turn check results into overclaims.** State clearly the properties, assumptions, and scope verified by the tool.
4. **Keep dynamic checks for runtime-dependent conditions.** Inputs, I/O, resources, and services can change after the program starts.
5. **Fail safely.** If a required check fails, reject or quarantine the artifact per policy while logging enough cause for diagnosis.

## 12. Self-Check Questions

**Question 1.** Does an executable with a valid signature guarantee it contains no malicious code?

**Answer:** No. A signature verifies origin and integrity relative to a trusted key; it does not prove contents are safe or functionally right.

**Question 2.** A parser accepting bytecode means the bytecode will definitely run properly, right?

**Answer:** No. Parsers generally verify syntax and structure. Further steps such as type checking, bytecode verification, linking, and runtime checks may still be needed depending on platform.

**Question 3.** Why can a stack verifier reject code before running?

**Answer:** It can track abstract depth and types on the operand stack across instructions and branches. If an instruction needs two operands yet all paths supply only one, the violation is detectable pre-execution.

**Question 4.** Does a loader successfully loading a native file prove the algorithm is correct?

**Answer:** No. The loader primarily verifies format, mappings, libraries, symbols, relocations, and load permissions; it does not prove computational correctness.

**Question 5.** Does a program accepted by a verifier still need runtime checks?

**Answer:** Yes. Conditions such as inputs, I/O, permissions, connectivity, resources, and object state may be known only while the program runs.

**Question 6.** Can static analysis raise false warnings or miss bugs?

**Answer:** Yes. Outcomes depend on models, rules, assumptions, and tool capabilities; alerts must be evaluated and combined with other methods.

## 13. Thinking Summary

An environment can inspect programs pre-execution across multiple layers: **integrity and provenance**, **format and structure**, **syntax and instruction set**, **types and control flow**, **library linking**, plus **execution policies and permissions**. Virtual machines or runtimes with dedicated verifiers can check structural and safety properties of intermediate code; OS loaders generally focus on loading and linking conditions of native artifacts.

Not every environment has a verifier, and not every kind of code can be verified in the same way. A program passing upfront checks still must handle data, resources, I/O errors, and live states at run time. The right mental model is: **pre-execution verification reduces risks detectable early, while the runtime continues protecting and handling conditions arising during operation**.
