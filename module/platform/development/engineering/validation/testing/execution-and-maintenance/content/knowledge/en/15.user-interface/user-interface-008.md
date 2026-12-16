# Comparing Headless Execution with Headed Browsers

Web UI tests are typically run in two modes: **headless**, where the browser operates without opening a visible graphical window for observers, and **headed**, where the browser opens a graphical window. Both modes can load pages, execute JavaScript, build the DOM, compute layouts, and perform automated interactions. However, they can yield different results due to browser configuration, operating system, fonts, graphics, viewport dimensions, permissions, and how CI environments manage processes.

Headless is usually well suited for high-volume automated testing in CI/CD because it requires no desktop session and scales easily on runners. Headed is useful when observing UI behavior directly, investigating focus/hover bugs, verifying interactions, or reproducing issues that only appear in a browser window. Teams must understand the differences between the two modes to choose test scopes wisely and avoid assuming a test is stable simply because it passes in one mode.

## 1. What Are Headless and Headed?

A **headless browser** is a browser launched without displaying a standard graphical window. The browser still performs most of a browser's work: loading resources, processing HTML/CSS, constructing the DOM, running JavaScript, computing layout, handling events, and capturing screenshots. Tests drive the browser via WebDriver, Chrome DevTools Protocol, or framework APIs.

A **headed browser** is a browser running with a graphical window. Testers can observe the rendered page, cursor position, focus state, animations, and on-screen updates while automation drives it.

Headed does not necessarily mean a window appears on the physical monitor of the person running the test. On Linux CI, browsers can open windows on a virtual display such as Xvfb. With Selenium Grid or browser farms, windows may live on remote nodes requiring VNC/video or session viewers to observe.

### 1.1. Browsers Still Render in Headless Mode

Headless is not a mode that skips UI rendering and only calls APIs or inspects DOM nodes. The browser still executes CSS calculation, layout, painting, and much of the rendering pipeline to perform interactions, measure element geometry, or take screenshots. Thus, headless can catch UI defects such as hidden elements, mispositioned controls, unclickable targets, or layout overflow.

However, visual output is not guaranteed to be pixel-identical to headed across every OS and browser release. Differences in fonts, graphics backends, device scale factors, window managers, and environment configs can still alter pixels or event timings.

## 2. Comparing the Two Modes

| Criterion | Headless | Headed |
|---|---|---|
| Browser window | Does not open a standard graphical window | Opens a graphical window |
| Desktop/display requirement | Typically needs no display server | Needs a display server or desktop session; CI can use a virtual display |
| Direct observation | Primarily via logs, screenshots, traces, and videos | Window can be watched while tests run |
| Speed and resources | Usually easier to run many sessions in CI; actual speed depends on workload | Adds window, compositor, and display overhead; not always slower |
| Rendering | Performs DOM/layout/paint; graphics path may differ from headed | Renders through the graphical environment's display stack |
| Interaction debugging | Relies on traces, screenshots, DOM snapshots, and logs | Easy to observe focus, hover, popups, and visual states |
| Parallelism | Suits high worker counts if runner capacity permits | Must account for display resources and graphical session limits |
| CI/CD | Fits most automated regression suites | Useful for representative test subsets or bug investigation |
| Native OS UI | Support depends on framework and environment; do not assume all OS dialogs work | Can observe OS UI if supported by the automation environment |

Headless is typically chosen as the default mode for automated suites. Headed is used intentionally for scenarios requiring direct observation or depending on a graphical environment. For critical flows, running a representative test subset in both modes helps uncover hidden environment assumptions.

## 3. Differences That Can Affect Test Results

Do not treat headless as the default culprit when a test fails in only one mode. First compare browser version, OS image, viewport, data, network, fonts, and how the test waits for state.

### 3.1. Browser Version and Rendering Engine

Results depend on the actual browser binary launched. A local machine may run pre-installed Chrome, while CI runs Playwright-downloaded Chromium or a browser supplied by a Selenium node. Even when both are Chromium-based, they can differ in version, build flags, codecs, or system libraries.

Modern Chromium builds have unified much of their headless and headed implementations, yet that does not eliminate differences from OS, graphics stacks, fonts, and launch configs. Therefore:

