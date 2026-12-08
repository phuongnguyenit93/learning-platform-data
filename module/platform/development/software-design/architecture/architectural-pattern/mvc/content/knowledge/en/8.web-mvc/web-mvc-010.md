# Distinguishing Internal Forward and Browser Redirect

In a web MVC application, after receiving a request, the Controller needs to decide how to return the result to the browser. It can render a View directly, forward the request to another internal resource (forward), or instruct the browser to send a new request to another URL (redirect). Both forward and redirect can lead to another page, but they differ in where navigation happens, the request lifecycle, the browser's URL, and how data is passed.

Understanding both mechanisms properly prevents unintended form resubmissions, avoids losing data between requests, and helps choose the right flow for a Spring MVC application.

## 1. Three Ways a Controller Can Return a Result

After processing a request, a Controller usually chooses one of three approaches:

1. **Render a View:** return a template name so Spring MVC renders HTML within the current request.
2. **Forward:** the server transfers the current request to another internal path.
3. **Redirect:** the server returns a redirect response; the browser sends a new request to the specified URL.

For example, when a user views an order:

- The Controller can return the View `orders/detail` to render directly.
- The Controller can forward to an internal endpoint specialized in preparing or rendering a report.
- The Controller can redirect the browser to `/orders/42` after successfully creating an order.

Returning a regular template name should not be treated as a forward. In Spring MVC, `return "orders/detail"` is normally used by `ViewResolver` to locate a template; `return "forward:/internal/orders/detail"` explicitly requests internal dispatch via that path.

## 2. What Is a Forward?

Forward is a server-side transfer mechanism. The Servlet container uses `RequestDispatcher.forward()` to hand off processing of the current request to another internal resource within the same web application. The browser receives no new navigation directive and does not send a second request.

~~~mermaid
sequenceDiagram
    actor Browser as Browser
    participant Server as Server / Servlet container
    participant A as Controller A
    participant B as Internal resource B
    Browser->>Server: Request /reports/42/preview
    Server->>A: Process request
    A->>A: Prepare data
    A->>Server: forward to /internal/report-preview
    Server->>B: Forward same request
    B-->>Server: Response content
    Server-->>Browser: Final HTTP response
~~~

Key characteristics:

- Forwarding occurs inside the server, creating no new HTTP round trip from the browser.
- The current request and response objects continue to be used.
- The HTTP method of the current request is preserved when the target resource continues processing.
- Request attributes already set can be read by the target resource.
- The URL in the browser's address bar remains the original URL.
- The forward target must be an internal resource the application can dispatch to; never use forward to navigate to an external website.
- Forwarding must occur before the response is committed. If the response has already sent body content or unchangeable headers, forwarding can fail.

Forwarding is useful when a request must transition to another internal endpoint or resource within the same processing cycle. It does not require the user to reload the page.

### 2.1. Forward Using the Servlet API

Standard servlet example:

~~~java
import jakarta.servlet.RequestDispatcher;
import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;

@WebServlet("/reports/preview")
public class ReportPreviewServlet extends HttpServlet {
    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response
    ) throws ServletException, IOException {
        request.setAttribute("reportTitle", "Revenue Report");

        RequestDispatcher dispatcher =
                request.getRequestDispatcher("/WEB-INF/views/report-preview.jsp");
        dispatcher.forward(request, response);
    }
}
~~~

The servlet sets `reportTitle` as a request attribute and forwards to a JSP. The JSP can read that attribute within the same request. The `WEB-INF` directory is commonly used to hold templates that browsers cannot access directly by URL.

### 2.2. Forward in Spring MVC

Spring MVC supports the `forward:` prefix in View names:

~~~java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.stereotype.Controller;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestAttribute;
import org.springframework.ui.Model;

@Controller
public class ReportController {
    private final ReportService reportService;

    public ReportController(ReportService reportService) {
        this.reportService = reportService;
    }

    @GetMapping("/reports/{id}/preview")
    public String preview(
            @PathVariable long id,
            HttpServletRequest request
    ) {
        request.setAttribute("report", reportService.findReport(id));
        return "forward:/internal/report-preview";
    }

    @GetMapping("/internal/report-preview")
    public String renderPreview(
            @RequestAttribute("report") Report report,
            Model model
    ) {
        model.addAttribute("report", report);
        return "reports/preview";
    }
}
~~~

Here, Spring creates an internal forward to `/internal/report-preview`. The `report` request attribute remains on the request and is read by the target handler via `@RequestAttribute`. `Report` and `ReportService` are application data types/services that must be defined. Internal endpoints must be designed carefully to avoid forwarding back to the original endpoint or creating forward loops.

