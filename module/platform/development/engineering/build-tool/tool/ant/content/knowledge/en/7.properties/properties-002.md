# Standard Immutability and the First-Value-Wins Principle

## 1. What is a property in Ant?

Apache Ant uses properties to store configuration values for a build. A property has a name and a string value, for example:

```text
build.profile=development
app.version=1.4.0
output.dir=build/development
```

In a buildfile, properties are referenced using the `${property.name}` syntax:

```xml
<project name="sample" default="show-config">
    <property name="build.profile" value="development"/>
    <property name="app.version" value="1.4.0"/>

    <target name="show-config">
        <echo message="Profile: ${build.profile}"/>
        <echo message="Version: ${app.version}"/>
    </target>
</project>
```

When running `ant show-config`, Ant replaces property expressions with the values that have been set. Properties are commonly used to specify profiles, artifact versions, output directories, tool paths, test options, or environment information.

The important distinction of Ant properties is that **a standard property can only be assigned a value once within its scope**. Once that name has a value, subsequent assignments using standard property mechanisms will not change the old value.

This rule is commonly known as *first value wins*.

## 2. The first-value-wins principle

Consider this example:

```xml
<project name="property-demo" default="show">
    <property name="build.profile" value="development"/>
    <property name="build.profile" value="production"/>

    <target name="show">
        <echo message="Profile: ${build.profile}"/>
    </target>
</project>
```

The output is:

```text
Profile: development
```

The first `<property>` task set `build.profile` to `development`. The second task encounters the same property name and therefore cannot overwrite the existing value. Ant does not report an error simply because the second assignment is ignored.

This rule applies to standard properties set through mechanisms such as:

- `<property name="..." value="..."/>`.
- `<property file="..."/>` or `<property url="..."/>`.
- Loading properties from resources or the environment using the `property` task.
- Properties provided by Ant from the Java environment and Ant metadata.

If one source has already set a property name, a source processed later cannot change that value through a standard property assignment.

### "Set first" means first in execution time

Do not interpret this rule as simply whichever line appears earlier in the XML file. What matters is **the first successful assignment during Ant's build execution**.

Project-level configuration elements are processed when Ant reads the buildfile. Tasks inside a target only run when that target is executed. Therefore, a property placed at the project level can already exist before any target begins.

Example:

```xml
<project name="property-order" default="release">
    <property name="release.channel" value="development"/>

    <target name="release">
        <property name="release.channel" value="production"/>
        <echo message="Channel: ${release.channel}"/>
    </target>
</project>
```

When running the `release` target, the project-level property was already set while reading the buildfile. The task inside the target cannot change it to `production`. The output remains `development`.

## 3. Target order and `depends` relationships

When properties are set inside targets, the target execution order determines which target sets the value first.

Example:

```xml
<project name="property-order" default="release">
    <target name="defaults">
        <property name="artifact.suffix" value="-dev"/>
        <echo message="Defaults target: ${artifact.suffix}"/>
    </target>

    <target name="release" depends="defaults">
        <property name="artifact.suffix" value="-release"/>
        <echo message="Release target: ${artifact.suffix}"/>
    </target>
</project>
```

When running `ant release`:

1. Ant executes the `defaults` target because `release` depends on it.
2. `defaults` sets `artifact.suffix` to `-dev`.
3. Ant proceeds to the `release` target.
4. The property task in `release` cannot change the existing value.
5. Both echo lines display `-dev`.

Output:

```text
Defaults target: -dev
Release target: -dev
```

If you want `release` to have its own configuration, do not try to overwrite the same property. Design properties with distinct purposes:

```xml
<project name="property-order" default="release">
    <target name="defaults">
        <property name="development.suffix" value="-dev"/>
    </target>

    <target name="release">
        <property name="release.suffix" value="-release"/>
        <echo message="Development: ${development.suffix}"/>
        <echo message="Release: ${release.suffix}"/>
    </target>
</project>
```

The result is that both values coexist, each with a clear meaning and scope of use.

For independent targets, declare a `depends` relationship when one target needs a value set by another target. Do not rely on the coincidental order of targets in the file to produce a configuration that the actual build does not guarantee.

## 4. Default properties and externally passed properties

Immutability allows Ant to combine default configurations with configurations provided by the person running the build.

### Default values in the buildfile

```xml
<project name="sample" default="show">
    <property name="build.profile" value="local"/>
    <property name="output.dir" location="build/${build.profile}"/>

    <target name="show">
        <echo message="Profile: ${build.profile}"/>
        <echo message="Output: ${output.dir}"/>
    </target>
</project>
```