- Pin browser versions or browser images in CI when reproducibility matters.
- Record browser name, version, channel, and driver version.
- Do not compare screenshots from two different browser versions as if they were solely headless/headed differences.
- When a bug appears after a browser upgrade, re-run on both the prior and new versions in the same environment to isolate the cause.

### 3.2. Viewport, Window Size, and Device Scale Factor

The viewport is the content area CSS uses to lay out the page. Browser window size and viewport are not identical: headed windows include toolbars, borders, and OS window decorations. Headless usually receives the viewport specified by automation config.

Values to control:

- `window.innerWidth` and `window.innerHeight`.
- `window.devicePixelRatio`.
- CSS viewport and screenshot pixel dimensions.
- Orientation and responsive breakpoints.
- Zoom level and browser scaling.

If a test depends on responsive layout, configure the viewport explicitly rather than relying on default window sizes. For visual regression, save both CSS viewport and device scale factor alongside baseline screenshots.

### 3.3. Fonts and Text Rasterization

Fonts can differ between Linux runners and Windows/macOS machines. A missing font falls back to another typeface, altering text width, line wrapping, component height, and button positions. Glyph rasterization can also vary by OS and graphics stack.

If screenshots or layouts depend on fonts:

- Install identical font sets in CI images and comparison environments.
- Use web fonts bundled with the application where appropriate.
- Wait for fonts to finish loading before taking screenshots, e.g., checking `document.fonts.ready`.
- Do not compare pixel baselines generated on one OS directly against another OS without standardizing the environment.

### 3.4. GPU, WebGL, Canvas, and Video

Browsers may use hardware graphics acceleration or software rendering depending on runner and launch flags. This affects WebGL, canvas, video decoding, animations, and screenshots. A canvas test might pass on GPU-equipped headed machines while failing or rendering differently on headless runners lacking matching graphics support.

Do not habitually add flags like `--disable-gpu` or sandbox-disabling flags. Change launch options only with evidence and clear understanding of their impact. If the product relies on WebGL or video, test on browser/runner configs representative of user environments.

### 3.5. Timing, Animations, and Scheduling

Headed execution can be affected by compositors, frame scheduling, and window state. Headless may run at different speeds because it does not update a physical display. Tests relying on `sleep(1000)` or assuming animations complete after a fixed delay frequently produce divergent results.

Prefer waiting for meaningful conditions:

- Wait for elements to become visible or interactive.
- Wait for API responses or application states to complete.
- Wait for animations to finish if animation is the test target.
- Wait for fonts or critical assets to load before taking screenshots.
- Set finite timeouts and record observed state on timeout.

Do not raise timeouts indefinitely to mask race conditions. If a test verifies animation timing, measure against explicit criteria rather than arbitrary waits.

### 3.6. Focus, Hover, Pointer, and Interactions

Some defects occur only with an actual window or focus changes: hover-triggered menus, tooltips, keyboard navigation, drag-and-drop, context menus, or popups. Headless supports many pointer/keyboard events via automation APIs, yet does not replicate every nuance of physical input devices.

For interaction tests:

- Use locators by stable role, label, or test ID.
- Bring elements into interactive state via browser automation APIs rather than depending on screen cursor coordinates.
- Verify focus via `document.activeElement` or suitable accessibility assertions.
- For hover, verify the menu actually appears after the hover event.
- For drag-and-drop, verify both source and target states.
- Use absolute coordinates only when pointer coordinates themselves are part of the test objective.

### 3.7. Dialogs, Files, Clipboard, and Native OS UI

Browser automation usually provides dedicated APIs for JavaScript dialogs, file choosers, uploads/downloads, and clipboard access. These APIs are far more reliable than clicking OS dialogs by coordinates.

Distinguish:

- JavaScript `alert`, `confirm`, `prompt`: browser-managed dialogs typically covered by automation APIs.
- File upload: usually via `setInputFiles` or sending keys to file inputs.
- File download: use download events or configured download folders.
- Clipboard: requires proper context permissions and config.
- Native OS dialogs, system trays, or external desktop apps: require desktop automation tools or appropriate headed environments; not every browser automation tool can control them.

