# Serving Static Resources and Context-Relative Paths

A Spring Web Flow application typically renders multiple views across a web journey: entering data, reviewing, confirming, and completing. These views need CSS, JavaScript, images, fonts, and occasionally public downloads. Assets that do not require per-request business processing are called **static resources**. Spring MVC can map URLs to directories containing those assets so the browser loads them directly.

A common issue arises when an application is deployed under different context paths across development, testing, and production. For instance, the app might run at **/** locally yet at **/booking-portal** on a server. If a view hardcodes URLs starting with **/resources/...**, the browser requests assets from the domain root and drops the context path. As a result, flow pages appear without CSS, JavaScript, or images.

For reliable integration, configure where Spring MVC locates resources, pick URL mappings that do not collide with flows, and generate URLs in views relative to the application context. Also keep servlet mappings in mind because context path and servlet path are two separate parts of a URL.

## 1. Static Resources and URL Structure

Static resources typically include:

- CSS for styling views.
- JavaScript for browser-side interactivity.
- Images, icons, and fonts.
- Public downloads that do not need per-request business logic.

Suppose an application has this layout:

~~~text
src/main/webapp/
└── resources/
    ├── css/
    │   └── booking.css
    ├── js/
    │   └── booking.js
    └── images/
        └── logo.svg
~~~

And JSP views live under:

~~~text
src/main/webapp/WEB-INF/views/booking/
├── enterDetails.jsp
└── review.jsp
~~~

If Spring MVC maps URLs matching **/resources/*** to the **/resources/** directory, then **/resources/css/booking.css** resolves to **resources/css/booking.css** in the web application.

A full URL can contain these parts:

~~~text
https://example.com/booking-portal/resources/css/booking.css
                     |               |
                     |               +-- path handled by MVC mapping
                     +-- context path
~~~

In this example:

- **/booking-portal** is the context path, the root path of the web application inside the servlet container.
- **/resources/css/booking.css** is the path after the context path processed by the servlet and Spring MVC mappings.

If **DispatcherServlet** is mapped under a prefix such as **/mvc/***, the URL also includes the servlet mapping segment:

~~~text
https://example.com/booking-portal/mvc/resources/css/booking.css
                     |               |   |
                     |               |   +-- handler path
                     |               +-- servlet mapping path
                     +-- context path
~~~

Therefore, do not confuse the context path with the servlet mapping path. Later JSP examples assume **DispatcherServlet** is mapped at root **/**. If your project uses a dedicated prefix, include that prefix according to your servlet container and application URL structure.

## 2. Configuring Resource Handlers in XML

Spring MVC provides the **mvc** namespace to map URLs to static resources. In an application context with the Spring MVC namespace enabled, declare:

~~~xml
<mvc:resources mapping="/resources/**"
               location="/resources/"
               cache-period="3600"/>
~~~

Meaning:

- **mapping="/resources/**"** specifies the URL pattern handled by the resource handler.
- **location="/resources/"** specifies the resource directory inside the web application.
- **cache-period="3600"** lets browsers cache assets for 3,600 seconds. This value is illustrative; real lifetimes should match your asset release strategy.

If resources are packaged on the classpath, you can declare additional locations:

~~~xml
<mvc:resources mapping="/assets/**"
               location="classpath:/static/,classpath:/public/"/>
~~~

Then **/assets/css/site.css** is searched across the declared classpath locations per the resource handler's rules. Check the directory structure inside the packaged artifact to ensure resources actually exist at those paths.

**<mvc:resources>** registers a resource handler in Spring MVC. It does not create a controller per file and does not place assets into flow scope. Flows still govern states and transitions; the resource handler serves requests for static content.

## 3. Configuring Resource Handlers in Java

In applications using Java configuration, register resources with **WebMvcConfigurer**:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.web.servlet.config.annotation.ResourceHandlerRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

@Configuration
public class WebMvcConfiguration implements WebMvcConfigurer {

