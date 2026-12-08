# Local Properties with `local` and Scoping in `sequential` or Macros

In Apache Ant, properties are commonly used to share configuration across multiple targets, such as source directories, library versions, or output directories. However, some values only need to exist inside a single target, a sequential execution block, or a single macro call. If every value were placed at the project-wide scope, targets or macros could accidentally share property names and interfere with each other.

Ant provides the `<local>` task to declare local properties. Such a property is visible only within the declared scope, allowing property names to be reused across targets, `sequential` blocks, or macro invocations without leaking values to outer scopes.

## 1. Project-wide properties and local properties

Normally, properties are declared using the `<property>` task at the project level:

```xml
<project name="local-property-demo" default="show" basedir=".">

    <property name="environment" value="production"/>

    <target name="show">
        <echo message="Environment: ${environment}"/>
    </target>

</project>
```

The `environment` property can be used across targets in the project. Ant has an immutability rule: once a property is set, a subsequent standard declaration with the same name will not change the existing value.

This is useful for shared configuration, yet it can cause difficulties when a target needs a temporary value with the same name. For example, the project sets `environment=production`, while a test target wants to use `environment=test`. Simply calling `<property>` again will not replace the project-wide value that has already been set.

`<local>` creates a dedicated scope for a property. Within that scope, the local property can shadow a same-named property in an outer scope. When leaving the local scope, the outer value becomes visible again.

## 2. Declaring local properties with `<local>`

The `<local>` task declares a property name that will have local scope:

```xml
<target name="test">
    <local name="environment"/>
    <property name="environment" value="test"/>
    <echo message="Environment inside target: ${environment}"/>
</target>
```

`<local>` only declares the scope and property name; it does not assign a value by itself. After declaring it, you can use `<property>` to set the local value. Declare `local` before the property is used or set in that scope.

The complete example below shows a local property shadowing a project-wide property inside a target:

```xml
<project name="local-property-demo" default="demo" basedir=".">

    <property name="environment" value="production"/>

    <target name="demo">
        <local name="environment"/>
        <property name="environment" value="test"/>
        <echo message="Inside demo: ${environment}"/>
    </target>

    <target name="show-global">
        <echo message="Outside demo: ${environment}"/>
    </target>

</project>
```

Run both targets:

```sh
ant demo show-global
```

Inside the `demo` target, Ant displays `test`. Inside the `show-global` target, Ant displays `production`. The value `test` only exists within the scope of the `demo` target; it does not modify the project-wide property.

If `<local name="environment"/>` is omitted, `<property name="environment" value="test"/>` cannot overwrite the `environment` property already set at the project level. In that case, the target still sees `production`.

## 3. Scope inside a target

When `<local>` is declared inside a target, the local property is effective within that target. Other targets do not see this local value.

```xml
<project name="target-scope-demo" default="run" basedir=".">

    <property name="message" value="Project value"/>

    <target name="run">
        <local name="message"/>
        <property name="message" value="Value for run target"/>
        <echo message="run: ${message}"/>
    </target>

    <target name="another">
        <echo message="another: ${message}"/>
    </target>

</project>
```

When running:

```sh
ant run another
```

the `run` target uses `Value for run target`; the `another` target uses `Project value` again. Thus, targets can use familiar property names without creating a separate project-wide name for every temporary value.

If the project does not declare a global property of the same name, the local property can only be referenced within the declared local scope. After exiting the target, there is no fallback global value; therefore, do not expect other targets to read a local value.

## 4. Scope inside a `sequential` element

`<sequential>` is a container task that executes child tasks in order. It is often used inside `<parallel>` to group steps that must run sequentially within each branch, or appears in the body of a macro.

When `<local>` is declared inside a `sequential` block, the property is scoped to that sequential block. This is useful when multiple sequential branches need to use the same property name while keeping separate values.

Example of two independent branches in `<parallel>`:

```xml
<project name="sequential-local-demo" default="run" basedir=".">

    <target name="run">
        <parallel>
            <sequential>
                <local name="component"/>
                <property name="component" value="api"/>
                <echo message="Building ${component}"/>
            </sequential>

            <sequential>
                <local name="component"/>
                <property name="component" value="web"/>
                <echo message="Building ${component}"/>
            </sequential>
        </parallel>
    </target>

</project>
```

Both branches use the name `component`, yet each `sequential` block has its own local scope. The first branch prints `Building api`, and the second prints `Building web`. The local properties do not overwrite each other and do not create a shared `component` property at the project level.

The important point is to place `<local>` inside each `sequential` block, before the task that sets the value. If you declare a local property in an enclosing scope and let multiple branches share it, that value belongs to the enclosing scope and is no longer two separate values per branch.

`<parallel>` can execute branches concurrently. Local properties per `sequential` help avoid property name collisions between those branches. However, this does not by itself make shared output files, directories, or resources safe when multiple branches write at once; those resources still need to be organized separately or synchronized properly.

## 5. Scope inside a macro

Ant macros let you define a reusable group of tasks parameterized by input attributes. If a macro needs intermediate properties, those properties should be scoped to the macro invocation so successive calls do not affect each other.

Example declaring the `build-component` macro:

