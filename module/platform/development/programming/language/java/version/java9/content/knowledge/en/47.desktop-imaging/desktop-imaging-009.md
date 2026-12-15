# Java 9+: `@BeanProperty`, `@JavaBean`, and `@SwingContainer` for UI Metadata

## 1. Why Do Desktop UIs Need JavaBeans Metadata?

A UI component library may be used inside a *GUI builder*, property inspector, or configuration tool. Such tools need to know: what a class/component represents, which property should appear first, which properties belong in advanced/expert mode, which values are required, and—if a component accepts children—where child components should be added.

**JavaBeans Introspection** is Java's standard mechanism allowing tools to inspect a class via method naming conventions like `getTitle()`, `setTitle(...)`, `isEnabled()`, event pairs like `add...Listener`/`remove...Listener`, and `BeanInfo` metadata objects. Since **Java 9 (JEP 256)**, Java provides three annotations for attaching metadata directly to class and method source code so `Introspector` can generate `BeanInfo` automatically:

- `@JavaBean` — describes the **whole bean**: class description and default property/event set.
- `@BeanProperty` — describes **a single property** via its getter or setter: priority, bound flag, description, suggested values, etc.
- `@SwingContainer` — describes a **Swing component as a container in design tools**, including whether it accepts child components and which method returns the child-holding container.

**Current scope:** all three annotations remain present in the **`java.desktop`** module of current Java SE, working on JDK 17+ and newer JDKs. They provide metadata for JavaBeans/Swing and `BeanInfo` consumers; **they do not turn annotations into an automatic UI generator, auto-validator, or auto-repaint engine**. Use them when your project actually involves a GUI builder, property editor, component library, or runtime introspection.

## 2. What Do the Three Annotations Do and How Do They Differ?

| Annotation | Package | Where is it placed? | Typical metadata |
|---|---|---|---|
| `@JavaBean` | `java.beans` | **Class/interface type** — `@Target(TYPE)` | `description`, `defaultProperty`, `defaultEventSet` |
| `@BeanProperty` | `java.beans` | **Method** — `@Target(METHOD)`, usually getter | `description`, `bound`, `expert`, `hidden`, `preferred`, `required`, `visualUpdate`, `enumerationValues` |
| `@SwingContainer` | `javax.swing` | **Class/type** — `@Target(TYPE)` | `value` (should it be treated as a container?), `delegate` (getter name for the child-accepting container) |

All three carry **`@Retention(RUNTIME)`**, enabling runtime inspection via JavaBeans introspection. `@JavaBean` and `@BeanProperty` also carry `@Documented`. No external library is needed: the APIs live in the JDK (`java.desktop` module).

The annotations are processed when `Introspector` **automatically analyzes** a bean. Per the Javadoc, if a class has a **custom `BeanInfo`** that bypasses automatic introspection, these annotations are ignored on that path. Always check actual `Introspector.getBeanInfo(...)` output if a library already ships a dedicated `SomeComponentBeanInfo`.

## 3. `@JavaBean` — Class-Level Metadata

Declaration:

~~~java
import java.beans.JavaBean;

@JavaBean(
    description = "Notification bar with label and content area",
    defaultProperty = "caption"
)
public class NoticePanel {
    // Illustrative declaration only; full example in section 7.
}
~~~

Three elements of `@JavaBean`:

| Element | Default | Meaning |
|---|---|---|
| `description` | `""` | Short description of the bean, surfaced via `BeanDescriptor.getShortDescription()`. |
| `defaultProperty` | `""` | **Property name** prioritized by GUI builders when editing. `Introspector` resolves this name to `BeanInfo.getDefaultPropertyIndex()` in `PropertyDescriptor[]`. |
| `defaultEventSet` | `""` | Default **event set name**, resolved to `BeanInfo.getDefaultEventIndex()` in `EventSetDescriptor[]`. |

For example, if a bean defines `getCaption()` and `setCaption(String)`, the property name is **`caption`**, not `getCaption`. Hence `defaultProperty = "caption"` matches.