    @Override
    public void addResourceHandlers(ResourceHandlerRegistry registry) {
        registry.addResourceHandler("/resources/**")
                .addResourceLocations("/resources/", "classpath:/static/")
                .setCachePeriod(3600);
    }
}
~~~

This configuration registers the same URL mapping and lookup locations as the XML example. If your project already has a **WebMvcConfigurer** class, add the configuration there or organize multiple configs per your Spring context conventions; avoid creating duplicate mappings for the same URL pattern.

In newer Spring versions, caching can be configured via **CacheControl** instead of a duration in seconds. Choose the API matching your project's Spring Framework version. Whether using XML or Java, the rule stays the same: mappings must be clear, locations must be accurate, and cache policies must align with how files are released.

## 4. Choosing Where to Store Resources

For web applications packaged as a WAR, common directories include:

| Location | Example location | When appropriate |
|---|---|---|
| Web application root | **/resources/** | Assets live in **src/main/webapp/resources** and are packaged into the WAR. |
| Classpath | **classpath:/static/** | Assets live in classpath folders such as **src/main/resources/static**. |
| Shared classpath | **classpath:/public/** or an app-specific folder | Assets are provided by a shared module or library. |

Choosing a consistent layout helps developers find files and avoids duplicating assets across folders. For traditional WAR projects, **src/main/webapp/resources** is straightforward. For resources packaged inside JARs or shared modules, classpath locations fit better.

Never place protected JSP views inside a public static resource directory. Views belong under **WEB-INF** so browsers cannot request them directly via URL; Spring MVC or Spring Web Flow selects views and renders them server-side.

## 5. Building Context-Aware URLs in JSP

Avoid hardcoding:

~~~jsp
<link rel="stylesheet" href="/resources/css/booking.css">
<script src="/resources/js/booking.js"></script>
<img src="/resources/images/logo.svg" alt="Logo">
~~~

A leading **/** tells the browser to start at the domain root. When the application sits at **/booking-portal**, the browser still requests **/resources/...** instead of **/booking-portal/resources/...**.

In JSP, JSTL **c:url** builds URLs prefixed with the context path:

~~~jsp
<%@ taglib prefix="c" uri="http://java.sun.com/jsp/jstl/core" %>

<link rel="stylesheet"
      href="<c:url value='/resources/css/booking.css'/>">

<script defer
        src="<c:url value='/resources/js/booking.js'/>"></script>

<img src="<c:url value='/resources/images/logo.svg'/>"
     alt="Logo">
~~~

If the context path is **/booking-portal**, **c:url** generates paths under that context. If deployed at the root context, the context path portion is empty and the URL remains valid.

With the Spring tag library, you can also use **spring:url** directly:

~~~jsp
<%@ taglib prefix="spring" uri="http://www.springframework.org/tags" %>

<link rel="stylesheet"
      href="<spring:url value='/resources/css/booking.css'/>">
~~~

These tags help views adapt whenever the context path changes. If your application uses a servlet mapping prefix instead of root mapping, make sure generated URLs also include that prefix per the servlet deployment layout.

## 6. Building Context-Aware URLs in Thymeleaf

If views use Thymeleaf, the URL expression syntax **@{...}** automatically prepends the context path:

~~~html
<link rel="stylesheet" th:href="@{/resources/css/booking.css}">
<script defer th:src="@{/resources/js/booking.js}"></script>
<img th:src="@{/resources/images/logo.svg}" alt="Logo">
~~~

When the application runs under context **/booking-portal**, Thymeleaf generates URLs beneath that context. The same applies to links pointing to Spring MVC endpoints:

~~~html
<a th:href="@{/booking/help}">Booking Guide</a>
~~~