If a test requirement is verifying native OS UI, a headless browser cannot adequately represent that flow. Use an environment and tool suited to the objective.

## 4. Choosing Mode Based on Testing Objective

| Objective | Preferred Mode | Rationale |
|---|---|---|
| UI smoke tests on every PR | Headless | Fast execution and easy scaling on runners |
| High-volume automated UI regression | Headless, supplemented by sampled headed runs | Controls cost while still checking environment differences |
| Investigating click/focus/hover-only bugs | Headed | Direct observation of interactions and window states |
| Visual regression | Both when needed; separate baselines per environment | Catches rendering discrepancies and graphics differences |
| Testing native dialogs or desktop integration | Headed with desktop automation | Requires real graphical windows and desktop environment |
| Running on browser farms without desktop sessions | Headless or headed via virtual display | Depends on node capabilities and session capture |
| Testing responsive layouts | Both with fixed viewports | Responsiveness depends more on viewport and DPR than having a window |

There is no need to duplicate the entire suite in both modes if costs are prohibitive. Run the full smoke/regression suite headless and run a representative headed subset for high-risk interaction or visual flows.

## 5. Running Playwright in Headless and Headed Modes

Playwright Test runs browsers headless by default. Use `--headed` to open a browser window during execution. Keep the exact same test code for both modes to make environment comparisons fair.

### 5.1. Stable Environment Configuration

Example `playwright.config.ts`:

```typescript
import { defineConfig } from '@playwright/test';

export default defineConfig({
  testDir: './tests',
  retries: 0,
  use: {
    browserName: 'chromium',
    viewport: { width: 1440, height: 900 },
    deviceScaleFactor: 1,
    locale: 'vi-VN',
    timezoneId: 'Asia/Ho_Chi_Minh',
    colorScheme: 'light',
    reducedMotion: 'reduce',
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
    video: 'retain-on-failure'
  },
  projects: [
    {
      name: 'chromium',
      use: { browserName: 'chromium' }
    }
  ]
});
```

This example pins conditions that can influence outcomes. Choose locale/timezone, viewport, and reduced motion based on product targets. If a test verifies animations, do not force `reducedMotion: 'reduce'` for that specific test. Setting `retries: 0` here ensures initial comparisons are not masked by retries; CI retry policies can be configured separately once the suite is stable.

### 5.2. Running the Same Tests in Both Modes

```bash
# Headless (default)
npx playwright test --project=chromium

# Headed
npx playwright test --project=chromium --headed
```

Ensure both commands use identical builds, test data, browser versions, projects, viewports, and environment variables. If headed runs locally while headless runs in CI, you are comparing two environments; explicitly document differences in OS, fonts, network, and runtime.

### 5.3. A Single Test Usable in Both Modes

```typescript
import { test, expect } from '@playwright/test';

test('user can open profile page', async ({ page }) => {
  await page.goto('/profile');

  await expect(
    page.getByRole('heading', { name: 'Profile information' })
  ).toBeVisible();

  await page.getByRole('button', { name: 'Edit' }).click();

  await expect(
    page.getByRole('dialog', { name: 'Edit profile' })
  ).toBeVisible();
});
```

This test uses semantic locators and waits on state rather than coordinates or fixed sleeps. It can run directly with both commands above. If only one mode fails, traces and screenshots pinpoint where they diverged.

### 5.4. Collecting Traces, Screenshots, and Videos

Traces can capture action timelines, locators, DOM snapshots, network traffic, and timeline screenshots. Videos reveal visual progression in headed or headless runs. Retain failure artifacts and link them with Test Run ID, Execution ID, browser version, and mode.

Do not save only the final screenshot if failure happened mid-sequence. Retain traces or videos covering state before and after the failing action. Artifacts may hold user data or tokens; sanitize them and restrict access permissions.

## 6. Running Selenium WebDriver in Both Modes

In Selenium, headless mode is usually set via browser options. Headed is the default if no headless argument is passed and the environment provides a valid display.

Java example with Chrome:

