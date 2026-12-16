# Preparing Browser, Driver, Viewport, and Device Configuration

Automated UI testing can only produce reliable results when the browser, driver, viewport dimensions, and device configuration are prepared consistently. The same web page can render differently between Chrome and Firefox, between desktop and mobile, or between a window with a wide viewport and one with a narrow viewport. A test that passes on a personal machine but fails in CI may stem from differences in browser version, fonts, timezone, locale, scale factor, headless mode, or profile data.

Preparing the UI test environment requires clearly defining **which browser is run, which driver controls it, where the version and binary are located, what the actual viewport is, which characteristics the simulated device has, and how the session is isolated**. This information must be recorded alongside the test run so that when a failure occurs, the team can reproduce the exact environment.

## 1. Components of a Browser Automation Environment

A browser automation session typically consists of the following components:

| Component | Role | Example |
| --- | --- | --- |
| Browser | Application that renders and runs the web page | Chrome, Firefox, Edge, Safari |
| Browser binary | Executable file of the browser | `chrome`, `firefox`, `msedge` |
| Driver | Component communicating between the automation client and the browser | ChromeDriver, GeckoDriver, EdgeDriver, SafariDriver |
| Automation client | Library controlling the browser from test code | Selenium WebDriver |
| Browser session | Working session created with specific capabilities | A Chrome session on Selenium Grid |
| Viewport | Visible web page content area | 1365 × 768 CSS pixels |
| Screen/device profile | Screen dimensions, scale factor, and device characteristics | Desktop, tablet, or mobile profile |
| Runtime configuration | Locale, timezone, proxy, certificate, download path, and timeout | `vi-VN`, `Asia/Ho_Chi_Minh` |

The browser and the driver are two distinct components. The browser executes the web page; the driver receives WebDriver commands and forwards them to the browser. The Selenium client sends commands to the driver or a remote endpoint. If the browser fails to start, the driver is incompatible, or session capabilities are rejected, the test can fail before opening the page.

```mermaid
flowchart LR
    A[Test code] --> B[Selenium WebDriver client]
    B --> C[Driver or Grid endpoint]
    C --> D[Browser process]
    D --> E[Web application]
    F[Browser options and capabilities] --> C
    G[Viewport and device profile] --> D
```

## 2. Selecting Browsers Based on Test Scope

Not every test needs to run on every browser. Select browsers based on the target user base, risk level, and the product's support matrix.

Example matrix:

| Test Group | Suggested Browser | Objective |
| --- | --- | --- |
| Primary smoke tests | Most widely supported desktop browser | Verify critical flows after each build |
| Cross-browser regression | Chrome, Firefox, Edge, or Safari per support matrix | Detect rendering and behavioral differences |
| Mobile web | Target mobile browser engine and version | Test responsiveness, touch, and navigation |
| Compatibility tests | Minimum supported and current browser versions | Detect defects caused by version differences |
| Accessibility/visual checks | Representative user browsers and viewports | Verify focus, semantics, and layout |

The browser list must derive from the product's support policy. There is no need to test browsers outside the support scope unless there is a specific compatibility objective. When modifying the browser matrix, document the rationale and which test groups run on each browser.

## 3. Managing Browser and Driver Versions

The browser and driver must be compatible. Upgrading the browser while keeping an old driver can prevent session creation or cause communication errors. Upgrading the driver when the browser binary is incompatible can also cause failures.

### Approaches to Driver Management

- **Selenium Manager:** Modern Selenium versions can automatically detect the browser and manage the matching driver in many environments.
- **Pre-installed driver:** The pipeline installs a version-locked driver in the image or tool cache.
- **Remote WebDriver/Grid:** The browser and driver run on a separate node; the test client only connects to the remote endpoint.
- **Immutable container image:** The browser, driver, and operating system are packaged in a versioned image.

Avoid simultaneously letting Selenium Manager download a driver and configuring a legacy driver path without knowing which mechanism takes precedence. Choose one explicit management approach and record the actual versions of the browser, driver, and Selenium client.

### Chrome and ChromeDriver

For Chrome, compatibility rules depend on the browser/driver distribution method and version. Modern Chrome for Testing builds provide corresponding version metadata for selecting ChromeDriver. Use Selenium Manager or pin versions following the official browser guidelines rather than applying an outdated major-version rule to all versions.