In standard Spring MVC applications, if the goal is simply to render a template with prepared data, return the View name directly:

~~~java
@GetMapping("/reports/{id}")
public String detail(@PathVariable long id, Model model) {
    model.addAttribute("report", reportService.findReport(id));
    return "reports/detail";
}
~~~

This snippet renders `reports/detail` via `ViewResolver`; it does not ask the servlet container to forward to another internal URL. Only use `forward:` when you need to transfer the request to another internal path.

## 3. What Is a Redirect?

Redirect is a browser-side navigation mechanism. The server returns an HTTP response with a redirect status code and a `Location` header. The browser reads the URL from that header and sends a new request.

~~~mermaid
sequenceDiagram
    actor Browser as Browser
    participant Server as Server
    participant A as Controller handling POST
    participant B as Target endpoint
    Browser->>Server: POST /orders
    Server->>A: Handle order creation
    A->>Server: Redirect with Location: /orders/42
    Server-->>Browser: 303 See Other + Location
    Browser->>Server: GET /orders/42
    Server->>B: Handle new request
    B-->>Server: Order detail page
    Server-->>Browser: HTML
~~~

Characteristics:

- Redirect requires the browser to perform a new HTTP request.
- The URL in the address bar changes to the target URL after the browser follows the redirect.
- The new request's method and payload depend on the redirect status code and client behavior.
- Request attributes from the old request do not automatically exist in the new request.
- A redirect can point to an internal URL or an external URL, depending on policy and how the application constructs URLs.

Redirect is appropriate when finishing an operation and navigating the browser to another page, especially after submitting a form that creates or updates data.

## 4. How Do Forward and Redirect Differ?

| Criterion | Forward | Redirect |
|---|---|---|
| Where navigation occurs | Server side | Browser side |
| Number of HTTP requests from browser | One initial request | At least one new request after redirect response |
| Request object | Continues using the current request | Creates a new request |
| Request attributes | Readable by target resource | Not automatically carried over to new request |
| URL in browser | Keeps original URL | Changes to target URL |
| Navigate to another website | No | Possible |
| Network cost | No extra navigation request | Adds an HTTP round trip |
| Common use cases | Internal processing handoff | Post-action navigation, PRG |

For example, when a user submits `POST /orders`:

- If the Controller forwards to another endpoint, the browser stays at `/orders` and the request remains the original `POST`. When the user refreshes, the browser may ask whether to resubmit the form.
- If the Controller redirects to `/orders/42`, the browser performs a new request, typically `GET` when using `303 See Other`. Refreshing the detail page reloads the `GET` instead of resending the creation `POST`.

## 5. HTTP Status Codes for Redirects

Redirects do not always behave identically. The status code determines how the client handles the subsequent request.

| Code | Meaning | Common Method Behavior |
|---:|---|---|
| 301 Moved Permanently | Resource moved permanently | Clients may convert POST to GET; suited for permanent URL routing per policy |
| 302 Found | Temporary redirect | Historical browser behavior often converts POST to GET, though semantics are weaker than 303 |
| 303 See Other | View result at another URI | Next request uses GET (or HEAD if initial request was HEAD) |
| 307 Temporary Redirect | Temporary redirect, preserve method | Client preserves method and body of initial request |
| 308 Permanent Redirect | Permanent redirect, preserve method | Client preserves method and body of initial request |

For the Post/Redirect/Get flow after creating or updating data, `303 See Other` clearly expresses that the browser should execute a `GET` to view the result. `307` and `308` preserve the method, which can cause a `POST` to be resent to the target URL; only use them when that behavior is intentional.

`301` and `308` signify permanent redirects and can be cached by clients or intermediaries. Never use them for temporary navigation after submitting a form.

## 6. Post/Redirect/Get (PRG)

PRG is a three-step form-handling pattern:

1. **POST:** the browser sends form data to create or update.
2. **Redirect:** the server confirms processing and returns a redirect to a result URL.
3. **GET:** the browser sends a new request to read and display the result.

~~~mermaid
flowchart TD
    A[User submits form] --> B[POST /orders]
    B --> C[Controller validates and invokes use case]
    C --> D{Succeeded?}
    D -->|Yes| E[303 See Other]
    E --> F[GET /orders/42]
    F --> G[Render detail page]
    D -->|No| H[Re-render form with errors]
~~~

PRG helps prevent resubmitting a `POST` operation when the user refreshes the result page. It also produces a `GET` URL that can be reloaded, bookmarked, or shared according to access policies.

