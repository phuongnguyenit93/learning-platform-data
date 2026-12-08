# Symbols, Symbol Resolution, Relocation, and Linking Errors

A C or C++ program is typically split across multiple source files. The compiler can compile each file into a separate object file, yet function calls and global variables across different files must still be connected into a complete program. That job belongs to the **linker**.

To connect the parts of a program, the linker needs to know which function or data a source-level name represents, which object file or library holds its definition, and what its final address will be. The three core concepts are **symbols**, **symbol resolution**, and **relocation**. When one of these steps fails, the linker may report errors such as `undefined reference`, `multiple definition`, or relocation errors.

## 1. From Source Files to an Executable

Building a multi-file program typically involves the following steps:

1. Preprocessing source code, expanding macros, and handling `#include` directives.
2. Compiling each translation unit into machine code and data in an object file.
3. Linking object files with one another and with required libraries.
4. Producing an executable or shared library with appropriate address layout and linking metadata.
5. At runtime, the OS loader loads the program; if shared libraries are used, the dynamic linker may further load libraries and resolve dynamic symbols.

```mermaid
flowchart TD
    A[main.c] --> P1[Preprocessing and compilation]
    B[math.c] --> P2[Preprocessing and compilation]
    C[io.c] --> P3[Preprocessing and compilation]
    P1 --> O1[main.o]
    P2 --> O2[math.o]
    P3 --> O3[io.o]
    O1 --> L[Linker]
    O2 --> L
    O3 --> L
    LIB[Libraries] --> L
    L --> EXE[Executable or shared library]
    EXE --> LD[Loader and dynamic linker]
    LD --> RUN[Running program]
```

Each independently compiled `.c` file typically forms a **translation unit**. The compiler can check syntax and data types within the current translation unit, but generally does not yet know the definitions of functions called from other files. The linker handles the remaining references once all input object files and libraries are available.

## 2. What Is a Symbol?

A **symbol** is a name that compilation and linking tools use to identify an entity in a program, such as a function, global variable, static data, or a special entry point. For example, in the snippet:

```c
int total = 0;

int add(int a, int b) {
    return a + b;
}
```

`total` and `add` are names that can appear in the object file's symbol table. The compiler and linker use this information to connect definitions with references.

A symbol typically has attributes such as:

- **Name:** the symbol name, or a mangled name in certain languages such as C++.
- **Value:** typically an address or relative offset to the entity, depending on the file type and symbol type.
- **Size:** the size of the data or function if provided by the format.
- **Type:** for example function, object, section, or another special type.
- **Binding:** specifies linking scope such as local, global, or weak in ELF.
- **Visibility:** controls where the symbol can be seen or exported, especially for shared libraries.
- **Section index:** indicates which section the symbol belongs to, or a special state such as undefined.

In an ELF object file, symbol information typically resides in `.symtab` alongside string names in `.strtab`. For dynamically linked programs or libraries, `.dynsym` holds the symbols needed by the dynamic linker; `.dynstr` holds the corresponding names. A stripped executable may no longer have a complete `.symtab`, yet retain the dynamic information needed to run.

### Defined and Undefined Symbols

A **defined** symbol has a definition within the current object file. An **undefined** symbol is a name referenced there whose definition will be supplied by another object file or library.

For example, `main.c` calls `add()` without defining it:

```c
/* main.c */
int add(int a, int b);

int main(void) {
    return add(2, 3);
}
```

In `main.o`, the symbol `add` is undefined. If `math.o` defines `add`, the linker can connect that reference to the definition in `math.o`.

## 3. Symbol Table

An object file contains a symbol table describing the names it defines or references. This table is not a runtime table of program variables; it is metadata serving linking tools and, in some cases, debugging.

A simplified view:

| Symbol | Object File | Status | Meaning |
| --- | --- | --- | --- |
| `main` | `main.o` | Defined | Function defined in this file. |
| `add` | `main.o` | Undefined | Function called here but defined elsewhere. |
| `total` | `math.o` | Defined | Global variable defined in this file. |
| `printf` | `main.o` | Undefined | C library function provided when linked against the appropriate library. |

The linker compares symbol names and attributes to determine which definition satisfies each reference. In C, link-level symbol names are usually close to the function or variable names in source code. In C++, names may undergo **name mangling** to encode namespaces, classes, parameter types, and other details; thus a function named `process` may appear in the symbol table as a longer, less human-readable name.

## 4. Linking Scope: Local, Global, and Weak

In ELF, a symbol's binding attribute affects how the linker treats that name:

- **Local:** meaningful only within the object file containing the symbol. A local symbol with the same name in another file does not conflict with it.
- **Global:** can be used to satisfy references from other object files.
- **Weak:** a definition or reference with special precedence; a strong global definition generally takes precedence over a weak definition of the same name.

In C, the `static` keyword at file scope creates internal linkage for a function or variable. That name is usable only within the current translation unit:

```c
/* counter.c */
static int local_count = 0;

static void increment_local(void) {
    ++local_count;
}
```

A variable or function at file scope without `static` generally has external linkage, unless other language rules apply. Other files can declare that name to reference the definition.

### `extern` Declarations and Definitions

A declaration tells the compiler the name and type of an entity. A definition provides the actual entity and typically allocates storage for an object or provides the function body.

```c
/* settings.h */
extern int retry_limit;   /* declaration, does not create a definition */

/* settings.c */
int retry_limit = 5;      /* single definition */
```

Other files can include `settings.h` and use `retry_limit`. Only one translation unit should contain this ordinary global variable definition. Placing `int retry_limit = 5;` directly in a header included across multiple files can cause the linker to report a multiple definition error.

For functions, a header usually contains the prototype and a single `.c` file contains the function body. Placing a function definition without language rules allowing repetition in a header included across multiple translation units can produce duplicate definitions. In C++, `inline` functions and templates are commonly defined in headers under the language's One Definition Rule (ODR); warnings about duplicate definitions should not be applied mechanically to those cases. In C, a `static` function in a header creates a separate copy with internal linkage in each translation unit; this can be valid, though one must be mindful of generated code and separate state.

## 5. Symbol Resolution: How Does the Linker Find Definitions?

**Symbol resolution** is the process by which the linker finds a matching definition for each reference to an undefined symbol. Conceptually, the linker:

1. Reads the symbol tables of input object files.
2. Collects symbol definitions that can be exported for linking.
3. Finds a matching definition for each undefined reference.
4. Checks for conflicting definitions, binding rules, and format/architecture constraints.
5. Records addresses or metadata needed for the relocation step to update reference sites.

For example, `main.o` references `add`, while `math.o` defines `add`. The linker matches the reference in `main.o` with the definition in `math.o`. Then it can replace placeholders in the machine code of `main.o` with the appropriate address or offset so the call reaches `add`.

### Multi-File C Example

```c
/* math_utils.h */
#ifndef MATH_UTILS_H
#define MATH_UTILS_H

int add(int a, int b);

#endif
```

```c
/* math_utils.c */
#include "math_utils.h"

int add(int a, int b) {
    return a + b;
}
```

```c
/* main.c */
#include "math_utils.h"

int main(void) {
    return add(2, 3) == 5 ? 0 : 1;
}
```

Compile and link:

```bash
cc -Wall -Wextra -c main.c -o main.o
cc -Wall -Wextra -c math_utils.c -o math_utils.o
cc main.o math_utils.o -o demo
./demo
```

The two `-c` commands create object files without linking them into an executable. The final command passes both object files to the linker, allowing it to find the `add` definition and produce the `demo` program.

If `math_utils.o` is omitted:

```bash
cc main.o -o demo
```

the linker cannot find the definition of `add` and typically reports `undefined reference to 'add'` on GNU toolchains.

## 6. Static Libraries and Link Order

Symbol definitions can come from individual object files, static libraries, or shared libraries.

A **static library** is typically an archive containing multiple object files, such as `libmath.a`. The linker can extract the needed object members to resolve unsatisfied symbols. With GNU `ld`, traditional archive libraries are typically processed in command-line order: when encountering an archive, the linker looks for members needed by currently unresolved references.

Therefore, the common ordering places object files and dependent libraries before libraries that supply definitions:

```bash
cc main.o -lmath -o demo
```

If `libmath.a` in turn depends on `libsupport.a`, the order is typically:

```bash
cc main.o -lmath -lsupport -o demo
```

Exact rules may differ with other linkers or when using group options, whole-archive flags, or other linking mechanisms. When encountering an undefined reference even though the library is present, check both library paths and argument ordering.

**Shared libraries** (such as `.so` on Linux) are typically linked so the program references dynamic symbols. The executable stores dependency metadata and required dynamic symbols; at runtime, the dynamic linker locates and loads the corresponding library.

## 7. Relocation: Updating Addresses After Code and Data Layout

When compiling a single source file, the compiler does not yet know the exact final addresses where the linker will place code and data sections. Therefore, machine code in an object file may contain temporary address fields or incomplete values.