### Firefox and GeckoDriver

GeckoDriver communicates with Firefox via WebDriver. Check the GeckoDriver/Firefox and operating system compatibility matrix. If using Firefox ESR, pin the ESR version and corresponding driver so the CI environment does not change unexpectedly between runs.

### Edge and Safari

Edge uses EdgeDriver; the driver version must match the installed Edge version. Safari on macOS provides SafariDriver through Apple's system; Remote Automation must be enabled per environment instructions and Mac permissions. Safari cannot be run as a native desktop browser on Windows/Linux runners.

### Recording Versions in Reports

Each run should record at a minimum:

- Browser name and browser version.
- Browser binary path or image reference, if applicable.
- Driver name and driver version.
- Selenium client version.
- Operating system/image version.
- Local or remote execution, and Grid endpoint/node if permitted to log.

If tests fail after a browser upgrade, this information helps distinguish product regressions from environment changes.

## 4. Configuring Browsers with Selenium 4

In Selenium 4, use the browser-specific `Options` class to declare capabilities and browser-specific arguments. Example for Chrome:

```java
ChromeOptions options = new ChromeOptions();
options.addArguments("--headless=new");
options.addArguments("--window-size=1440,900");
options.setAcceptInsecureCerts(false);

WebDriver driver = new ChromeDriver(options);
```

Options must suit the browser version and environment. Some flags may change or be deprecated over time. Avoid copying batches of flags from an old configuration without understanding their impact.

Firefox example:

```java
FirefoxOptions options = new FirefoxOptions();
options.addArguments("-headless");
options.setAcceptInsecureCerts(false);

WebDriver driver = new FirefoxDriver(options);
```

Edge example:

```java
EdgeOptions options = new EdgeOptions();
options.addArguments("--headless=new");
options.addArguments("--window-size=1440,900");

WebDriver driver = new EdgeDriver(options);
```

When running on Grid, pass `Options` to `RemoteWebDriver` along with the Grid URL instead of instantiating a local driver. The Grid node must have the corresponding browser and accept the requested capabilities.

## 5. W3C WebDriver Capabilities

Capabilities describe the browser session the client wants to create. Common standard capabilities include:

| Capability | Meaning |
| --- | --- |
| `browserName` | Desired browser name |
| `browserVersion` | Browser version or infrastructure constraint |
| `platformName` | Platform on which the browser runs |
| `acceptInsecureCerts` | Whether to accept untrusted certificates in the session |
| `pageLoadStrategy` | When a navigation command is considered complete |
| `timeouts` | Implicit, page load, and script timeout limits |
| `proxy` | Proxy configuration per WebDriver capability |

Browser-specific options are passed through namespaced extension capabilities, such as `goog:chromeOptions` or `moz:firefoxOptions`. Do not set arbitrary capabilities without verifying driver/Grid support.

Timeout configuration example:

```java
driver.manage().timeouts()
    .pageLoadTimeout(Duration.ofSeconds(30));
driver.manage().timeouts()
    .scriptTimeout(Duration.ofSeconds(15));
driver.manage().timeouts()
    .implicitlyWait(Duration.ZERO);
```

Implicit wait, page load timeout, and script timeout control different types of waiting. Use explicit waits for specific UI conditions; avoid setting a large implicit wait alongside multiple explicit waits because total wait times become unpredictable.

## 6. Distinguishing Screen Size, Window Size, and Viewport

These three concepts are frequently confused:

- **Screen size:** The physical or logical screen dimensions of the device.
- **Window size:** The dimensions of the browser window, which may include the title bar and borders depending on the operating system.
- **Viewport size:** The dimensions of the web page content area used by CSS layout.

When testing responsiveness, the viewport is usually the most important metric. Setting the browser window width to 1440 pixels does not guarantee the content viewport is exactly 1440 pixels wide because of browser chrome and OS decorations.

In Selenium, window size can be set using:

```java
driver.manage().window().setSize(new Dimension(1440, 900));
```

Then read the viewport dimensions from JavaScript:

```java
JavascriptExecutor js = (JavascriptExecutor) driver;
Long width = (Long) js.executeScript("return window.innerWidth");
Long height = (Long) js.executeScript("return window.innerHeight");
```