```java
import org.openqa.selenium.Dimension;
import org.openqa.selenium.WebDriver;
import org.openqa.selenium.chrome.ChromeDriver;
import org.openqa.selenium.chrome.ChromeOptions;

public final class BrowserFactory {
    public static WebDriver create() {
        boolean headless = Boolean.parseBoolean(
            System.getProperty("ui.headless", "true")
        );

        ChromeOptions options = new ChromeOptions();
        if (headless) {
            options.addArguments("--headless");
        }

        WebDriver driver = new ChromeDriver(options);
        driver.manage().window().setSize(new Dimension(1440, 900));
        return driver;
    }
}
```

Run headless by default:

```bash
./mvnw test
```

Run headed:

```bash
./mvnw -Dui.headless=false test
```

This illustrates passing mode via a system property. In real projects, integrate `BrowserFactory` with fixtures/extensions and always close the driver in teardown (`quit()`) even on failure. Headless flag syntax can change across browser versions; verify against the Chrome release in use.

Setting window size does not guarantee headed and headless CSS viewports are identical because headed windows include browser chrome. When comparing layouts, also log `window.innerWidth`, `window.innerHeight`, and `devicePixelRatio` per execution.

## 7. Standardizing Conditions for Fair Comparison

To determine whether differences come from headless vs. headed, hold other factors constant. Changing multiple conditions simultaneously makes it impossible to attribute differences to browser mode.

| Factor | Standardization Approach |
|---|---|
| Browser | Identical browser name, version, channel, and binary |
| Driver | Identical driver version compatible with the browser |
| OS/runtime | Identical OS image, architecture, and system libraries when possible |
| Viewport | Set width/height and log `window.innerWidth/innerHeight` |
| Device scale | Set or log `devicePixelRatio` |
| Fonts | Install identical fonts and wait for web fonts to load |
| Locale/timezone | Fix locale, timezone, and date/time formatting |
| Color scheme | Fix light/dark and contrast preferences if relevant |
| Motion | Fix reduced motion or test animations separately |
| Data | Identical seed, fixture version, and input state |
| Network | Identical endpoint, proxy, latency profile, and service state |
| Permissions | Identical camera, geolocation, clipboard, notification, and download permissions |
| Feature flags | Identical flag values and application build |

If headed runs locally and headless runs in CI, execute a headed run on the same CI runner type or virtual display when you need to isolate display-mode effects from OS and dependencies.

## 8. Verifying Actual Browser Viewport and State

Do not rely solely on declared config. Record the values the browser actually used in the test report.

Playwright example:

```typescript
const browserInfo = await page.evaluate(() => ({
  userAgent: navigator.userAgent,
  viewportWidth: window.innerWidth,
  viewportHeight: window.innerHeight,
  devicePixelRatio: window.devicePixelRatio,
  visibilityState: document.visibilityState,
  language: navigator.language,
  timezone: Intl.DateTimeFormat().resolvedOptions().timeZone
}));

console.log(JSON.stringify(browserInfo, null, 2));
```

These values aid run comparisons and explain discrepancies. Do not use `userAgent` as sole proof of headless/headed mode; browsers change UA strings across versions and configurations. Likewise, avoid writing product tests that depend on detecting browser mode unless mode detection is part of the product contract.

## 9. Debugging Failures Occurring in Only One Mode

When a test passes in headless but fails in headed—or vice versa—investigate using a fixed workflow:

1. **Confirm same test and build.** Check commit, fixtures, feature flags, and test data.
2. **Compare browser/runtime.** Record browser version, driver, OS, fonts, and launch arguments.
3. **Compare viewport.** Check CSS viewport, DPR, zoom, and responsive breakpoints.
4. **Inspect trace/video.** Find the first step where DOM, network, or UI state diverges.
5. **Check readiness.** Verify the test waits on proper responses/states rather than sleeps.
6. **Inspect interactions.** Check focus, hover, overlays, popups, file choosers, dialogs, and scrolling.
7. **Inspect graphics/fonts.** Especially for canvas, WebGL, video, and pixel screenshots.
8. **Run controlled repeats.** Repeat with the same mode and seed to confirm reproducibility.
9. **Change one factor at a time.** For example, swap only browser version or fonts to isolate the cause.
10. **Document conclusion.** Classify as application defect, test defect, browser version, rendering, display, or CI configuration.