For `defaultEventSet`, the name must match an event set **actually recognized by `Introspector`**. If no property or event matches the declared name, the Javadoc allows `Introspector` to compute the default index according to its current state; tools consuming metadata should always **check whether the index is valid** before indexing (typically `-1` means no default). Never assume the annotation generates properties or events on its own.

**`@JavaBean` is not mandatory on every JavaBean.** A class following `getX`/`setX` conventions is still discovered by `Introspector` without the annotation. The annotation simply enriches display and design-time metadata.

## 4. `@BeanProperty` — Per-Property Metadata

JavaBeans treats conventional getter/setter methods as a *property*. Placing `@BeanProperty` on a **method** supplies extra metadata when `Introspector` builds `PropertyDescriptor`:

~~~java
import java.beans.BeanProperty;

@BeanProperty(
    description = "Text displayed in the header",
    preferred = true,
    bound = true,
    required = true,
    visualUpdate = true
)
public String getCaption() {
    return caption;
}
~~~

You can place the annotation on the setter as well. **When both the getter and setter of the same property carry `@BeanProperty`, the annotation on the getter takes precedence and overrides the setter's annotation** per the Javadoc. Therefore, placing it on the getter is standard practice to avoid conflicting metadata.

### 4.1. Elements of `@BeanProperty`

| Element | Default | Effect on metadata |
|---|---|---|
| `description` | `""` | Short description on `PropertyDescriptor`; read via `getShortDescription()`. |
| `bound` | `true` | Marks the property as **bound** if the bean has a `propertyChange` event set; read via `PropertyDescriptor.isBound()`. |
| `expert` | `false` | Intended for advanced mode in property editors; read via `isExpert()`. |
| `hidden` | `false` | Marks the property as not intended for normal user display; read via `isHidden()`. |
| `preferred` | `false` | Marks an important property for prioritized display; read via `isPreferred()`. |
| `required` | `false` | Hints that the property is required; stored under feature attribute `"required"`; read via `getValue("required")`. |
| `visualUpdate` | `false` | Metadata indicating to tools that changing this property affects visual rendering; read via `getValue("visualUpdate")`. |
| `enumerationValues` | empty array | Names of `public static` fields for tools to build selectable choice lists. |

**Two particularly important limitations:**

1. **`bound = true` does not automatically fire `PropertyChangeEvent`.** The bean must support listeners and the setter must **explicitly fire the event** when the value changes. In Swing, `JComponent`/`Component` already provide `addPropertyChangeListener` and `firePropertyChange`; for POJOs, use `PropertyChangeSupport`.
2. **`required = true` does not check for `null` or block setters; `visualUpdate = true` does not call `repaint()`.** These are metadata hints that tools may choose to honor. To validate input or repaint the UI, write that logic in your setter/application.

### 4.2. `enumerationValues` for property editors

For values drawn from a finite set, you can list `public static` field names so BeanInfo populates the `"enumerationValues"` feature attribute:

~~~java
// Illustrative code inside a bean, not a standalone main program.
public static final int VIEW_LIST = 1;
public static final int VIEW_GRID = 2;

private int viewMode = VIEW_LIST;

@BeanProperty(
    description = "Content display mode",
    enumerationValues = {"VIEW_LIST", "VIEW_GRID"}
)
public int getViewMode() {
    return viewMode;
}

public void setViewMode(int viewMode) {
    this.viewMode = viewMode;
}
~~~

`PropertyDescriptor.getValue("enumerationValues")` holds data for pickers and code generators; in the JDK, entries are represented as triples of **display name, actual value, and Java code expression** for each option. A verified example with `VIEW_LIST=1` and `VIEW_GRID=2` yields an array formatted like:

~~~text
[VIEW_LIST, 1, VIEW_LIST, VIEW_GRID, 2, VIEW_GRID]
~~~

This is **tool metadata**, not a substitute for input validation inside `setViewMode`. To enforce valid values at runtime, validate inside the setter or use an appropriate type such as an enum.

## 5. `@SwingContainer` — Metadata for Swing GUI Builders

A subtle pitfall: many Swing components extend `java.awt.Container`, yet **not every one of them should allow GUI builders to drop child components directly into it**. For some components, the actual container accepting children is an inner sub-container.