If a test needs to verify CSS breakpoints, record `window.innerWidth` and `window.innerHeight` rather than relying solely on the requested window size.

### CSS Pixels and Device Pixels

CSS layout typically uses CSS pixels. A physical screen may have multiple device pixels per CSS pixel, depending on the device pixel ratio (DPR). For example, a DPR of 2 means one CSS pixel corresponds to two device pixels in each dimension under a standard scaling model. Screenshots may have pixel dimensions different from the CSS viewport.

To investigate visual mismatches, record:

- `window.innerWidth` and `window.innerHeight`.
- `window.devicePixelRatio`.
- Screen width/height if relevant.
- Browser zoom and OS display scaling.
- Screenshot pixel dimensions.

Do not compare screenshots solely by image file dimensions while ignoring the CSS viewport and DPR.

## 7. Standardizing Viewports for Responsive Testing

Viewports should be chosen based on the product's actual breakpoints and layouts. A representative set of profiles can be defined:

| Profile | Reference Viewport (CSS px) | Objective |
| --- | ---: | --- |
| Small mobile | 360 × 800 | Content on narrow screens |
| Large mobile | 390 × 844 | Common mobile devices |
| Tablet portrait | 768 × 1024 | Portrait tablet layout |
| Tablet landscape | 1024 × 768 | Landscape tablet layout |
| Desktop | 1365 × 768 | Common desktop/laptop screens |
| Large desktop | 1440 × 900 or larger | Wide layouts and multi-column content |

These dimensions are reference profiles, not mandatory standards. Choose sizes close to CSS breakpoints and real user devices. If a breakpoint is 768px, test just below, right at, and just above the breakpoint to detect incorrect `min-width`/`max-width` conditions.

Breakpoint test example:

```java
int[] widths = {767, 768, 769};

for (int width : widths) {
    driver.manage().window().setSize(new Dimension(width, 900));
    // Wait for layout to stabilize, then verify menu and content columns.
}
```

In practice, use parameterized tests or create a dedicated browser session per profile to avoid resizing while animations/layouts are still settling.

## 8. Mobile Emulation and Real Devices

Mobile emulation helps quickly verify responsive layouts, touch emulation, user agents, and certain device characteristics. However, it is not equivalent to a real device.

Factors that may need simulation:

- Viewport width/height.
- Device pixel ratio.
- User agent.
- Touch capability.
- Orientation.
- Locale and timezone.
- Geolocation and permissions.
- Network throttling, if supported by the tool.

With Chrome, Selenium can configure mobile emulation via Chrome options in supported versions:

```java
Map<String, Object> deviceMetrics = new HashMap<>();
deviceMetrics.put("width", 390);
deviceMetrics.put("height", 844);
deviceMetrics.put("pixelRatio", 3.0);

Map<String, Object> mobileEmulation = new HashMap<>();
mobileEmulation.put("deviceMetrics", deviceMetrics);
mobileEmulation.put("userAgent", "Mozilla/5.0 (Mobile Test Profile)");

ChromeOptions options = new ChromeOptions();
options.setExperimentalOption("mobileEmulation", mobileEmulation);
WebDriver driver = new ChromeDriver(options);
```

This is an illustrative example; user agents and device profiles should be sourced from managed device configurations rather than inventing spoofed strings that do not reflect the target browser. Some mobile emulation features depend on the Chrome DevTools Protocol and may vary by browser version.

Real devices remain necessary for defects dependent on the OS, virtual keyboard, safe areas, browser chrome, sensors, permissions, performance, or native behavior. Emulation is a fast verification layer; it does not completely replace device testing when the product has critical mobile requirements.

## 9. Locale, Timezone, and Browser Language

Locale and timezone can affect UI content, date/time formatting, decimals, currency, sorting, and validation.

Configurations to control:

- Browser language (`Accept-Language`).
- JavaScript/browser locale.
- Browser/OS timezone.
- Date, number, and currency formats.
- Fonts supporting the required characters and languages.
- Text direction if RTL is supported.

Example of checking locale in the browser:

```javascript
Intl.DateTimeFormat().resolvedOptions().locale
Intl.DateTimeFormat().resolvedOptions().timeZone
navigator.language
```