**Relocation** is the process by which the linker or dynamic linker updates locations referencing symbols once their positions are determined. A **relocation entry** typically describes:

- The location to update within a section or code/data region.
- The relocation type, determining how to compute the value to write.
- The referenced symbol.
- The addend (a constant offset to add), if provided by the relocation type and storage format.

In ELF, relocation sections typically have names such as `.rel.text`, `.rela.text`, or other relocation sections depending on architecture and object file. A relocation entry points into the symbol table so the linker knows which name needs resolution.

### Example: Calling a Function in Another File

Suppose `main.o` contains a call instruction to `add()`. The compiler knows there is a symbol named `add` but does not know the function's final address. The object file may contain a relocation entry at the address/offset field of the call instruction, referencing the symbol `add`.

When the linker places `add` in the executable, it computes the value to write into the reference field according to the architecture's relocation type. The call in `main` can then transfer control to the correct address of `add`.

### Conceptual Relocation Formulas

Common notation used in relocation descriptions:

- `S`: resolved address of the symbol.
- `A`: addend, a constant offset added to the calculation.
- `P`: address of the location holding the field to be relocated.

Some common relocation forms can be described conceptually as follows:

| Form | Illustrative Formula | Meaning |
| --- | --- | --- |
| Absolute | `S + A` | Writes an absolute address or value associated with the symbol. |
| PC-relative | `S + A - P` | Writes an offset from the reference site to the target symbol. |

These are illustrative formulas for common forms; exact formulas, field widths, signed/unsigned rules, and how `P` is determined depend on CPU architecture, ABI, and the specific relocation type. For example, relative call instructions on some architectures use an offset measured from the address of the next instruction rather than the exact byte address of the relocation field.

Relocation does not occur only on function calls. It can also update addresses of global variables, data pointers, function tables, literal addresses, or other structures that require cross-section references.

## 8. Static Relocation and Dynamic Relocation

In **static linking**, the linker resolves references resolvable at build time, lays out sections, and applies relocations to produce an executable or library. If all library code is embedded from static archives, the program may not need that library at runtime, although it may still depend on other system runtime components.

In **dynamic linking**, the executable may reference symbols provided by shared libraries. Some relocations are handled by the dynamic linker when the program loads; some function calls may be resolved lazily (lazy binding) upon first call if configuration and platform allow.

On ELF, two common structures are:

- **GOT (Global Offset Table):** a table holding addresses or values used to access global/data symbols and certain references whose addresses must be updated at load time.
- **PLT (Procedure Linkage Table):** stubs supporting function calls through shared libraries; the PLT can dispatch to the dynamic linker to resolve a symbol and update state for subsequent calls.

The GOT and PLT allow program code to reference dynamic symbols without knowing library addresses ahead of time across runs. Exact implementation details depend on architecture, ABI, linker, and options such as eager binding or lazy binding.

```mermaid
flowchart TD
    A[Executable with dynamic symbols and relocations] --> B[Loader loads executable]
    B --> C[Dynamic linker locates shared libraries]
    C --> D[Maps libraries into address space]
    D --> E[Resolves dynamic symbols]
    E --> F[Applies dynamic relocations]
    F --> G[Starts program execution]
    G --> H[Calls via PLT/GOT if used]
```

## 9. Common Linking Errors

### `undefined reference` or `undefined symbol`

The linker cannot find a matching definition for a referenced symbol. Common causes:

- Forgetting to include the object file containing the definition in the link command.
- Forgetting to link a required library or using the wrong path.
- Library ordering incompatible with the linker's rules.
- Mismatched function name or signature, especially when mixing C and C++ without handling name mangling.
- Symbol has internal linkage (`static`) or visibility disallowing external reference.
- Selected library does not contain the expected symbol version.

If the error occurs at build time, the static linker usually failed to resolve the reference. If the error occurs at runtime with a dynamic linker message stating a symbol was not found, inspect the actual loaded shared library, ABI version, exported symbols, and library search paths.

### `multiple definition` or Duplicate Symbol

There are multiple strong definitions with the same name across input object files or libraries. A common cause is placing a global variable definition in a header included by multiple files, or defining the same function in multiple translation units.

The fix is typically to keep one definition in exactly one source file, place an `extern` declaration or prototype in the header, and include the header wherever needed.

### `cannot find -l...`

The linker cannot locate the requested library by name. Check the library name, search directories (`-L`), library architecture, and development package installation. A flag like `-lmath` typically searches for a file following naming conventions such as `libmath.so` or `libmath.a`, depending on platform and linker options.

### Relocation Truncated, Out of Range, or Unsupported Relocation