For JSP, use **c:url** or **spring:url**; for Thymeleaf, use **@{...}**. Avoid concatenating context paths manually in multiple places, which easily introduces extra or missing **/** characters and makes code environment-dependent.

## 7. Relative Paths Inside view-states

Spring Web Flow view-states often render at a URL containing the flow ID or continuation parameters. If a view writes a relative path like:

~~~html
<link rel="stylesheet" href="resources/css/booking.css">
~~~

the browser resolves that URL against the page's current URL. When the page sits under a nested path or a flow execution URL, relative paths can point to unintended locations.

Always generate URLs from the application's context-aware root using tags or template expressions:

~~~jsp
<link rel="stylesheet"
      href="<c:url value='/resources/css/booking.css'/>">
~~~

For internal links inside a flow, distinguish:

- Static resource URLs such as CSS, JS, and images are served by resource handlers.
- Flow URLs such as **/booking** are matched by **FlowHandlerMapping** and forwarded by **FlowHandlerAdapter** to **FlowExecutor**.
- Controller URLs such as **/booking/help** are mapped by Spring MVC handler mappings to their controllers.

Never place static resources under a URL pattern reserved for flows if doing so causes CSS or image requests to be intercepted by a flow handler. Use distinct prefixes, such as **/resources/** for assets and **/booking/** for flows.

## 8. Coordinating Resource Handlers with Spring Web Flow

A Spring MVC application integrated with Spring Web Flow usually has several **HandlerMappings**: mappings for flows, mappings for controllers, and mappings for resources. These mappings need non-overlapping URL patterns and proper ordering.

Example URL split:

| URL pattern | Handling component |
|---|---|
| **/resources/** | Spring MVC resource handler |
| **/booking/** | **FlowHandlerMapping** |
| **/account/** | Application controllers or handler mappings |

When a URL matches no mapping, Spring MVC may return 404 or fall back to the default servlet depending on configuration. Never rely on arbitrary bean ordering. Check the **order** of **FlowHandlerMapping** and other **HandlerMappings** to guarantee asset requests are never hijacked by flow handlers or catch-all controllers.

If **DispatcherServlet** is mapped to **/**, asset requests pass through Spring MVC and resource handlers serve them. If the servlet is mapped to an extension pattern like **\*.do**, **/resources/** requests may bypass **DispatcherServlet** altogether; in that case, configure the servlet container or default servlet properly. Spring MVC provides **<mvc:default-servlet-handler/>** to forward unhandled requests to the container's default servlet when configured appropriately.

Do not add a default servlet handler mechanically. Review your deployment setup, servlet mappings, and each URL's purpose before enabling fallback. If mappings already serve assets via **<mvc:resources>** or **ResourceHandlerRegistry**, fallback is generally unnecessary for those URLs.

## 9. Paths Inside CSS and JavaScript

Paths declared inside CSS are resolved by the browser relative to the CSS file's URL, not the HTML page's URL. For example:

~~~css
/* File /resources/css/booking.css */
.brand {
    background-image: url("../images/logo.svg");
}
~~~

With the structure:

~~~text
/resources/
├── css/booking.css
└── images/logo.svg
~~~

the path **../images/logo.svg** resolves properly from the stylesheet's location. This is a reliable way to preserve directory relationships between CSS and images.