Set the locale or timezone via browser options/OS/container depending on the browser and version. Do not assume that setting only the `Accept-Language` header will change all JavaScript locale APIs or the browser's timezone.

For date/time tests, fix the timezone and test clock if possible. A test running in UTC and one running in UTC+7 may display different dates around midnight even when the backend returns the exact same instant.

## 10. Browser Profiles, Cookies, and Session State

A browser profile can contain cookies, local storage, cache, service workers, extensions, permissions, and history. If a test reuses an old profile, results may depend on previous runs.

Principles:

- Create a separate profile or user data directory for each session/worker.
- Do not share mutable profiles across tests running in parallel.
- Use a fresh browser session for tests requiring a clean login state.
- Only reuse a profile when the test objective requires verifying persistence.
- Delete temporary profiles after the session ends.
- Do not store real credentials in profiles or artifacts.

With Chrome, `--user-data-dir` can point to a dedicated profile. If two browser processes use the same user data directory, the browser may refuse to open the profile or cause data conflicts.

## 11. Headless and Headed Modes

Headless runs the browser without displaying a visible UI window. This is a common choice in CI because no desktop session is needed. Headed mode is useful for live debugging or when the environment requires window interaction.

| Aspect | Headless | Headed |
| --- | --- | --- |
| Window display | No | Yes |
| CI/container | Usually easy to deploy | May require a display server/desktop session |
| Visual debugging | Hard to observe directly | Easy to follow interactions |
| Font/GPU/window behavior | May vary by environment | Depends on the desktop/display stack |
| Screenshot/video | Still collectible | Collectible |

Do not assume headless and headed modes produce pixel-identical results. When a failure occurs in only one mode, compare browser version, viewport, fonts, GPU settings, OS image, and permissions. Use the same mode across comparisons to avoid introducing new variables.

Headless flags change across browser versions. Check browser documentation and avoid keeping deprecated flags that are no longer effective.

## 12. Browser Options for Downloads, Proxies, and Certificates

Some tests need to download files, route through a proxy, or work with environments using internal certificates.

### Download Directory

Set a dedicated download directory per test or worker to avoid overwrites and simplify cleanup. Ensure the directory exists, has write permissions, and the browser is configured not to show unexpected prompts. After initiating a download, wait for the file to finish rather than merely checking if a file appeared; the browser might still be writing a temporary file.

### Proxy

A proxy can affect DNS, TLS, authentication, and network latency. Record the proxy profile and do not log proxy credentials. If CI uses a different proxy than local environments, verify the endpoint and certificate chain.

### Certificates

`acceptInsecureCerts` allows the session to accept untrusted certificates per WebDriver capabilities. Enable it only in controlled test environments when required by the test objective. Do not enable it by default because it can mask TLS or product certificate configuration errors.

## 13. Running Browsers on Selenium Grid or Remote Services

Remote WebDriver allows tests to run on browser nodes on machines separate from the test runner. This supports multiple browsers, operating systems, and parallel sessions.

Example:

```java
ChromeOptions options = new ChromeOptions();
options.setCapability("browserVersion", "stable");
options.setCapability("platformName", "linux");
options.addArguments("--headless=new");

WebDriver driver = new RemoteWebDriver(
    URI.create(gridUrl).toURL(),
    options
);
```

`gridUrl` should come from environment configuration; do not hard-code credentials or sensitive endpoints into tests. The `browserVersion` capability may be interpreted specifically by Grid; use an exact version or an infrastructure-supported label if exact reproducibility is required.

When running remotely, additionally record:

- Grid endpoint or cluster name per policy.
- Actual provisioned node/browser version.
- Session ID.
- Platform/OS image.
- Video/log links if provided by Grid.
- Requested capabilities and returned capabilities.

Do not record only the requested capabilities; Grid may provision a different browser version or node based on matching policies. Returned capabilities reveal the actual session.

## 14. Isolating Browsers During Parallel Execution

Each test or worker needs its own session. Do not share the same `WebDriver` instance across multiple concurrent tests because a browser session holds state: URL, tabs, cookies, local storage, focus, and dialogs.

Resources that should be isolated:

- WebDriver session.
- Browser profile/user data directory.
- Download directory.
- Screenshot/video output paths.
- Ports or local proxies if each session starts its own service.
- Test accounts/data if the UI mutates server state.
- Temporary files and browser cache.