`@SwingContainer` provides two elements:

| Element | Default | Meaning |
|---|---|---|
| `value` | `true` | `true` if the class should be treated as a container accepting Swing child components in a GUI builder; `false` if it should not be used as a container in design tools. |
| `delegate` | `""` | **Getter method name** on the bean returning the actual child-receiving container, e.g., `"getContentPane"`. Leave empty if there is no delegate. |

Example:

~~~java
import javax.swing.SwingContainer;

@SwingContainer(value = true, delegate = "getContentPane")
public class CustomPanel {
    // Illustrative declaration; full runnable example below.
}
~~~

This information is placed in `BeanDescriptor` as feature attributes:

~~~java
BeanInfo info = Introspector.getBeanInfo(CustomPanel.class);
Object isContainer = info.getBeanDescriptor().getValue("isContainer");
Object delegateName = info.getBeanDescriptor().getValue("containerDelegate");
~~~

With the annotation above, the corresponding values are `true` and `"getContentPane"`. `delegate` must be the name of a real getter method used by integrating tools that returns an appropriate `java.awt.Container`.

**Important:** `@SwingContainer` **does not redirect** `add(child)` calls at runtime, does not automatically add a child container to the Swing tree, and does not configure layouts. A GUI builder reads the metadata and decides where to place children. The Swing class still needs proper constructors, component hierarchy, and layout management.

For example, `@SwingContainer(false)` makes sense for a display-only composite component when you do not want a GUI builder suggesting adding child components to it. This is likewise a builder-display convention, not a restriction blocking Java code from calling inherited `add(...)` methods.

## 6. Which Descriptors Does `Introspector` Produce from Annotations?

`java.beans.Introspector.getBeanInfo(SomeBean.class)` inspects the bean and constructs a `BeanInfo`; applications/tools can read:

| API | Data |
|---|---|
| `beanInfo.getBeanDescriptor()` | Whole-bean metadata: description, feature attributes such as `isContainer` / `containerDelegate`. |
| `beanInfo.getPropertyDescriptors()` | Properties matching getter/setter conventions: type, read/write methods, `bound`, `preferred`, `hidden`, `required`, etc. |
| `beanInfo.getEventSetDescriptors()` | Event sets detected from JavaBeans listener conventions. |
| `beanInfo.getDefaultPropertyIndex()` | Index of the default property in the property descriptors array; may be absent. |
| `beanInfo.getDefaultEventIndex()` | Index of the default event set in the event descriptors array; may be absent. |

You will typically encounter two kinds of metadata access:

- **Direct properties** on `FeatureDescriptor`: `getName()`, `getShortDescription()`, `isExpert()`, `isHidden()`, `isPreferred()`.
- **Optional feature attributes**: `descriptor.getValue("required")`, `getValue("visualUpdate")`, or at bean level `getValue("isContainer")`, `getValue("containerDelegate")`. These attributes can return `null` if unset, so never cast blindly.

Processing diagram:

~~~text
class + public getters/setters + JavaBeans listener methods
             |
   @JavaBean / @BeanProperty / @SwingContainer
             |
      Introspector.getBeanInfo(Class)
             |
       +-----+------------------+
       |                        |
   BeanDescriptor       PropertyDescriptor[]
   - description        - name/type/getter/setter
   - isContainer        - description/bound/preferred
   - containerDelegate  - required/visualUpdate/...
             |
        GUI builder / property editor
             |
        Display metadata or suggest design-time actions
~~~

Do not treat the annotations as a *reflection API* replacing introspection: even though `@Retention(RUNTIME)` lets `Class.getAnnotation(...)` or `Method.getAnnotation(...)` read them directly, **the standard output for JavaBeans tools is `BeanInfo` and its descriptors**.

`Introspector` uses an internal cache. In special cases where an application modifies `BeanInfo` or reloads classes dynamically, you can call `Introspector.flushFromCaches(SomeBean.class)` or `flushCaches()` as needed; normally this is unnecessary for statically defined classes.