When no configuration is passed, Ant uses `local` and the `build/local` directory. This is how default values are declared so that the build can run right away in a development environment.

### Overriding defaults with `-D`

The caller can pass a user property on the command line:

```bash
ant -Dbuild.profile=ci show
```

The `build.profile` property is already provided before the buildfile sets its default value. Consequently, the `<property>` task in the file cannot replace it with `local`.

Output:

```text
Profile: ci
Output: build/ci
```

This is an intentionally supported default-override mechanism. The caller chooses the value before the build starts; tasks in the build use that value.

User properties from the command line have higher precedence than standard properties set in the buildfile. A `<property>` task cannot modify this user property.

### Combining a property file with default values

You can load a configuration file first, and then declare default values:

```xml
<project name="sample" default="show">
    <property file="config/build.properties"/>
    <property name="build.profile" value="local"/>
    <property name="output.dir" location="build/${build.profile}"/>

    <target name="show">
        <echo message="Profile: ${build.profile}"/>
        <echo message="Output: ${output.dir}"/>
    </target>
</project>
```

If `config/build.properties` contains:

```properties
build.profile=ci
output.dir=build/ci
```

then the two values in the file are retained. If the file does not declare `build.profile`, the subsequent property task sets the default value `local`.

Reversing the order produces a different result:

```xml
<project name="sample" default="show">
    <property name="build.profile" value="local"/>
    <property file="config/build.properties"/>

    <target name="show">
        <echo message="Profile: ${build.profile}"/>
    </target>
</project>
```

In this case, `build.profile` was already set to `local` before the file was loaded. Even if the file declares `build.profile=ci`, the value `local` is retained.

Therefore, when using a property file as a configuration source that can override defaults, load the file before the tasks that declare default values.

## 5. Properties are interpolated at assignment time

Properties in Ant are not dynamically bound variables. When a value is constructed from another property, the expression is substituted according to the values available at the moment that property is set.

Example:

```xml
<project name="property-expansion" default="show">
    <property name="build.profile" value="development"/>
    <property name="output.dir" value="build/${build.profile}"/>
    <property name="build.profile" value="production"/>

    <target name="show">
        <echo message="Profile: ${build.profile}"/>
        <echo message="Output: ${output.dir}"/>
    </target>
</project>
```

Output:

```text
Profile: development
Output: build/development
```

Two things happen:

- The second assignment of `build.profile` is ignored, so the profile remains `development`.
- `output.dir` was constructed from `build.profile` at the time the profile was `development`. This value is not a formula re-evaluated whenever the profile changes.

This also explains why passing only one new input property does not automatically update every derived property that was already set earlier.

For example, if the configuration file already set both `build.profile` and `output.dir`, passing `-Dbuild.profile=release` does not automatically recalculate `output.dir`. If you want the path to follow the profile, have the property file provide only the profile and let the buildfile compute the default path, or pass the desired path directly.

## 6. Common property sources and how they interact

Ant can receive properties from multiple sources. The key is determining which source set a property name before another source attempts to set it again.

| Source | Usage | Characteristics |
|---|---|---|
| Command line | `ant -Dname=value target` | Creates a user property; takes precedence over default values in the buildfile |
| Property file | `<property file="config.properties"/>` or `-propertyfile` | Loads a set of properties; existing values are not replaced |
| Buildfile | `<property name="name" value="value"/>` | Commonly used to declare defaults |
| System properties | Provided by the JVM to Ant | Available in the Java environment of the Ant process |
| Environment | `<property environment="env"/>` | Loads environment variables with a specified prefix, e.g., `env.PATH` |

A combined example:

```xml
<project name="sample" default="show">
    <property environment="env"/>
    <property file="config/build.properties"/>
    <property name="build.profile" value="local"/>
    <property name="build.owner" value="unknown"/>

    <target name="show">
        <echo message="Profile: ${build.profile}"/>
        <echo message="Owner: ${build.owner}"/>
        <echo message="PATH: ${env.PATH}"/>
        <echo message="Java: ${java.version}"/>
    </target>
</project>
```

In this example:

- Environment variables are loaded into properties prefixed with `env.`.
- The configuration file is loaded before default values.
- `build.profile` and `build.owner` are only set if they do not already have values from an earlier source.
- `java.version` is a system property provided by the JVM and exposed by Ant to the build.

