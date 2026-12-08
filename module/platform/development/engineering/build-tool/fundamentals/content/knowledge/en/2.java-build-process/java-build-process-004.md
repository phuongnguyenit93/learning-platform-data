# Compiling Multiple Java Files with Packages and Inter-Class Dependencies

In a small Java program, all source code can live in a single file. As the program grows, we typically split classes by responsibility and place them in separate packages. When doing so, one class may use a class declared in another file or another package. The compilation process needs to recognize all relevant source files, locate dependent classes, and place bytecode files into the proper directory structure.

This lesson covers how to organize source code, compile multiple files with **javac**, use **classpath** and **sourcepath**, run packaged classes, and handle common errors.

## 1. Distinguishing Source Code, Packages, and Bytecode

Java usually goes through two separate steps:

1. **Compilation:** the **javac** compiler reads **.java** files, checks syntax and data types, resolves references between classes, and generates **.class** bytecode files.
2. **Execution:** the **java** command launches the JVM, loading the main class and the classes the program needs from the classpath.

A package is a namespace containing classes. Packages help organize classes, prevent name collisions, and reflect the program's structure. For example, the declaration:

    package com.example.model;

indicates that the class belongs to the **com.example.model** package. When organizing a project following common conventions, the package name maps to subdirectories under the source root directory:

    src/
      com/
        example/
          model/
            Product.java

Thus, **src** is the source root directory in this example; the package path begins beneath **src**. Package names and directory names must match in uppercase and lowercase lettering, especially when the project is compiled on a case-sensitive operating system.

Each source file normally contains one top-level **public** class, and the filename must match that class name. For instance, the class **public class Product** resides in **Product.java**.

## 2. Example of a Project with Interdependent Classes

Suppose a program manages a product. We divide the program into three parts:

- **Product** holds product information.
- **ProductService** processes information for a product.
- **Main** creates objects, calls the service, and prints the result.

Directory structure:

    product-app/
      src/
        com/
          example/
            model/
              Product.java
            service/
              ProductService.java
            app/
              Main.java
      out/

The **src** directory holds source code. The **out** directory is where **.class** files are stored after compilation. We create **out** before invoking **javac**.

### File Product.java

Path: **src/com/example/model/Product.java**

    package com.example.model;

    public class Product {
        private final String name;
        private final double price;

        public Product(String name, double price) {
            this.name = name;
            this.price = price;
        }

        public String getName() {
            return name;
        }

        public double getPrice() {
            return price;
        }
    }

The **Product** class belongs to the **com.example.model** package. Both fields are declared **private**; other classes read their values through getters.

### File ProductService.java

Path: **src/com/example/service/ProductService.java**

    package com.example.service;

    import com.example.model.Product;

    public class ProductService {
        public String describe(Product product) {
            return product.getName() + " costs " + product.getPrice();
        }
    }

The **ProductService** class belongs to the **com.example.service** package. The **import** statement allows using the simple name **Product** instead of writing the fully qualified name **com.example.model.Product** everywhere. An import only helps the compiler identify the referenced type; the import statement itself does not compile or package that class.

### File Main.java

Path: **src/com/example/app/Main.java**

    package com.example.app;

    import com.example.model.Product;
    import com.example.service.ProductService;

    public class Main {
        public static void main(String[] args) {
            Product product = new Product("Notebook", 4.5);
            ProductService service = new ProductService();

            System.out.println(service.describe(product));
        }
    }

The **Main** class depends on both **Product** and **ProductService**. The **ProductService** class also depends on **Product**. This relationship can be represented as:

    Main
      |----> Product
      |
      +----> ProductService ----> Product

The arrows indicate that the class on the left needs to know the type of or use the class on the right. The compiler must locate the definitions of these types to check the program.

## 3. Compiling All Source Files in a Single Command

When there is a small number of files, the most straightforward approach is passing all source paths to **javac**. Open a terminal at the root **product-app** directory, create the output directory, and run:

    mkdir out
    javac -d out src/com/example/model/Product.java src/com/example/service/ProductService.java src/com/example/app/Main.java

If the **out** directory already exists, skip the directory creation command. Depending on the operating system and shell, the command to create a directory may differ; what matters is that the destination directory already exists before compiling.

In the **javac** command:

- **-d out** specifies the destination directory for storing **.class** files.
- The **.java** paths list the source files to compile.
- The compiler parses package declarations and type references across the supplied files.

You do not need to sort files in dependency order when passing all of them in a single **javac** invocation. The example above could list **Main.java** before **Product.java**; the compiler can still resolve the types because all three source files are included in the same compilation pass.

After successful compilation, the output structure looks like:

    out/
      com/
        example/
          model/
            Product.class
          service/
            ProductService.class
          app/
            Main.class

**javac** creates package directories underneath **out** based on the package declarations. The **out** directory is the root of the compiled package tree.

## 4. Running a Packaged Main Class

From the root **product-app** directory, run:

    java -cp out com.example.app.Main

In this command:

- **-cp out** (short for **-classpath out**) tells the JVM where to find compiled classes.
- **out** must be the root directory containing the **com** directory, not **out/com/example/app**.
- **com.example.app.Main** is the fully qualified class name, consisting of the package and class name.
- Do not append the **.class** extension to the class name when running with **java**.

Output:

    Notebook costs 4.5

If running the command from a different directory, adjust the classpath and source paths accordingly. Relative paths are always resolved from the terminal's current working directory.

## 5. Compiling in Stages

In some workflows, classes are compiled at different times. In that case, dependent classes must already be available as **.class** files or as source files the compiler can locate.