## 7. Standalone Java 17+ Example: All Three Annotations on a Swing Component

This example uses `JPanel` and runs even without a GUI window. It verifies that `Introspector` actually reads the annotations and observes `PropertyChangeEvent` emitted by the setter.

Create **`BeanMetadataDemo.java`**:

~~~java
import java.awt.BorderLayout;
import java.awt.Container;
import java.beans.BeanDescriptor;
import java.beans.BeanInfo;
import java.beans.BeanProperty;
import java.beans.Introspector;
import java.beans.JavaBean;
import java.beans.PropertyDescriptor;
import java.util.Arrays;
import javax.swing.JPanel;
import javax.swing.SwingContainer;

public class BeanMetadataDemo {
    @JavaBean(
            description = "Notice banner",
            defaultProperty = "caption")
    @SwingContainer(value = true, delegate = "getContentPane")
    public static class NoticePanel extends JPanel {
        private String caption = "Ready";
        private final JPanel contentPane = new JPanel();

        public NoticePanel() {
            super(new BorderLayout());
            add(contentPane, BorderLayout.CENTER);
        }

        // GUI builders can pick this actual container to add child components.
        public Container getContentPane() {
            return contentPane;
        }

        @BeanProperty(
                description = "Notice text",
                bound = true,
                preferred = true,
                required = true,
                visualUpdate = true)
        public String getCaption() {
            return caption;
        }

        public void setCaption(String value) {
            String old = caption;
            caption = value;
            // This is what actually fires the PropertyChangeEvent.
            firePropertyChange("caption", old, value);
            repaint(); // UI update performed by code, not by the annotation.
        }
    }

    public static void main(String[] args) throws Exception {
        BeanInfo info = Introspector.getBeanInfo(NoticePanel.class);
        BeanDescriptor bean = info.getBeanDescriptor();

        PropertyDescriptor caption = Arrays.stream(
                info.getPropertyDescriptors())
                .filter(p -> p.getName().equals("caption"))
                .findFirst()
                .orElseThrow();

        System.out.println("Bean: " + bean.getShortDescription());
        int index = info.getDefaultPropertyIndex();
        System.out.println("Default property: "
                + info.getPropertyDescriptors()[index].getName());
        System.out.println("Swing container: "
                + bean.getValue("isContainer"));
        System.out.println("Delegate: "
                + bean.getValue("containerDelegate"));
        System.out.println("Property: "
                + caption.getShortDescription());
        System.out.println("Bound: " + caption.isBound());
        System.out.println("Preferred: " + caption.isPreferred());
        System.out.println("Required: "
                + caption.getValue("required"));
        System.out.println("Visual update: "
                + caption.getValue("visualUpdate"));

        NoticePanel panel = new NoticePanel();
        panel.addPropertyChangeListener("caption",
                e -> System.out.println(
                        "Changed: " + e.getNewValue()));
        panel.setCaption("Updated");
    }
}
~~~

Run with Java 17+ (`java.desktop` is a standard JDK module):

~~~bash
javac BeanMetadataDemo.java
java BeanMetadataDemo
~~~

Stdout verified against **OpenJDK 24**:

~~~text
Bean: Notice banner
Default property: caption
Swing container: true
Delegate: getContentPane
Property: Notice text
Bound: true
Preferred: true
Required: true
Visual update: true
Changed: Updated
~~~

**Line-by-line explanation:**

1. `Bean: ...` and `Default property: caption` come from class-level `@JavaBean` metadata.
2. `Swing container: true` and `Delegate: getContentPane` come from `@SwingContainer`, stored on `BeanDescriptor`.
3. `Property: ...`, `Bound`, `Preferred`, `Required`, and `Visual update` come from `@BeanProperty` on the `getCaption()` getter.
4. `Changed: Updated` is **not generated by the annotation**: it comes from the `PropertyChangeEvent` listener invoked when the setter calls `firePropertyChange`.
5. The constructor actually adds `contentPane` to the `JPanel` to maintain a valid UI hierarchy. The delegate annotation only informs design tools which container should receive child components.