Do not infer a single universal precedence order across all sources solely from this table. For each property name, examine which source set it and what kind of property was created. In particular, user properties on the command line have higher precedence than default values set by the buildfile.

## 7. Why did Ant choose immutability?

Immutability makes build behavior predictable. Once a configuration has been determined, subsequent tasks can use the same value without worrying about another target silently changing it.

The main benefits include:

- **Consistency:** multiple targets reading the same property receive the same value during a build run.
- **Traceability:** when inspecting logs or configuration, you can locate the source that set the first value.
- **Reduced accidental order dependence:** one target cannot inadvertently alter shared configuration set by another target.
- **Support for defaults:** the buildfile can provide defaults without overwriting configuration passed from outside.
- **Reproducibility:** the same set of input properties will produce the same configuration for the tasks using them, provided other inputs are also stable.

In return, the build author must design the configuration flow upfront. If a value needs to change across phases, use distinct names for each phase or split into separate build invocations with different inputs.

## 8. How to handle cases where a value genuinely needs to vary

If the build needs different values across phases, choose an appropriate representation instead of trying to overwrite a standard property.

### Use distinct property names

```xml
<project name="sample" default="show">
    <property name="compile.output.dir" value="build/classes"/>
    <property name="package.output.dir" value="build/package"/>
    <property name="release.output.dir" value="build/release"/>

    <target name="show">
        <echo message="Compile: ${compile.output.dir}"/>
        <echo message="Package: ${package.output.dir}"/>
        <echo message="Release: ${release.output.dir}"/>
    </target>
</project>
```

Each property describes a different value, so overwriting is unnecessary.

### Use input configuration per run

If you need to run the same build for multiple environments, pass different values when invoking Ant:

```bash
ant -Dbuild.profile=development package
ant -Dbuild.profile=staging package
ant -Dbuild.profile=production package
```

Each invocation is a separate build process with its own set of input properties. This is a simple way to separate configuration across environments.

### Use scoped mechanisms

Modern versions of Ant support local properties through the `<local>` task. This mechanism limits a property's visibility to a target or an execution block, which is useful when a macro or target is invoked multiple times with its own data.

Local scope should not be confused with an arbitrarily mutable variable. You still need to design when the property is set and where it is read. If you truly need a reassignable variable, you must use a specialized task or extension; for example, Ant-Contrib's `<var>` is not part of Ant core and must be installed separately. Only use mutable variables when the problem genuinely requires changing state within a single run.

## 9. Common errors

### Setting a property a second time, but the value does not change

This is standard behavior. Find the first assignment of the property name, including the command line, property files, project-level configuration, and target dependencies that ran earlier.

### A later target cannot change a value set by an earlier target

Check `depends` relationships and execution order. If two targets need two different values, use two property names or separate configurations per run.

### The configuration file fails to override the default value

The buildfile may have set the property before loading the file. Load the property file before the task declaring the default, and verify that the property names match exactly.

### A derived property still keeps the old path

The derived value was interpolated at the time it was set. Resetting the input property does not cause the derived value to be recomputed. Arrange the configuration loading order properly, or pass the final value explicitly.

### Confusing Ant properties with JVM system properties

`ant -Dname=value` is an Ant option that creates a user property for the build. `-Dname=value` in `ANT_OPTS` is a JVM option that creates a system property for the process running Ant. Both can appear in the set of properties read by the build, but they are handled at different layers.

### Mismatched property names

Property names are compared as exact strings. `build.profile`, `Build.profile`, and `build_profile` are different names. Use a consistent naming convention and check spelling carefully when referencing properties.

## 10. Design principles

- Declare default values at the project level or in a dedicated configuration target.
- Load property files before default values if you want the files to supply configuration.
- Use `-Dname=value` for values that need to be chosen per run.
- Use `depends` to explicitly express which target must set a property before another target uses it.
- Do not rely on a `<property>` task being able to overwrite an existing property.
- Avoid creating derived properties before input properties have been fully loaded.
- Use separate names for values belonging to different phases or purposes.
- When configuration needs to vary across environments, prefer multiple property files or multiple Ant invocations with separate input sets.
- Only use mutable extensions when changing state is truly needed and the team understands the impact of those extensions.

Property immutability is a foundational rule in how Ant manages configuration: the first successful assignment determines the value seen by subsequent tasks. Once you understand property loading order, target execution order, and interpolation timing, you can build configurations with clear defaults, allow intentional external overrides, and prevent unexpected changes during a build.
