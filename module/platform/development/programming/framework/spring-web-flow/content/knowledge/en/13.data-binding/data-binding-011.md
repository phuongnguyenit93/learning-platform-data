# Testing mapping contracts independently of the UI

In the **Data Binding** chapter, user forms submit HTTP parameters so Spring Web Flow binds them into the flow's model. With **SPRING_WEB_FLOW**, the mapping contract specifies accepted property names, target data types, conversion rules, validation, and which events are allowed to advance the journey. Testing this contract catches regressions whenever a model or flow definition changes, even before building JSPs, HTML, or running a browser.

We will use a profile editing screen to verify that valid data binds properly, invalid data is blocked, and sensitive fields outside the allowed list cannot be overwritten from a request.

## 1. What does a mapping contract include?

Think of data binding as an agreement between the request and the model. That agreement has at least five parts:

1. **Parameter names:** a request sending `displayName` binds to the `displayName` property.
2. **Allowed property list:** the binder specifies which properties may accept data from the request.
3. **Data types and conversion:** e.g., the string `"32"` converts to `Integer`; unconvertible strings must produce a binding error.
4. **Validation rules:** converted values must still satisfy business constraints, such as age falling within an allowed range.
5. **Flow outcome:** only when binding and validation succeed may the `save` event advance the flow to the next state.

These parts do not depend on how the UI is rendered. JSP, Thymeleaf, or any other client can submit the same parameter names and events. Thus you can test the contract using mock requests and a flow execution without rendering views.

## 2. Declaring the binder as an allowlist

Suppose `ProfileForm` has three properties: `displayName`, `age`, and `role`. On the edit screen, users may only change display name and age. `role` is a sensitive system-managed property and must never be accepted from the form.

The flow definition explicitly declares the two bindable properties:

```xml
<var name="profile" class="com.example.profile.ProfileForm" />

<view-state id="editProfile" model="profile">
    <binder>
        <binding property="displayName" />
        <binding property="age" />
    </binder>

    <transition on="save" to="review">
        <evaluate expression="profileProbe.capture(profile)" />
    </transition>
</view-state>

<view-state id="review" />
```

When `<binder>` is present, `<binding>` elements enumerate the properties permitted to receive data. A request might include an extra `role` parameter, yet that parameter is not part of this view state's mapping contract. Never rely on hiding fields in the UI to protect data; clients can craft requests with any parameters.

The `profileProbe.capture(profile)` expression is an observation point registered in the test environment. It runs only after binding and validation allow the `save` transition to proceed, letting tests inspect the model without parsing view output.

## 3. Model and validation under test

The model needs JavaBean getters/setters for bindable properties. Example:

```java
package com.example.profile;

import org.springframework.binding.message.MessageBuilder;
import org.springframework.binding.validation.ValidationContext;

public class ProfileForm {
    private String displayName;
    private Integer age;
    private String role = "USER";

    public void validateEditProfile(ValidationContext context) {
        if (displayName == null || displayName.trim().isEmpty()) {
            context.getMessageContext().addMessage(new MessageBuilder()
                    .error()
                    .source("displayName")
                    .defaultText("Display name must not be blank.")
                    .build());
        }

        if (age == null || age < 1 || age > 120) {
            context.getMessageContext().addMessage(new MessageBuilder()
                    .error()
                    .source("age")
                    .defaultText("Age must be between 1 and 120.")
                    .build());
        }
    }

    public String getDisplayName() { return displayName; }
    public void setDisplayName(String displayName) { this.displayName = displayName; }
    public Integer getAge() { return age; }
    public void setAge(Integer age) { this.age = age; }
    public String getRole() { return role; }
    public void setRole(String role) { this.role = role; }
}
```

Web Flow looks up validation methods by convention: `validate` plus the PascalCase state name. For state `editProfile`, the method is `validateEditProfile`. The message `source` must match the property name so views can display errors next to the right field.

Two error cases must be distinguished:

- **Binding/conversion error:** `age` has type `Integer`, yet the request sends `age=thirty`. The value cannot be converted, so binding fails.
- **Validation error:** the request sends `age=0`. The string converts cleanly to an integer, yet the value breaks a business rule.