The example class uses ASCII strings in `description` and output so stdout compares cleanly across terminals. In real applications, localized Unicode descriptions can be used and displayed in Unicode-capable GUI builders.

If writing a modular Java application with `module-info.java`, declare:

~~~java
module demo.beans.gui {
    requires java.desktop;
}
~~~

No separate Maven/Gradle dependency is needed for these annotations.

## 8. Usage in Real Swing UIs

### 8.1. Property inspector

A design tool can iterate over properties like this:

~~~java
// Illustrative snippet, not a standalone program:
BeanInfo info = Introspector.getBeanInfo(NoticePanel.class);
for (PropertyDescriptor descriptor : info.getPropertyDescriptors()) {
    if (descriptor.isHidden()) {
        continue;
    }
    System.out.println(descriptor.getName()
            + " | " + descriptor.getShortDescription()
            + " | preferred=" + descriptor.isPreferred());
}
~~~

`isHidden()` is only a **hint** for tools. Do not use it to restrict access to sensitive data or hide a public API; Java code can still invoke public getters and setters normally.

### 8.2. GUI builder with a dedicated child container

Suppose you build a "card" component with a header and a body panel. A GUI builder can read `delegate = "getContentPane"` and add child components exclusively into the body panel per your design, which is far cleaner than dropping children directly onto the outer component.

A builder that ignores `@SwingContainer` will not automatically perform delegation. In that case, your component's API or documentation should tell developers how to add children, such as `panel.getContentPane().add(child)`.

### 8.3. When to use annotations vs. when they are unnecessary

| Need | Recommendation |
|---|---|
| Designing Swing components discovered via `Introspector` | Use `@JavaBean`/`@BeanProperty` for useful metadata; add `@SwingContainer` if builders need a target container. |
| Component library with many getters/setters and a custom property inspector | Use annotations alongside `BeanInfo` to guide ordering, descriptions, and value sets; verify `BeanInfo` is actually consumed by the tool. |
| Hand-coding a single Swing form | Annotations are unnecessary; write normal getters/setters, layouts, and event listeners. |
| Enforcing runtime business validation | Implement validation in setters/services or a validation layer; `required` does not validate at runtime. |
| Triggering redraws when data changes | Call `repaint()`/`revalidate()` appropriately on the EDT following Swing rules; `visualUpdate` does not trigger redraws. |
| Managing UI threads | Use the **Swing Event Dispatch Thread (EDT)** for UI updates; JavaBeans annotations do not replace threading rules. |

## 9. Common Mistakes and How to Fix Them

**Mistake 1: Wrong property name.** Writing `@JavaBean(defaultProperty = "getCaption")` instead of `"caption"` prevents the default property from matching. `Introspector` derives property names from `getCaption()`/`setCaption(...)` per JavaBeans naming conventions.

**Mistake 2: Placing `@BeanProperty` on a field.** The annotation has `@Target(METHOD)`, so it must go on a getter or setter. When both are annotated, the getter takes precedence.

**Mistake 3: Assuming `bound=true` fires events.** If the setter does not fire `PropertyChangeEvent` (or the bean lacks a `propertyChange` event set), listeners will not be notified. In Swing, use `firePropertyChange(...)`; in POJOs, use `PropertyChangeSupport` with listener registration methods.

**Mistake 4: Treating `required=true` like `@NotNull`.** It is a `"required"` feature attribute for UI builders/property editors, not a runtime constraint checked by Java. Rejecting invalid values must be coded explicitly.

**Mistake 5: Assuming `visualUpdate=true` calls `repaint()`.** Metadata never executes UI behavior. Update components on the EDT and call `repaint()`/`revalidate()` when needed; section 7 shows those two steps explicitly.

**Mistake 6: Expecting `@SwingContainer(value=true)` to redirect `add(child)` into `delegate`.** Incorrect. Metadata only guides tools on container selection; the object's own `add(...)` method behaves according to regular Java/Swing code.

**Mistake 7: Using a field name instead of a getter name in `delegate`.** The Javadoc requires the name of the **getter method** returning the container. In the example, specify `"getContentPane"`, not `"contentPane"`.