A factory can create a browser session per test profile:

```java
public WebDriver createDriver(BrowserProfile profile) {
    ChromeOptions options = new ChromeOptions();
    options.addArguments("--window-size=" +
        profile.windowWidth() + "," + profile.windowHeight());
    options.addArguments("--user-data-dir=" + profile.userDataDirectory());

    if (profile.headless()) {
        options.addArguments("--headless=new");
    }

    return new ChromeDriver(options);
}
```

`BrowserProfile` should be created with a unique ID per worker/session. The factory must not return a shared singleton driver for the entire suite.

## 15. Managing Browser Session Lifecycle

Browser processes and driver processes are resources that must be released. If a test fails without calling `quit()`, processes can remain running, consuming RAM, ports, and Grid sessions.

With JUnit, `@BeforeEach` and `@AfterEach`, or a WebDriver management extension, can be used:

```java
class CheckoutTest {
    private WebDriver driver;

    @BeforeEach
    void setUp() {
        driver = new ChromeDriver(new ChromeOptions());
    }

    @AfterEach
    void tearDown() {
        if (driver != null) {
            driver.quit();
        }
    }
}
```

In real implementations, use `try/finally` or a JUnit extension so cleanup still executes when setup or the test partially fails. `quit()` terminates the entire session; `close()` only closes the current window/tab and can leave the session alive if other windows remain open.

If screenshots need to be captured on test failure, collect evidence before `quit()` closes the session. Use `AfterTestExecutionCallback` or an exception handler to capture screenshots and logs, then let lifecycle cleanup terminate the browser.

## 16. Readiness Checks Before Running UI Tests

Do not start the main suite immediately after installing the browser/driver. Verify that the browser can start and create a session with the expected configuration.

Readiness checks should include:

1. The browser binary exists and is executable.
2. The driver or Selenium Manager can locate/launch the matching driver.
3. Browser and driver versions are compatible.
4. Session creation succeeds with the requested capabilities.
5. The actual browser matches the expected version, platform, and mode.
6. Viewport and DPR read from the browser match the profile within acceptable tolerance.
7. Locale, timezone, and language are applied.
8. The browser can reach the base URL and the test environment is ready.
9. Download/temp directories have write permissions.
10. Screenshots can be captured and artifacts can be saved.
11. The session closes and the browser process is released.

An internal smoke page can verify the browser, JavaScript, viewport, and network connectivity before running a large suite. If readiness fails, the pipeline should flag an environment error and save startup logs instead of reporting massive business test failures.

## 17. Diagnosing Browser and Driver Errors

| Symptom | Possible Cause | Investigation Steps |
| --- | --- | --- |
| Cannot create session | Incompatible driver, missing binary, or browser fails to start | Read driver logs, browser version, and binary path |
| `SessionNotCreatedException` | Mismatched browser/driver versions or capabilities | Check requested/returned capabilities and compatibility |
| Browser opens then immediately closes | Crash, invalid flag, locked profile, or missing system libraries | Check browser stderr, profile path, and OS dependencies |
| Test fails only on CI | Headless, fonts, viewport, permissions, or image differs from local | Compare environment manifest and screenshots |
| Incorrect viewport size | Window chrome, scale factor, or mobile emulation | Read `innerWidth`, `innerHeight`, DPR, and screen metrics |
| Mobile layout differs from real device | Emulation does not fully simulate browser/OS behavior | Run additional checks on real devices or cloud devices |
| Browser process persists after test | Missing `quit()` call or skipped teardown | Check JUnit lifecycle and session cleanup |
| Download never finishes | Wrong directory, permissions, or leftover temporary file | Check download path, browser prefs, and completion condition |
| Test depends on stale cookies | Profile was reused | Create a fresh profile/session and inspect storage state |
| Grid provisions wrong browser version | Capability matching or node pool mismatch | Check returned capabilities and node metadata |

## 18. Recording Device Configuration in Test Evidence

When a UI test fails, a standalone screenshot may not suffice to explain discrepancies. Record the session configuration alongside the evidence.

A reference manifest:

```json
{
  "run_id": "ui-ci-8421",
  "test_id": "CHECKOUT-UI-014",
  "browser": {
    "name": "chrome",
    "version": "pinned-version",
    "mode": "headless",
    "driver_version": "recorded-version"
  },
  "platform": {
    "os": "linux",
    "image": "ui-test-image:2026.12"
  },
  "viewport": {
    "inner_width": 390,
    "inner_height": 844,
    "device_pixel_ratio": 3
  },
  "locale": "vi-VN",
  "timezone": "Asia/Ho_Chi_Minh",
  "session_id": "session-reference",
  "artifacts": [
    "failure.png",
    "browser-console.log"
  ]
}
```

This is an illustrative structure; do not store sensitive endpoints or session data. The manifest should record actual versions and viewport values read from the browser, not just the values requested in options.

## 19. Example of Preparing Desktop and Mobile Profiles

A factory can accept profiles from test configuration:

```java
record BrowserProfile(
    String name,
    int windowWidth,
    int windowHeight,
    boolean headless,
    String locale,
    String timezone
) {}
```

Desktop and mobile profiles can be declared in test config:

```yaml
browserProfiles:
  desktop:
    width: 1440
    height: 900
    headless: true
    locale: vi-VN
    timezone: Asia/Ho_Chi_Minh
  mobile:
    width: 390
    height: 844
    headless: true
    locale: vi-VN
    timezone: Asia/Ho_Chi_Minh
```

When genuine mobile emulation is needed, add device scale factor, touch, and user agent according to browser support. Do not merely change the window width and call it a mobile device test.

Tests can run the same scenario across representative profiles, but the report must record the profile name and actual browser. If a profile is unsupported by a specific browser, mark it explicitly in the matrix instead of silently skipping it.

## 20. Common Pitfalls

| Pitfall | Consequence | Prevention |
| --- | --- | --- |
| Auto-updating browser without locking driver | CI may break after an image refresh | Pin versions or manage cleanly via Selenium Manager |
| Recording only window size, not viewport | CSS breakpoints are hard to reproduce | Record `innerWidth`, `innerHeight`, and DPR |
| Sharing a profile across multiple workers | Cookie/storage and download conflicts | Create dedicated user data/download directories |
| Treating mobile emulation as a real device | Misses touch/OS/browser chrome defects | Add real device testing for high-risk flows |
| Enabling accept insecure certs by default | Masks TLS errors | Enable only when the test has a clear objective |
| Using different configs for headless and headed | Hard to compare results | Standardize profiles and record mode in reports |
| Using `close()` instead of `quit()` | Sessions or browser processes remain alive | Terminate the entire session with `quit()` |
| Capturing evidence after quitting browser | No session left to take a screenshot | Capture before teardown |
| Not recording Grid returned capabilities | Unknown which actual node was provisioned | Save both requested and returned capabilities |
| Combining large implicit wait with explicit waits | Unpredictable wait durations | Use condition-based explicit waits and keep implicit wait reasonable |

## 21. Pre-Run Browser Preparation Checklist

Before starting a UI suite, confirm:

- [ ] Browser is in the support matrix and its version is pinned or managed in a controlled manner.
- [ ] Driver/browser binary are compatible and launchable.
- [ ] Selenium client and remote Grid versions are recorded.
- [ ] Capabilities match the actual browser/node.
- [ ] Headless/headed mode is explicitly chosen.
- [ ] Viewport is verified using actual CSS dimensions.
- [ ] DPR, screen size, and browser zoom are recorded when needed.
- [ ] Mobile emulation is distinguished from real devices.
- [ ] Locale, timezone, language, and fonts suit the test.
- [ ] Profile, download directory, and session are isolated.
- [ ] Proxy/certificate policies are configured intentionally.
- [ ] Timeouts and page load strategy match the suite.
- [ ] Browser readiness smoke check passes before the main suite.
- [ ] Screenshots/logs are saved alongside the browser/device manifest.
- [ ] Browser session is terminated via `quit()` and resources are released after the test.

Preparing browsers, drivers, viewports, and device configurations using versioned profiles keeps UI tests stable and reproducible. When browser/driver compatibility is ensured, viewports are measured accurately, device emulation has clear boundaries, profiles are isolated, and readiness is verified before the suite runs, the team can distinguish application defects from environment drift. Recording returned capabilities, browser versions, and device metrics alongside evidence helps investigate differences across local machines, CI, and real user devices.