```xml
<project name="macro-local-demo" default="run" basedir=".">

    <macrodef name="build-component">
        <attribute name="component"/>
        <sequential>
            <local name="component.message"/>
            <property name="component.message"
                      value="Preparing @{component}"/>
            <echo message="${component.message}"/>
        </sequential>
    </macrodef>

    <target name="run">
        <build-component component="api"/>
        <build-component component="web"/>
    </target>

</project>
```

In this example:

- `<macrodef>` defines the `build-component` macro.
- `<attribute name="component"/>` declares an input attribute of the macro.
- `@{component}` is the syntax for referencing the macro attribute inside the macro body.
- `<local name="component.message"/>` declares the local intermediate property.
- `${component.message}` reads the property after it has been set.

When the `run` target invokes the macro with `component="api"`, the macro produces the message `Preparing api`. The next invocation with `component="web"` produces `Preparing web`. The `component.message` property is scoped to the macro invocation, so the values from the two calls do not conflict.

Inside a macro, distinguish these two syntaxes:

| Syntax | Meaning |
|---|---|
| `@{component}` | Substituted with the attribute value of the macro invocation |
| `${component.message}` | Reads an Ant property in the active scope |

A macro attribute is not an Ant property. If you need to hold an intermediate value for multiple tasks inside the macro to use together, you can assign it to a local property as shown above.

## 6. Combining local scope with project-wide properties

A common pattern is to keep shared configurations at the project level and use local properties for values temporary to a specific target or macro.

```xml
<project name="build-config-demo" default="run" basedir=".">

    <property name="build.dir" location="build"/>
    <property name="default.profile" value="production"/>

    <target name="run">
        <local name="profile"/>
        <property name="profile" value="test"/>
        <echo message="Profile: ${profile}"/>
        <echo message="Output: ${build.dir}"/>
    </target>

</project>
```

Here, `build.dir` is a project-wide property because many targets may need the output directory. `profile` is only a value local to the `run` target, so it is declared with `<local>`.

You do not need to declare `local` for every property. Use project-wide properties when multiple parts of the build need the same stable configuration; use `local` when a value is meaningful only within a specific execution scope or needs isolation across invocations.

## 7. Rules and limitations to remember

- The `<local>` task has been available since Apache Ant 1.8.0. Builds using older Ant versions may not recognize this task.
- `<local>` only declares the property name and scope; it does not take a `value` attribute to assign a value directly.
- Place `<local>` before using or setting the property within that scope.
- A local property can shadow a same-named property in an outer scope; upon leaving the scope, the outer property becomes visible again.
- Local properties still follow the single-assignment rule within their scope. Declaring `local` does not turn a property into an arbitrarily reassignable variable.
- Do not declare `local` in arbitrary places outside the scopes supported by Ant, such as `target`, `sequential`, or `macrodef`.
- A local property is not a Java variable or a shell variable; it is an Ant property whose scope is restricted by Ant's scoping mechanism.

The following example is conceptually invalid because `local` has not been declared before use:

```xml
<target name="incorrect-order">
    <echo message="${temporary.value}"/>
    <local name="temporary.value"/>
    <property name="temporary.value" value="hello"/>
</target>
```

Move `<local>` earlier:

```xml
<target name="correct-order">
    <local name="temporary.value"/>
    <property name="temporary.value" value="hello"/>
    <echo message="${temporary.value}"/>
</target>
```

## 8. Common errors

| Symptom | Common cause | Resolution |
|---|---|---|
| Local value does not replace project-wide property inside a target | `<local>` was not declared before setting the property | Add `<local name="..."/>` in the right scope before the value-setting task |
| Another target still sees the project-wide value | Reading the global property after the local target has finished | This is expected behavior; `local` does not overwrite the outer project value |
| Local property is not found | Referencing it outside the declared target, sequential, or macro scope | Move usage into the proper scope or pass data via an appropriate mechanism |
| Two `sequential` branches overwrite each other's values | The property was declared in an enclosing scope instead of each branch | Declare the same local name separately inside each `sequential` |
| Macro invocations unexpectedly share an intermediate value | The intermediate property was not declared local inside the macro | Declare `local` inside the macro body to isolate each invocation |
| Ant reports it does not recognize the `local` task | The running Ant version is older than 1.8.0 | Use an Ant version supporting `local` or redesign property names in a compatible way |
| Local property retains an old value within the same scope | The property was already set earlier in the same scope | Check declaration order and avoid expecting local properties to be reassignable like ordinary variables |

## 9. Checklist for using `<local>`

- [ ] Determined whether the property is shared configuration or a scoped temporary value.
- [ ] Declared `<local name="..."/>` inside the appropriate target, sequential, or macro.
- [ ] Placed the `local` declaration before the property is set or used.
- [ ] Understood that a same-named property in an outer scope is a separate value that can be temporarily shadowed by `local`.
- [ ] Declared `local` inside each `sequential` branch that needs its own value.
- [ ] Declared intermediate macro properties as `local` so invocations remain independent.
- [ ] Verified the runtime environment uses Apache Ant 1.8.0 or later.

When used in the right scope, `<local>` lets a buildfile reuse property names much more safely. Targets can keep private values, `sequential` branches can isolate their data, and macros can be invoked repeatedly without leaving intermediate properties at the project level.