Do not immediately add `--disable-gpu`, raise timeouts, or switch the whole suite to headed. Every change must tie back to concrete evidence and be re-verified in a representative environment.

### 9.1. Common Symptoms

| Symptom | Likely Areas to Check |
|---|---|
| Element outside viewport in only one mode | Viewport, window size, DPR, responsive breakpoints |
| Click intercepted | Overlays, animations, scroll position, element stability |
| Hover menu fails to open | Pointer events, hover target, timing, and CSS state |
| Screenshot differs in fonts or line wrapping | Installed fonts, web font loading, OS rasterization |
| Canvas/WebGL image differs | GPU/software rendering, driver, and browser build |
| Random test timeouts | Fixed sleeps, network variance, race conditions, or excessive workers |
| Download fails to appear | Download events, permissions, paths, and browser context config |
| Popup/dialog unhandled | Event handler registered too late or wrong dialog type |
| Test fails only on CI headed | Display server, window manager, permissions, and virtual display |

## 10. Visual Regression Between Headless and Headed

Visual regression compares screenshots against approved baselines. Pixel outputs can vary due to anti-aliasing, fonts, GPU, browser versions, and device scale factors even when the DOM and behavior are identical.

For reliable visual checks:

- Generate baselines in an environment with pinned browser, OS image, fonts, and viewport.
- Keep DPR, color scheme, locale, and animation policies stable.
- Wait for fonts, images, and async data to load before capturing.
- Mask or freeze dynamic content such as timestamps, random avatars, and ads in the test environment.
- Inspect diffs and DOM context before approving baseline updates.
- Maintain separate baselines if headed and headless genuinely have acceptable rendering differences.

Never auto-update baselines solely because a test failed. A pixel diff can signal a real regression, such as an obscured button or clipped text. If differences stem only from the environment, standardize the environment before updating baselines.

## 11. Headed Browsers in CI

On Linux CI, headed browsers require a display server. One option is Xvfb, which creates a virtual framebuffer so browsers can open windows without a physical monitor. Setup and launch details depend on the runner image and CI provider.

Command-level example in an Xvfb environment:

```bash
xvfb-run -a ./mvnw -Dui.headless=false test
```

This command only works when `xvfb-run` and Xvfb are installed, the runner user has permission to run them, and Chrome/driver can access the created display. On Windows or macOS runners, desktop session provisioning differs.

With Selenium Grid or browser farms, headed browsers may run on remote nodes. Check provider support for VNC/video or session recording. Controlling WebDriver from a test runner successfully does not mean a window is visible on the local machine.

### 11.1. Resources and Concurrency

Headed tests can consume additional CPU, RAM, and display resources. Running many browsers concurrently on one virtual display can turn the compositor or X server into a bottleneck. Measure suitable concurrency, watch for memory leaks, and ensure driver/browser processes terminate after each execution.

Do not run headed tests in parallel with more workers than the runner can sustain just to cut runtime. Out-of-memory browsers or overloaded displays create timeouts hard to separate from product defects.

## 12. Limitations to Understand Clearly

- Headless does not fully test user experience on physical devices, touchscreens, or external peripherals.
- Headed automation does not replace manual testing or accessibility testing with real screen readers.
- Browser automation cannot necessarily drive native dialogs, system trays, or external applications.
- Passing in both modes does not prove every browser, OS, and device works properly.
- Failing in headless does not automatically prove a product defect; it can stem from runner config, fonts, graphics, or test timing.
- Passing after switching to headed does not erase headless failure evidence; CI may still run headless in release pipelines.
- Do not attempt to bypass third-party anti-bot mechanisms or CAPTCHAs. Use sandboxes, test endpoints, or test configurations permitted by the provider.

## 13. Combined Testing Strategy

A practical strategy can be structured into three layers:

| Layer | Mode | Scope |
|---|---|---|
| Fast feedback | Headless | Smoke tests, form validation, navigation, API/UI contracts, and PR regression |
| UI confidence | Headless + representative headed subset | Login flows, sandbox payments, menus, dialogs, responsive layouts, and risky interactions |
| Visual/desktop investigation | Headed in standardized environment | Visual baselines, native integrations, focus/hover, and hard-to-reproduce bugs |