PRG does not guarantee that a business operation executes only once in every situation. Users can still double-click submit, send duplicate requests due to network retries, or call APIs directly. For critical operations such as payments or order creation, applications may need idempotency keys, state checks, and uniqueness constraints at the business or persistence layer.

### 6.1. Spring MVC Example Using PRG

~~~java
import org.springframework.stereotype.Controller;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.servlet.mvc.support.RedirectAttributes;
import org.springframework.http.HttpStatus;
import org.springframework.ui.Model;
import org.springframework.web.servlet.view.RedirectView;

@Controller
public class OrderController {
    private final OrderService orderService;

    public OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @PostMapping("/orders")
    public RedirectView create(RedirectAttributes redirectAttributes) {
        long orderId = orderService.createOrder();

        redirectAttributes.addFlashAttribute(
                "notice", "Order created successfully"
        );

        RedirectView redirect =
                new RedirectView("/orders/" + orderId, true);
        redirect.setStatusCode(HttpStatus.SEE_OTHER);
        return redirect;
    }

    @GetMapping("/orders/{id}")
    public String detail(@PathVariable long id, Model model) {
        model.addAttribute("order", orderService.findOrder(id));
        return "orders/detail";
    }
}
~~~

This example illustrates the redirect portion; in a real application, `create` receives a DTO from a form or request body, validates input, and invokes the order creation use case. `RedirectView` is configured with `303 See Other` so the browser issues a `GET` to the detail page. `RedirectAttributes` passes a flash notice to the next request.

When explicit status specification is not required, Spring MVC also supports the shorthand:

~~~java
return "redirect:/orders/" + orderId;
~~~

The `redirect:` prefix tells Spring to create a redirect view. The default status code depends on configuration and the redirect view type; if the contract strictly requires `303`, set the status explicitly as shown above.

## 7. Passing Data Across Forward and Redirect

Data needed by the target View must be passed using a mechanism aligned with the request lifecycle.

### 7.1. Request Attributes During Forward

Forward continues using the current request, so the target resource can read request attributes:

~~~java
request.setAttribute("report", report);
request.getRequestDispatcher("/internal/report-preview")
       .forward(request, response);
~~~

This is appropriate for passing data within a single internal execution. Data does not persist after the response completes.

### 7.2. Query Parameters or Path Variables During Redirect

Redirect creates a new request, so routing data must be represented in the URL:

~~~java
return "redirect:/orders/" + orderId;
~~~

The order ID becomes part of the target URL. The Controller in the subsequent `GET` reads the ID from the path and queries authoritative data. Never place passwords, tokens, sensitive personal data, or internal data in the query string, as URLs can appear in browser history, logs, analytics, or `Referer` headers.

In Spring MVC, `RedirectAttributes.addAttribute()` can append attributes to the URL as path/query parameters when constructing the redirect view:

~~~java
redirectAttributes.addAttribute("page", 2);
return "redirect:/orders";
~~~

The browser can be redirected to a URL like `/orders?page=2`. Only use this for non-sensitive data appropriate to expose in the URL.

### 7.3. Flash Attributes for One-Time Notices

Flash attributes store temporary data so the next request after a redirect can read it. Spring MVC typically uses the session to hold the flash map and removes the data once consumed.

~~~java
redirectAttributes.addFlashAttribute(
        "notice", "Profile updated successfully"
);
return "redirect:/profile";
~~~

The View on the subsequent `GET` request can display `notice`. Flash attributes fit short messages like "Saved successfully" or errors that must appear immediately after a redirect. Never use flash attributes as a substitute for business data stores or to store long-lived information.

### 7.4. Session for Longer-Lived State

If data must persist across multiple requests, a session or appropriate storage can be used. Control lifetime, size, access permissions, and cleanup. Avoid storing large entities or sensitive data in session just to skip re-querying.

## 8. Handling Validation and Form Errors

Not every `POST` should redirect. When form data is invalid, applications typically re-render the form directly in the current response to preserve validation errors and values just entered by the user.

~~~java
import jakarta.validation.Valid;
import org.springframework.validation.BindingResult;
import org.springframework.web.bind.annotation.ModelAttribute;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.servlet.mvc.support.RedirectAttributes;

@PostMapping("/profile")
public String updateProfile(
        @Valid @ModelAttribute("form") ProfileForm form,
        BindingResult errors,
        RedirectAttributes redirectAttributes
) {
    if (errors.hasErrors()) {
        return "profile/edit";
    }

    profileService.update(form);
    redirectAttributes.addFlashAttribute("notice", "Profile updated");
    return "redirect:/profile";
}
~~~

In this example, binding and validation errors return the `profile/edit` template to display errors in place. When the update succeeds, the Controller redirects to the profile page. This rule lets users fix invalid fields without retyping the entire form.