The value to write into a relocation field does not fit the field width or violates constraints of the relocation type. For example, a relative jump instruction has a limited offset range while the target symbol lies too far away. Or an object file was built for an architecture or ABI incompatible with the linker/target being used.

The fix depends on architecture: choose an appropriate code model, use compatible compilation/linking flags, arrange sections appropriately, or adjust symbol access as required by the platform. One should not blindly add random linker flags without knowing which relocation type caused the error.

### Architecture or ABI Incompatibility

A 32-bit object file cannot always be linked directly with a 64-bit object file; similarly, object files for different CPU architectures or different ABIs may be incompatible. Check the format, class, machine, calling convention, data types, and library versions.

## 10. Tools for Inspecting Symbols and Relocations

On ELF/Linux systems, useful tools include:

| Tool | Purpose |
| --- | --- |
| `nm file.o` | Lists symbols; typically displays `U` for undefined and other letters for definitions. |
| `nm -C file.o` | Demangles C++ symbol names for readability. |
| `readelf -Ws file.o` | Displays the symbol table and attributes such as binding, type, visibility, and section index. |
| `readelf -r file.o` | Displays relocation entries. |
| `objdump -dr file.o` | Displays disassembly alongside relocation information near machine instructions. |
| `readelf -d app` | Displays the dynamic section and library dependency metadata. |

Example:

```bash
nm main.o
readelf -Ws main.o
readelf -r main.o
objdump -dr main.o
```

If `nm main.o` displays `U add`, it indicates `main.o` references the symbol `add` without defining it in that file. After linking with `math_utils.o`, that symbol can be resolved.

When the linker reports an error, identify the failing symbol name first, locate which file references it and which file defines it, and then examine binding, visibility, architecture, and relocations. This systematically isolates the cause instead of guessing from a long build command line.

## 11. Workflow for Diagnosing a Linking Error

Suppose a build reports:

```text
undefined reference to `add'
```

You can troubleshoot in the following order:

1. **Confirm a definition exists:** locate the `add` function in source files and verify which file actually compiles that definition.
2. **Inspect object files:** use `nm math_utils.o` to confirm the symbol is exported; use `nm main.o` to confirm the reference is undefined.
3. **Check the link command:** ensure `math_utils.o` or the library containing it is present in the final link command.
4. **Check archive order:** if the definition is in a `.a` archive, place the library after object files needing its symbols per linker rules.
5. **Check linkage and visibility:** verify the definition is not unexpectedly restricted by `static` or hidden visibility.
6. **Check language and ABI:** if one side is C++ and the other is C, ensure symbol names are exported under compatible conventions, such as using `extern "C"` for C interfaces when needed.
7. **Relink and test the executable:** confirm the linker reports no errors and the program can load required libraries.

If the error is a duplicate symbol, search for all definitions rather than only the call sites. If the error is relocation out of range, examine the relocation type and architecture in the diagnostic message or `readelf`/`objdump` output.

## 12. Key Reminders When Working with C and C++

- Headers typically contain declarations, data types, macros, and inline functions; ordinary global variable definitions should be placed in a single source file.
- `extern` typically declares a symbol defined elsewhere; it does not itself create a variable definition.
- `static` at file scope creates internal linkage in C, so the symbol cannot serve as a global definition from another file.
- C++ name mangling encodes type and scope information; two functions with the same name but different parameters can be two distinct symbols.
- `extern "C"` in C++ requests C-style linkage for wrapped declarations, commonly used to create interfaces callable from C or compatible with a C ABI.
- The linker generally does not fully check type compatibility between every definition and declaration across translation units; shared headers help reduce the risk of mismatched declarations.
- Static linking and dynamic linking differ in resolution timing and how library code is provided; both still require resolving symbol references and applying appropriate relocations.

## Key Takeaways

- A symbol is a name representing a function, variable, or entity that compilation/linking tools need to identify.
- The symbol table describes defined or referenced symbols; undefined symbols can be satisfied by another object file or library.
- Symbol resolution finds a matching definition for each reference; binding and visibility govern whether a definition can be used.
- Relocation updates address or offset fields in code/data once the linker knows the locations of symbols and sections.
- The static linker typically handles symbols and relocations at build time; the dynamic linker continues handling dynamic symbols and relocations at load time or during execution.
- `undefined reference` usually indicates a missing matching definition; `multiple definition` indicates duplicate definitions; relocation out of range reflects constraints on address distance or field width.
- Use `nm`, `readelf`, and `objdump` to determine which symbols are undefined, where definitions live, and which relocations need processing.