Run the full suite headless on every pull request, then run the headed subset on a schedule, before releases, or when changes impact the UI. If a bug appears only in headed mode, keep the reproduction test in headed mode until root cause is confirmed, while evaluating whether CI headless runs miss a critical risk.

## 14. Common Mistakes and Prevention

| Mistake | Consequence | Prevention |
|---|---|---|
| Assuming headless does not render UI | Misses layout and interaction defects | Remember the browser still runs DOM/layout/paint |
| Comparing CI headless with local headed on different OS | Misattributes cause to browser mode | Standardize OS, browser, fonts, and data |
| Using window size instead of viewport | Responsive breakpoints mismatch | Log `innerWidth`, `innerHeight`, and DPR |
| Using fixed sleeps to wait for UI | Flaky across runner speeds | Wait for locators, responses, or real states |
| Disabling GPU/sandbox without reason | Alters environment and lowers reliability | Change launch flags only with evidence |
| Sharing screenshot baselines across different OSes | Noisy visual diffs | Pin environments or maintain separate baselines |
| Not saving traces/videos on failure | Hard to locate the diverging step | Collect artifacts and attach execution IDs |
| Assuming headed always appears on local desktop | Cannot observe browsers in CI/Grid | Use virtual displays or VNC/session recording |
| Running entire suite headed without measuring resources | Slow CI or exhausted RAM/display | Pick subsets and cap concurrency |
| Switching modes to make tests pass | Masks environment or product bugs | Preserve results from both modes and investigate causes |

## 15. Headless and Headed Comparison Workflow

1. **Select representative tests.** Prioritize flows with interaction, responsive, or visual risk.
2. **Pin run conditions.** Browser/driver versions, OS image, fonts, viewport, DPR, locale, and data.
3. **Run headless.** Save status, traces, screenshots, console, and network logs.
4. **Run headed.** Use the exact same build, test code, and config; if using a virtual display, record it.
5. **Compare results.** Compare first failing step, DOM state, viewport, screenshots, and timings.
6. **Reproduce under control.** Re-run with the same mode/seed, changing one factor at a time.
7. **Classify root cause.** Application defect, test defect, browser version, rendering, display, or CI config.
8. **Update test/environment.** Fix locators, wait conditions, fixtures, or runners based on verified cause.
9. **Re-verify.** Run targeted tests in both modes and relevant regression suites.
10. **Save evidence.** Record browser mode, version, viewport, environment, Test Run ID, and artifacts.

## 16. Pre-CI/CD UI Test Checklist

**Browser and Environment Configuration**

- [ ] Browser mode is defined for each test group.
- [ ] Browser/driver versions and OS image are pinned or logged.
- [ ] Viewport, DPR, locale, timezone, and color scheme are controlled.
- [ ] Required fonts and graphics dependencies are installed.
- [ ] Headed runners have a valid display server or virtual display.
- [ ] Browser launch flags are added only with clear technical justification.

**Test Quality**

- [ ] The same test code runs in both headless and headed when comparison is needed.
- [ ] Locators rely on stable roles/labels/test IDs.
- [ ] Tests wait for actual states instead of fixed sleeps.
- [ ] Focus, hover, popups, dialogs, downloads, and uploads are tested via appropriate UI APIs.
- [ ] Data, feature flags, and permissions remain consistent across modes.
- [ ] Tests do not depend on detecting headless/headed unless required by product specs.

**Evidence and Operations**

- [ ] Failure screenshots/traces/videos are retained per storage policy.
- [ ] Reports record browser mode, version, viewport, and Test Run ID.
- [ ] Visual baselines are generated in standardized environments.
- [ ] Concurrency matches CPU, RAM, and display capacity.
- [ ] Driver/browser processes terminate after each execution.
- [ ] Mode-specific failures are preserved and investigated rather than hidden by switching modes.
- [ ] CI includes headless smoke/regression and a risk-based headed subset.

Comparing headless with headed helps teams understand the exact conditions under which tests verify browser behavior. When browsers, viewports, fonts, data, and readiness are standardized—and traces/screenshots are saved per run—teams can leverage headless to scale regression in CI and use headed to investigate interaction or rendering issues without losing track of environment differences.