In both cases, the `save` transition must not run and the flow stays on `editProfile`. Tests should verify both the cause and this outcome, rather than merely asserting that some error message appeared.

## 4. Testing a flow without a UI

Spring Web Flow provides test support with `AbstractXmlFlowExecutionTests` and `MockExternalContext`. Tests create a flow execution, submit events with simulated request parameters, and assert states and model results—with no JSP, browser, or click automation required.

The example below assumes the flow XML resides at `src/test/resources/flows/profile/profile-flow.xml` and the project includes the matching Spring Web Flow test-support module on the test classpath:

```java
import org.springframework.webflow.engine.builder.FlowBuilderContext;
import org.springframework.webflow.execution.FlowExecution;
import org.springframework.webflow.test.MockExternalContext;
import org.springframework.webflow.test.execution.AbstractXmlFlowExecutionTests;
import org.springframework.webflow.test.execution.FlowDefinitionResource;
import org.springframework.webflow.test.execution.FlowDefinitionResourceFactory;

public class ProfileFlowContractTests extends AbstractXmlFlowExecutionTests {

    private final ProfileProbe profileProbe = new ProfileProbe();

    @Override
    protected FlowDefinitionResource getResource(
            FlowDefinitionResourceFactory resourceFactory) {
        return resourceFactory.createFileResource(
                "src/test/resources/flows/profile/profile-flow.xml");
    }

    @Override
    protected void configureFlowBuilderContext(FlowBuilderContext builderContext) {
        builderContext.registerBean("profileProbe", profileProbe);
    }

    public void testAllowedPropertiesAreBoundAndRoleIsIgnored() {
        FlowExecution execution = getFlowExecution();
        execution.start(new MockExternalContext());

        MockExternalContext request = new MockExternalContext();
        request.setEventId("save");
        request.putRequestParameter("displayName", "Nguyen An");
        request.putRequestParameter("age", "32");
        request.putRequestParameter("role", "ADMIN");
        execution.resume(request);

        assertCurrentStateEquals("review", execution);
        assertEquals("Nguyen An", profileProbe.getDisplayName());
        assertEquals(Integer.valueOf(32), profileProbe.getAge());
        assertEquals("USER", profileProbe.getRole());
    }

    public void testConversionErrorKeepsFlowOnEditState() {
        FlowExecution execution = getFlowExecution();
        execution.start(new MockExternalContext());

        MockExternalContext request = new MockExternalContext();
        request.setEventId("save");
        request.putRequestParameter("displayName", "Nguyen An");
        request.putRequestParameter("age", "thirty");
        execution.resume(request);

        assertCurrentStateEquals("editProfile", execution);
        assertNull(profileProbe.getDisplayName());
    }

    public void testValidationErrorKeepsFlowOnEditState() {
        FlowExecution execution = getFlowExecution();
        execution.start(new MockExternalContext());

        MockExternalContext request = new MockExternalContext();
        request.setEventId("save");
        request.putRequestParameter("displayName", "Nguyen An");
        request.putRequestParameter("age", "0");
        execution.resume(request);

        assertCurrentStateEquals("editProfile", execution);
        assertNull(profileProbe.getDisplayName());
    }
}
```

`ProfileProbe` is simply an observer bean used in tests:

```java
public class ProfileProbe {
    private String displayName;
    private Integer age;
    private String role;

    public void capture(ProfileForm profile) {
        displayName = profile.getDisplayName();
        age = profile.getAge();
        role = profile.getRole();
    }

    public String getDisplayName() { return displayName; }
    public Integer getAge() { return age; }
    public String getRole() { return role; }
}
```

In the first test, the request intentionally injects `role=ADMIN`. After the flow transitions to `review`, the probe still observes `role=USER`, proving that properties outside the binder are not overwritten. The remaining two tests confirm that invalid data cannot advance past the edit state. If using a newer JUnit or a Web Flow version with different test APIs, keep the same test cases and adapt the base class/helpers to your version.

## 5. Contract test matrix

Organize tests by input scenarios and expected outcomes:

| Case | Sample request | Expected outcome |
|---|---|---|
| Valid data | `displayName=An`, `age=32`, event `save` | Model receives properly typed values; flow moves to `review`. |
| Wrong data type | `age=thirty` | Binding error; flow stays on `editProfile`. |
| Business rule violation | `age=0` | Validation error; flow stays on `editProfile`. |
| Missing required property | Omit `displayName` | Validation reports error; does not advance to `review`. |
| Unlisted property sent | `role=ADMIN` | `role` retains its system-assigned value. |
| Undeclared event sent | Event other than `save` | Flow does not execute `save` transition; check event error per flow config. |

For properties with special formats such as dates, currencies, or identifiers, add test cases for their converters. For example, if the contract accepts ISO `yyyy-MM-dd` dates, test a valid date, a malformed string, and a business-invalid date. Do not unit-test the converter in isolation only; at least one flow execution test should confirm the converter is actually wired into the state's binding configuration.

## 6. Testing inputs/outputs and composite types

Mapping contracts are not limited to simple scalars. Models may contain nested properties or collections. For example, an address form might submit `address.city` and `address.postalCode`. In that case:

- Property paths must match the object structure with proper getters/setters.
- The binder should allow only the nested paths that genuinely need updates.
- Test both when child objects already exist and when they are initially uninitialized, matching how your model constructs objects.
- For collections, test size limits and missing or non-contiguous indices.

If a flow receives data from a subflow, test input and output mapping separately: the parent passes the right input values; the subflow returns the right outcome; outputs update only the properties permitted by the parent. This keeps inter-flow contracts clear without depending on any flow's UI.

Never bind sensitive properties directly, such as `role`, `accountStatus`, `ownerId`, or `approved`. Set those values from services or from the server-side authenticated context. A binder is a helpful input-restriction layer, not a substitute for business-layer authorization.

## 7. Separating contract tests from UI tests

These two test suites answer different questions:

| Mapping contract tests | UI tests |
|---|---|
| Which request parameters are accepted? | Does the form display the right labels and inputs? |
| Which properties are allowed to change? | Does the submit button send the right event? |
| Which Java types are strings converted into? | Do errors appear in the right place and read clearly? |
| Does validation block the transition? | Can users fix inputs and resubmit conveniently? |
| Does the flow reach the expected state? | Are layout, accessibility, and responsive behavior right? |

Contract tests should run fast, reliably, and independently of browser drivers, CSS, or template engines. UI tests remain necessary to verify that the real form uses the right parameter names and events. Both test layers complement each other: contract tests protect mapping logic, while UI tests protect user experience.

## 8. When the contract changes

Renaming a property, changing a type, or updating the binder list can affect every client submitting requests to the flow. Before making changes:

1. Identify current parameter names and every client using them.
2. Update the binder, model, converters, and validation in sync.
3. Run contract tests for valid data, invalid data, and unlisted properties.
4. Update forms or clients to submit the new parameter names.
5. If backward compatibility is required, support old mappings during a controlled transition window before removing them.

Never rename a model property merely to change a display label. Labels are UI copy; property names are part of the data contract. Keeping these two concepts separate minimizes the impact of UI edits on flows.

## 9. Practice

Create a profile editing flow with three properties—`displayName`, `age`, and `role`—where only the first two are bindable from requests.

1. Declare `ProfileForm` and state `editProfile` with a binder listing only `displayName` and `age`.
2. Write `validateEditProfile` to check that name is non-blank and age is between 1 and 120.
3. Add a `save` transition to `review` and a test probe to observe the model after binding.
4. Write a test submitting valid data and assert the flow moves to `review` with properly typed Java values.
5. Submit `age=thirty` and `age=0` in two separate tests; assert both remain on `editProfile`.
6. Also submit `role=ADMIN`; assert `role` remains `USER`.
7. Rename a property on the model without updating the binder, observe the contract test fail, then update the binder and client together.

You have completed this exercise when you can prove the mapping contract using mock requests, distinguish binding errors from validation errors, verify the property allowlist, and assert state transitions without building any UI.