This snippet shows a handler inside a Controller that already has `profileService`; `ProfileForm` is an application form DTO.

If an error occurs in the business layer after structural validation passes, the application should map that error to a field error or appropriate notice. You can re-render the form with the error if the current request holds input to preserve, or redirect with a flash error when the UX requires PRG. Never pass internal details or stack traces to the user.

## 9. Choosing Forward, Redirect, or Direct Render

| Need | Usually Appropriate Choice | Reason |
|---|---|---|
| Display a template with prepared data | Direct View render | No need to dispatch to another URL |
| Transfer request to an internal resource within the same execution | Forward | Preserves current request and request attributes |
| After a successful POST, take user to result page | Redirect (usually 303) | Creates a new GET, applying PRG |
| Navigate to an external URL | Redirect | Browser must access external target |
| Redisplay form with validation errors | Direct View render | Preserves binding result and form inputs |
| Point an old URL to a canonical new URL | Redirect with appropriate status | Browser URL needs to update |

Start with this question: does the browser need to know the new URL?

- If no, and the request needs continued internal processing, consider forward.
- If yes, redirect is the appropriate mechanism.
- If you simply need to render a chosen template, returning a normal View is sufficient.

## 10. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using forward after successful POST and then refreshing | Browser may resubmit POST | Use PRG and redirect to GET |
| Assuming forward changes the browser URL | User still sees the original URL | Use redirect if the URL needs to change |
| Expecting request attributes to survive a redirect | Data is missing in the new request | Use URL parameters, flash attributes, or session appropriately |
| Putting sensitive data in query string | Data can leak into history or logs | Pass only IDs or non-sensitive data; load data from server |
| Unintentionally redirecting POST with 307/308 | Client may resend POST and body to target URL | Use 303 for PRG flows |
| Forward loops between endpoints | Request never finishes or dispatch fails | Design clear targets and test paths |
| Redirecting to arbitrary client-supplied URLs | Open redirect risk | Allow only internal targets or a trusted URL allowlist |
| Redirecting on validation error without saving inputs | User has to retype the form | Render form directly or persist flash data intentionally |
| Treating redirect as absolute duplicate protection | Duplicate requests can still happen | Use idempotency and business checks when needed |

### 10.1. Preventing Open Redirects

If an application accepts a parameter like `returnUrl` and redirects directly to that value, attackers can send links that send users to phishing websites. Always validate target URLs:

- Prefer accepting only internal relative paths.
- If external domains are required, use an explicit domain allowlist.
- Normalize the URL before validating; avoid naive string-prefix checks.
- Never treat client-supplied `Host` headers or URLs as trusted targets without validation.

## 11. Testing Forward and Redirect

Tests should verify both HTTP behavior and that data crosses the right boundary.

1. **Direct render:** handler returns the right View name and required model attributes.
2. **Forward:** request dispatches to the internal target, browser URL is not instructed to change, and request attributes remain readable.
3. **Redirect:** response has the expected 3xx status code and `Location` header pointing to the right URL.
4. **Method after redirect:** PRG flow uses `GET` after `POST`; never accidentally preserves `POST` with `307`/`308`.
5. **Flash attributes:** notice appears on the target request and does not linger longer than expected.
6. **Validation:** errors return the form with required data without invoking the success use case.
7. **Refresh:** reloading the result page does not re-execute the completed `POST` action.
8. **Open redirect:** URLs outside the allowlist are rejected or normalized to an internal target.

With Spring MVC, `MockMvc` can assert `forward:/...` view names, `redirectedUrl(...)`, status codes, headers, and flash attributes. Integration tests inside a servlet container can verify actual dispatch behavior when needed.

## 12. Checklist Before Choosing a Navigation Mechanism

- Does the Controller need to render a template now, dispatch internally, or navigate the browser?
- Does the URL in the address bar need to change?
- Does the current request need to be preserved?
- Are request attributes sufficient to pass data to an internal target?
- If redirecting, which data belongs in the URL and which should use flash/session?
- Does the redirect status code preserve or change the HTTP method as intended?
- Does a successful `POST` use PRG to prevent form resubmission on refresh?
- Do validation errors preserve data entered by the user?
- Is the redirect target validated to prevent open redirects?
- Do tests verify status, `Location`, request method, and target data?

Forward and redirect solve two different navigation needs. Forward passes processing internally on the server using the current request; redirect asks the browser to issue a new request to the target URL. When only rendering a template is needed, the Controller should return the View directly. Choosing the right mechanism keeps request flows clear, passes data in the right lifecycle, and handles `POST` operations more safely.