Avoid writing paths starting with **/resources/...** inside CSS if the application might run under a non-root context path. Leading **/** paths still point to the domain root. Prefer relative paths among grouped assets or a build step that prefixes URLs per environment.

JavaScript must also be careful when calling endpoints. If a script needs to call an application endpoint, render the URL from the view into a data attribute:

~~~jsp
<div id="booking-page"
     data-availability-url="<c:url value='/booking/availability'/>"></div>
~~~

JavaScript reads the context-aware URL:

~~~javascript
const page = document.getElementById("booking-page");
const availabilityUrl = page.dataset.availabilityUrl;

fetch(availabilityUrl)
    .then(response => {
        if (!response.ok) {
            throw new Error("Unable to check room availability");
        }
        return response.json();
    })
    .then(data => {
        // Update UI with results
    });
~~~

Never construct endpoint URLs by concatenating domain strings or assuming the context path is always empty. Also handle network errors and HTTP status codes on the client; static assets loading cleanly does not guarantee business endpoints are available.

## 10. Caching, Versioning, and Resource Security

Static resources are commonly cached to reduce load times. However, if you change CSS or JavaScript contents while keeping the exact same URL, browsers may keep serving stale copies until the cache expires.

Management strategies:

- Use fingerprinted or versioned filenames, such as **booking.a81c2f.css**.
- When content changes, publish a new URL so browsers fetch the fresh file.
- Use long cache lifetimes for fingerprinted URLs.
- Use shorter cache lifetimes for fixed URLs that change frequently.
- Never cache personal data or permission-dependent content as public static resources.

**cache-period** in XML or **setCachePeriod(...)** in Java illustrates configuring cache duration. In production systems, also evaluate Cache-Control headers, build fingerprinting pipelines, and CDN policies if used.

Security practices:

- Publicly expose only genuine static assets.
- Never put config files, logs, backups, secret keys, or internal docs inside folders mapped by a resource handler.
- Keep JSP views and server templates in non-directly-accessible locations like **WEB-INF**.
- Configure Spring Security to allow access to required public assets while still protecting business endpoints and private resources.
- Never use user-supplied filenames or paths to construct filesystem paths directly.

## 11. Common Issues and Fixes

### CSS or JavaScript Returns 404 Under a Non-Root Context

Inspect URLs in the HTML. If a URL starts with **/resources/...**, it probably ignores the context path. Use **c:url**, **spring:url**, or Thymeleaf **@{...}** to produce context-aware URLs.

### Page Works at Root but Breaks Under a Context Path

Check every link, form action, script fetch call, and image path. Do not fix only `<link>` tags; URLs inside JavaScript and CSS might also assume root deployment.

### Resources Intercepted by Flow Handler

Check URL patterns and **HandlerMapping** ordering. Separate asset prefixes from flow prefixes and confirm the resource handler receives matching requests.

### Resources Not Handled by Spring MVC

Inspect **DispatcherServlet** mapping. If the servlet only handles **\*.do** or another prefix, asset requests may bypass that servlet. Configure the default servlet or adjust mappings to fit the architecture.

### File Exists in IDE but Missing in WAR or JAR

Check source directories and packaged artifact contents. Assets in **src/main/webapp** and **src/main/resources** follow different packaging rules; resource locations must match where files actually land.

### Browser Keeps Using Stale Files

Check cache headers and asset URLs. If files change without changing URLs, introduce fingerprinting or versioning so URLs change with content.

### Resources Return 403

Inspect Spring Security, servlet container permissions, and URL security rules. Permit only designated public resource prefixes; never weaken security across the entire application.

## 12. Post-Configuration Verification Procedure

After declaring resource handlers and updating views, verify in order:

1. Start the application context and confirm MVC config, flow mappings, and resource handlers initialize cleanly.
2. Request an asset URL directly under the root context and verify its content, content type, and HTTP status.
3. Deploy the application under a non-root context path, such as **/booking-portal**.
4. Open each `view-state` of the flow and verify CSS, JavaScript, images, and fonts load properly.
5. Submit forms and verify flow URLs still route cleanly through **FlowHandlerMapping**.
6. Verify controller endpoints and JavaScript requests also include the right context path.
7. Confirm asset URLs are not captured by flow handlers and flow URLs are not captured by resource handlers.
8. Check cache headers after modifying a file and verify fingerprinting/versioning behaves as expected.
9. Request non-existent assets and unauthorized paths to verify appropriate 404/403 responses.

Use your browser's Network tab to inspect request URLs, statuses, content types, redirects, and cache headers. When CSS returns 200 yet styling looks wrong, inspect file contents, image paths inside CSS, and JavaScript console errors.

## 13. Key Takeaways

Spring MVC provides resource handlers to map URLs to web or classpath asset directories. Configuration can use **<mvc:resources>** in XML or **ResourceHandlerRegistry** in Java. Spring Web Flow views share the application's URL mechanism, so paths must account for the context path and servlet mapping.

In JSPs, use **c:url** or **spring:url**; in Thymeleaf, use **@{...}**. Separate asset prefixes from flow prefixes, verify handler mapping order, and ensure **DispatcherServlet** routes requests accurately. Combining cache versioning, clean packaging paths, and security rules ensures static resources work reliably across every deployment environment.