**Mistake 8: Having a custom `BeanInfo` and expecting annotations to override it.** If a custom `BeanInfo` suppresses automatic introspection, annotations are not evaluated on that branch. Inspect `Introspector.getBeanInfo(...)` output and keep a consistent metadata strategy.

**Mistake 9: Assuming every getter appears without naming conventions.** JavaBeans recognizes `getX()` (general getters), `isX()` (boolean), and `setX(...)` (setters) following property naming rules. Custom-named getters may not be recognized as standard properties.

**Mistake 10: Confusing metadata with security or API enforcement.** `hidden`/`expert`/`preferred` do not block method calls, `required` does not guarantee valid data, and `@SwingContainer` does not enforce Swing tree structure. Business and security rules must still be implemented in executable code.

## 10. Self-Check Questions

1. **How does `@JavaBean` differ from `@BeanProperty`?** — `@JavaBean` describes the class/bean; `@BeanProperty` describes a single property identified by a getter/setter method.
2. **Does `@SwingContainer(delegate="getContentPane")` automatically redirect `panel.add(child)` into `getContentPane()`?** — No. GUI builders can use the metadata to decide how to add children; runtime does not alter `add` behavior.
3. **Is `@BeanProperty(bound=true)` enough for listeners to receive notifications?** — No. The bean must support the `propertyChange` event set and the setter must explicitly fire the event.
4. **Does `required=true` reject empty strings automatically?** — No. It is metadata; validation must be written in code.
5. **How do you read the default property?** — Call `BeanInfo.getDefaultPropertyIndex()`, check that the index is valid, and access `getPropertyDescriptors()[index]`.
6. **How do you read the container delegate name?** — Call `Introspector.getBeanInfo(MyClass.class).getBeanDescriptor().getValue("containerDelegate")`.
7. **What if a getter and setter carry different `@BeanProperty` annotations?** — Per the Javadoc, the annotation on the getter takes precedence.
8. **Are these three annotations still used on current JDKs?** — Yes, in the `java.desktop` module; they remain useful whenever JavaBeans/Swing metadata is consumed by tools.

## Current References

- [Java SE 26 — `java.beans.JavaBean`](https://docs.oracle.com/en/java/javase/26/docs/api/java.desktop/java/beans/JavaBean.html): `description`, `defaultProperty`, `defaultEventSet`, and scope.
- [Java SE 26 — `java.beans.BeanProperty`](https://docs.oracle.com/en/java/javase/26/docs/api/java.desktop/java/beans/BeanProperty.html): property attributes and getter precedence rules.
- [Java SE 26 — `javax.swing.SwingContainer`](https://docs.oracle.com/en/java/javase/26/docs/api/java.desktop/javax/swing/SwingContainer.html): `value`, `delegate`, and `isContainer` metadata for Swing GUI builders.
- [Java SE 26 — `java.beans.Introspector`](https://docs.oracle.com/en/java/javase/26/docs/api/java.desktop/java/beans/Introspector.html): generating `BeanInfo` and cache management.
- [Java SE 26 — `java.beans.BeanInfo`](https://docs.oracle.com/en/java/javase/26/docs/api/java.desktop/java/beans/BeanInfo.html): bean/property/event descriptors and default indices.
- [Java SE 26 — `java.beans.PropertyDescriptor`](https://docs.oracle.com/en/java/javase/26/docs/api/java.desktop/java/beans/PropertyDescriptor.html): property methods, `isBound`, and metadata.
- [Java SE 26 — `java.beans.FeatureDescriptor`](https://docs.oracle.com/en/java/javase/26/docs/api/java.desktop/java/beans/FeatureDescriptor.html): `getShortDescription`, `isPreferred`, `getValue`.
- [OpenJDK JEP 256 — BeanInfo Annotations](https://openjdk.org/jeps/256): feature introduced in Java 9.

**Remember:** `@JavaBean` describes **the bean**, `@BeanProperty` describes **a property**, and `@SwingContainer` provides **container hints for Swing tools**. They populate metadata in `BeanInfo`; runtime behavior such as firing events, validating input, and repainting UI must still be implemented in Java code.