Still from the project root directory and ensuring **out** exists, run sequentially:

    javac -d out src/com/example/model/Product.java
    javac -cp out -d out src/com/example/service/ProductService.java
    javac -cp out -d out src/com/example/app/Main.java

The first command generates **Product.class**. The second command uses **-cp out** to find **Product.class** while compiling **ProductService**. The third command also uses **-cp out** to find both **Product.class** and **ProductService.class**.

Here, the two options serve different roles:

- **-d out** specifies where to write the newly compiled classes.
- **-cp out** specifies where to find already-compiled classes needed for the current compilation.

If you omit **-cp out** in the second or third command, **javac** may fail to find the classes generated in **out**, because that directory does not automatically become part of the classpath simply by being used as the output directory.

After completing all three commands, run the program with the same classpath:

    java -cp out com.example.app.Main

Staged compilation is useful when a project has independent parts or when a library has been compiled beforehand. For small projects, compiling all source files in one command is usually simpler.

## 6. Using sourcepath to Locate Dependent Source Files

If you want to specify a starting source file, you can use **-sourcepath** to tell **javac** where to look for other **.java** files that it references.

With the project structure above, the following command can compile **Main** along with the dependent source files the compiler finds under **src**:

    javac -d out -sourcepath src src/com/example/app/Main.java

When **Main** references **Product** and **ProductService**, the compiler locates the corresponding source files by package under the **src** directory. If **ProductService** in turn references **Product**, the compiler can also find and compile **Product**'s source file.

**-sourcepath** is where to search for **source code**; **-cp** is where to search for **compiled classes and libraries**. These two options address two different types of inputs. Both can be specified when a project needs to locate both source files and precompiled libraries.

Using sourcepath depends on whether the directory structure matches package names. By common convention, the sourcepath root directory is **src**, and the **com.example.model** package lives in **src/com/example/model**.

## 7. Common javac Options

| Option | Purpose |
| --- | --- |
| **-d <directory>** | Writes **.class** files into the target directory following the package structure. |
| **-cp <path>** | Searches for required compiled classes and libraries. **-classpath** can also be used. |
| **-sourcepath <path>** | Searches for dependent **.java** files during compilation. |
| **-encoding UTF-8** | Specifies the source file encoding. Useful when source files contain Vietnamese characters. |
| **-Xlint:all** | Asks the compiler to display more warnings. |

For example, if the source code contains Vietnamese characters and you want to see warnings:

    javac -encoding UTF-8 -Xlint:all -d out src/com/example/model/Product.java src/com/example/service/ProductService.java src/com/example/app/Main.java

The classpath can contain multiple entries. On Windows, entries are normally separated by a semicolon (**;**); on Linux and macOS, a colon (**:**) is normally used. For example:

    java -cp "out;lib/example.jar" com.example.app.Main

    java -cp "out:lib/example.jar" com.example.app.Main

The two lines above illustrate classpath syntax across two operating system families. When using a specific shell, keep the separator required by that operating system.

## 8. Common Errors and How to Fix Them

### Package Does Not Exist Error

The message may include **package ... does not exist**. Common causes include a missing source file in the compilation command, an incorrect import declaration, a wrong package name, or a classpath/sourcepath not pointing to the right root directory.

How to check:

1. Read the **package** statement at the top of the referenced file.
2. Verify whether the source file resides under the sourcepath root according to the exact package path.
3. If the class is already compiled, verify whether the classpath contains the root directory of the package tree.
4. If compiling multiple files together, check whether the argument list includes all required files.

### cannot find symbol Error

The **cannot find symbol** error means the compiler could not resolve a class, method, or variable name at its point of use. For errors involving another class, check imports, spelling, packages, and whether the dependent class was included in the compilation pass or on the classpath.

### Filename Does Not Match Public Class Name Error

If **public class Product** is declared, the filename must be **Product.java**. Java is case-sensitive regarding class names and filenames on many filesystems.

### Could not find or load main class Error

This error appears when the JVM cannot locate the requested class. Check:

- Whether the classpath points to the root directory containing the compiled package tree.
- Whether the class name includes the full package, e.g., **com.example.app.Main**.
- Whether **Main.class** was created at the exact path **out/com/example/app/Main.class**.
- Whether the package name matches uppercase and lowercase letters exactly.

### NoClassDefFoundError While the Program Is Running

This error usually indicates the JVM started running but failed to load a required class. A class may have been present at compile time yet missing from the runtime classpath. Add the directory or JAR containing that class to the **java** command's classpath.

### Compiles Successfully but Runs an Old Version of a Class

If the output directory retains **.class** files from a previous compilation, the JVM might load outdated bytecode when the classpath contains multiple directories with the same class name. Check the order of classpath entries and consider recreating the output directory before a clean build. Only delete the project's own output directory when you are certain it is a directory generated solely for builds.

## 9. Connection to Build Tools

Invoking **javac** directly helps clarify the steps that build tools automate:

- identifying directories containing source code;
- locating dependent classes and libraries;
- compiling source code;
- placing bytecode into an output directory;
- creating a runnable package or configuring the classpath at launch.

When a project grows larger, Maven or Gradle can manage these steps via build configuration. Those tools generally follow directory conventions, track dependent libraries, and run compilation by task. Regardless of the tool used, the concepts of package, classpath, sourcepath, and output directory retain the exact same meaning.

When troubleshooting a build error, identify which step failed: the compiler could not find source code, could not find compiled classes, or the JVM could not find a class at runtime. Distinguishing these cases properly helps select the right place to check: the list of source files, package/import declarations, sourcepath, classpath, or output directory.
