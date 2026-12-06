# Customizing Themes, Navigation, and Accessibility

## Learning Objectives

After this lesson in the **Frontend Plugins** chapter of **DEVOPS_BACKSTAGE**, you will be able to:

1. Explain how Backstage supports both MUI and Backstage UI (BUI) systems and how they impact theme customization.
2. Build brand-aligned themes using CSS design tokens or MUI themes.
3. Register light/dark themes and let users switch between them.
4. Customize logos, icons, page titles, and navigation in the new or legacy frontend system.
5. Design navigation structures that are intuitive, consistent, and work well on small viewports.
6. Apply WCAG 2.2 accessibility principles for color, focus, keyboard, labels, structure, and interaction.
7. Use BUI and React Aria to build components supporting keyboard navigation, focus management, and screen readers.
8. Test themes, navigation, and accessibility using automated tools and manual verification.
9. Roll out UI changes incrementally with user feedback and rollback capability.

## 1. Why Must Theme, Navigation, and Accessibility Be Designed Together?

Backstage is a daily-use developer portal for discovering services, reading TechDocs, scaffolding repositories, inspecting pipelines, and tracking software quality. The interface should help developers find where to go, understand current states, and act without memorizing complex URLs.

These three aspects of the experience are directly connected:

- **Theme** establishes consistent colors, typography, spacing, states, and brand identity.
- **Navigation** organizes pages and features around the tasks developers need to accomplish.
- **Accessibility** ensures users can perceive and operate the interface through multiple modalities, including keyboards, screen readers, zoom, and personal display preferences.

For example, a branded sidebar may look polished yet remain hard to use if the active state relies solely on a faint blue tint. A deep multi-level menu may include every plugin yet make Catalog or Scaffolder hard to locate. A dark theme may reduce glare while rendering secondary text and focus rings nearly invisible.

For DEVOPS_BACKSTAGE, build a brand-recognizable UI while preserving the navigation cues, state indicators, and interaction affordances developers rely on to get work done.

## 2. Understanding Backstage's Two UI Systems

Backstage currently supports two UI systems side by side:

| UI system | Foundation | Customization approach | Typical scope |
| --- | --- | --- | --- |
| MUI (legacy) | Material UI and `UnifiedThemeProvider` | JavaScript theme objects, palette, typography, spacing, shape, and component overrides | Many existing plugins and legacy apps |
| Backstage UI (BUI) | React, CSS, and design tokens | CSS variables, cascade layers, data attributes, and BUI components | Newer components and plugins built with BUI |

Not all plugins have migrated to BUI. A Backstage app can have MUI-based pages and BUI-based pages running simultaneously. Therefore, theme updates require knowing which system a component uses.

### 2.1. Identifying a Component's UI System

When customizing a component:

1. Inspect the component's package and documentation.
2. Check class names in the DOM or source code.
3. If classes start with `bui-`, prefer BUI tokens and BUI theming.
4. If the component uses MUI theming, inspect `UnifiedThemeProvider`, palette, and theme overrides.
5. If the plugin provides its own theme API, follow that plugin's documentation.

Do not use a global CSS selector to override every component indiscriminately. That easily breaks hover, disabled, and focus states as well as unrelated plugins.

### 2.2. Choosing the Least Invasive Customization

Follow this priority order:

1. Use built-in theme tokens and configurations.
2. Use extension config if the app exposes settings.
3. Create theme or icon extensions.
4. Override extensions when existing config does not meet requirements.
5. Write completely custom components/navigation only when genuinely necessary.

This approach keeps the app upgradable and compatible with the plugin ecosystem.

## 3. Designing a Design System for DEVOPS_BACKSTAGE

Before writing CSS, define a shared set of UI guidelines. A design system is more than a primary color; it also governs typography, spacing, borders, states, icons, and surface hierarchy.

### 3.1. Defining Tokens by Role

| Token group | Purpose | Examples |
| --- | --- | --- |
| Brand | Brand identity and primary actions | Primary color, logo |
| Background | Distinguish app canvas, cards, and dialogs | App background, neutral surfaces |
| Foreground | Text and icon colors | Primary text, secondary text |
| Status | Success, warning, error, and info states | Success, warning, danger, info |
| Border | Separate surfaces and controls | Subtle border, strong border |
| Typography | Font family, size, weight, and line height | Body, heading, monospace |
| Spacing | Gaps between controls and sections | Small, medium, large |
| Shape | Corner radius, borders, and elevation | Radius, shadow |

Token names should describe roles rather than hard-coded colors. For instance, `primary-action` is easier to maintain than `blue-button` because brand hues may change while the button's role stays the same.

### 3.2. Building Palettes with Light and Dark Modes

A theme needs paired colors for:

- App background and surfaces.
- Primary/secondary text.
- Borders and dividers.
- Primary action and text on primary action.
- Hover, pressed, and disabled states.
- Success, warning, danger, and info states.
- Focus rings.

Do not check contrast only on normal backgrounds and body text. Inspect cards, menus, popovers, dialogs, inputs, tabs, badges, tables, and error states in both light and dark modes.

### 3.3. Typography for Technical Content

Developer portals frequently display Component names, entity references, code, logs, YAML, URLs, and tabular data. Distinguish:

- Sans-serif fonts for prose and headings.
- Monospace fonts for code, identifiers, and logs.
- Clear heading hierarchy.
- Readable body font size and line height.
- Long content not forced onto a single line.
- Sensible wrapping or truncation for long entity names and paths.

Do not use decorative display fonts for lengthy technical text. If a brand font lacks full Vietnamese diacritics or code characters, specify appropriate fallback fonts.

## 4. Customizing Themes for Backstage UI (BUI)

BUI uses CSS variables and design tokens. Components carry the `bui-` class prefix, and component props are commonly reflected via `data-*` attributes.

BUI is installed by default in newer Backstage apps. Default styles are imported at the application root; if your app lacks the package or stylesheet, follow the setup guide for your Backstage version.

### 4.1. Creating the Theme CSS File

Create:

~~~text
packages/app/src/styles.css
~~~

Example:

~~~css
@layer theme {
  [data-theme-mode='light'] {
    --bui-bg-app: #f5f7fb;
    --bui-bg-neutral-1: #ffffff;
    --bui-bg-neutral-2: #edf1f7;
    --bui-bg-solid: #244a8f;
    --bui-fg-primary: #172033;
    --bui-fg-secondary: #4b5870;
    --bui-fg-solid: #ffffff;
    --bui-border-1: #d7deea;
    --bui-border-2: #b8c4d8;
    --bui-font-regular: Inter, Arial, sans-serif;
    --bui-font-mono: "JetBrains Mono", Consolas, monospace;
  }

  [data-theme-mode='dark'] {
    --bui-bg-app: #111827;
    --bui-bg-neutral-1: #1c2638;
    --bui-bg-neutral-2: #26334a;
    --bui-bg-solid: #8fb7ff;
    --bui-fg-primary: #f3f6fc;
    --bui-fg-secondary: #c1ccdd;
    --bui-fg-solid: #10213d;
    --bui-border-1: #3a4961;
    --bui-border-2: #53647f;
    --bui-font-regular: Inter, Arial, sans-serif;
    --bui-font-mono: "JetBrains Mono", Consolas, monospace;
  }
}
~~~

These color values are illustrative. Verify contrast ratios before production use. In particular, do not mechanically invert a light palette to create a dark theme; surface elevation, borders, disabled states, and secondary text must be tuned individually.

### 4.2. Importing the Theme Stylesheet

Import the stylesheet in the app root, e.g. in `packages/app/src/App.tsx`:

~~~tsx
import './styles.css';
~~~

If the app has another root CSS file, import the theme stylesheet there. Ensure it loads in the app without being unintentionally overridden by another stylesheet.

BUI organizes CSS into cascade layers: `tokens`, `base`, `components`, `theme`, `utilities`. The `theme` layer is dedicated to app brand overrides. Placing custom CSS inside `@layer theme` overrides component styles while allowing utility props like padding and margin to work.

Unlayered CSS overrides all BUI layers, including utilities. Avoid adding unlayered global overrides unless there is an explicit reason.

### 4.3. Customizing Components via Classes and Tokens

You can adjust styles for a specific component:

~~~css
@layer theme {
  .bui-Button {
    border-radius: 8px;
    font-weight: 600;
  }

  .bui-HeaderTitle {
    letter-spacing: -0.02em;
  }
}
~~~

Check the class names documented by each BUI component. Class names and CSS variables may evolve across versions; avoid relying on undocumented internal selectors when tokens suffice.

### 4.4. Using Surface Tokens Instead of Manual Coloring

BUI provides a neutral background scale from app background to elevated surfaces. For example:

- Neutral 0 for the app background.
- Neutral 1 for cards, dialogs, and panels.
- Neutral 2 for content placed atop elevated surfaces.
- Higher levels create visual depth when components nest.

Hover, pressed, and disabled states also have dedicated tokens. When using BUI components such as `Box`, `Flex`, `Grid`, `Card`, `Button`, and `Text`, prefer component props and tokens so backgrounds, borders, and states adapt cleanly to the active theme.

## 5. Customizing MUI Themes for Legacy Plugins

Older MUI plugins use theme objects supplied via `UnifiedThemeProvider`. You can inherit default palettes to preserve Backstage defaults, then customize palettes, typography, and component styles.

### 5.1. Creating Light and Dark Themes

Example `packages/app/src/theme/themes.ts`:

~~~ts
import {
  createBaseThemeOptions,
  createUnifiedTheme,
  palettes,
} from '@backstage/theme';

export const lightTheme = createUnifiedTheme({
  ...createBaseThemeOptions({
    palette: {
      ...palettes.light,
      primary: {
        main: '#244a8f',
      },
      secondary: {
        main: '#52647e',
      },
    },
  }),
  fontFamily: 'Inter, Arial, sans-serif',
  defaultPageTheme: 'home',
});

export const darkTheme = createUnifiedTheme({
  ...createBaseThemeOptions({
    palette: {
      ...palettes.dark,
      primary: {
        main: '#8fb7ff',
      },
      secondary: {
        main: '#aab8cf',
      },
    },
  }),
  fontFamily: 'Inter, Arial, sans-serif',
  defaultPageTheme: 'home',
});
~~~

`createBaseThemeOptions` retains essential Backstage defaults. `createUnifiedTheme` builds a theme compatible with Backstage's theme system.

When changing typography, palettes, or component overrides, inspect all MUI plugins sharing that theme. Not every component reads from the same token or palette slot.

### 5.2. Registering Themes in the New Frontend System

In the new frontend system, custom themes are registered with `ThemeBlueprint` and packaged inside a frontend module.

MUI theme example:

~~~tsx
import { createFrontendModule } from '@backstage/frontend-plugin-api';
import { ThemeBlueprint } from '@backstage/plugin-app-react';
import { UnifiedThemeProvider } from '@backstage/theme';
import LightIcon from '@material-ui/icons/WbSunny';
import { lightTheme } from './theme/themes';

const customLightTheme = ThemeBlueprint.make({
  name: 'company-light',
  params: {
    theme: {
      id: 'company-light',
      title: 'Company Light',
      variant: 'light',
      icon: <LightIcon />,
      Provider: ({ children }) => (
        <UnifiedThemeProvider theme={lightTheme}>
          {children}
        </UnifiedThemeProvider>
      ),
    },
  },
});

export const appThemeModule = createFrontendModule({
  pluginId: 'app',
  extensions: [customLightTheme],
});
~~~

Then add the module to `features` in `createApp` or install via the app's feature discovery mechanism.

Theme extensions are added alongside default themes. To replace the default light/dark themes completely, disable the built-in extensions in `app-config.yaml`:

~~~yaml
app:
  extensions:
    - theme:app/light: false
    - theme:app/dark: false
~~~

Only disable default themes after replacement themes are installed and verified. Otherwise, users may lose theme options or the app may render in an unintended mode.

### 5.3. Registering Themes in Legacy Apps

For apps using the old frontend system, pass themes to `createApp`:

~~~tsx
const app = createApp({
  themes: [
    {
      id: 'company-light',
      title: 'Company Light',
      variant: 'light',
      icon: <LightIcon />,
      Provider: ({ children }) => (
        <UnifiedThemeProvider theme={lightTheme}>
          {children}
        </UnifiedThemeProvider>
      ),
    },
    {
      id: 'company-dark',
      title: 'Company Dark',
      variant: 'dark',
      icon: <DarkIcon />,
      Provider: ({ children }) => (
        <UnifiedThemeProvider theme={darkTheme}>
          {children}
        </UnifiedThemeProvider>
      ),
    },
  ],
});
~~~

When providing a custom `themes` array instead of defaults, include both light and dark modes if users need to switch. Each theme needs a unique `id`, `title`, `variant`, and `Provider`.

### 5.4. Maintaining MUI and BUI Side by Side

An app can use an MUI theme for older plugins alongside CSS tokens for BUI. Because the two systems have different architectures, not every MUI palette token maps one-to-one to a BUI token.

You can use the BUI Theme Converter as a starting point to generate CSS variables from an existing MUI theme. The output is a best-effort mapping; review surfaces, neutral layers, and hover/pressed states before shipping.

## 6. Customizing Navigation in the New Frontend System

The new frontend system automatically discovers page extensions and creates navigation items from page metadata. Plugins providing pages can appear on the sidebar automatically without manually adding a `SidebarItem` per plugin.

### 6.1. Setting title, icon, and path on Page Extensions

A page extension can declare `title`/`icon` as default navigation metadata. Page configuration can change paths or metadata according to what the plugin exposes.

Before writing a custom sidebar, verify:

- Has the plugin declared a page?
- Does the page have a clear `title` and `icon`?
- Do you need to change the path or just the display label?
- Is the navigation item hidden by configuration?
- Does the page belong in a dedicated navigation group?

Prefer configuring the page rather than duplicating navigation items for page extensions.

### 6.2. Customizing the Entire Sidebar with NavContentBlueprint

When you need to group, reorder, or change how navigation renders, override the built-in `app/nav` extension using `NavContentBlueprint`.

Example:

~~~tsx
import { createFrontendModule } from '@backstage/frontend-plugin-api';
import { NavContentBlueprint } from '@backstage/plugin-app-react';
import {
  Sidebar,
  SidebarDivider,
  SidebarItem,
  SidebarScrollWrapper,
} from '@backstage/core-components';

const customSidebar = NavContentBlueprint.make({
  params: {
    component: ({ navItems }) => {
      const nav = navItems.withComponent(item => (
        <SidebarItem
          icon={() => item.icon}
          to={item.href}
          text={item.title}
        />
      ));

      return (
        <Sidebar>
          {nav.take('page:home')}
          <SidebarDivider />
          <SidebarScrollWrapper>
            {nav.take('page:catalog')}
            {nav.take('page:scaffolder')}
            {nav.rest({ sortBy: 'title' })}
          </SidebarScrollWrapper>
        </Sidebar>
      );
    },
  },
});

export const appNavigationModule = createFrontendModule({
  pluginId: 'app',
  extensions: [customSidebar],
});
~~~

`navItems` provides:

- `take(id)`: extracts a specific navigation item and removes it from the remaining list.
- `rest()`: retrieves all items not yet taken.
- `withComponent(...)`: transforms item metadata into a renderable sidebar component.

This example places Home, Catalog, and Scaffolder in dedicated positions while sorting the remaining items by title. Page IDs must match the actual extension IDs in the app. Do not guess IDs of custom plugins.

`NavContentBlueprint` replaces the entire navbar. When overriding it, the app is responsible for rendering all needed elements such as logos, menu groups, dividers, scrollable regions, and remaining items. Preserve interactive behavior, responsiveness, and sidebar accessibility.

### 6.3. Hiding an Item vs. Disabling a Page

These are two distinct requirements:

- Hiding an item from the sidebar while keeping the page accessible via URL or other links.
- Disabling the page extension so the page is no longer installed in the app.

In a custom sidebar, you can call `nav.take('page:...')` without rendering its return value before calling `nav.rest()`. The taken item will not appear in the remaining list. To disable the page completely, use the corresponding extension config, e.g., `page:<plugin-id>: false`.

Never use hidden navigation to enforce access control. If a page contains protected data, enforce permissions and authorization in the backend/API.

### 6.4. Customizing Navigation Groups

You can organize the sidebar around developer workflows, for example:

| Group | Contents |
| --- | --- |
| Discover | Home, Catalog, API Docs, Search |
| Build | Scaffolder, CI/CD, repositories |
| Operate | Kubernetes, deployments, observability |
| Govern | Security, cost, ownership, policies |
| Documentation | TechDocs |

You do not need to create every group. Only add groups that contain several related capabilities used frequently. Overly long or deep menus increase search time.

### 6.5. Customizing Catalog Icons and Tabs

Pages and navigation items should have consistent titles and icons. For entity pages, the new frontend system supports tab groups and icons. You can enable icons and configure groups in `app-config`:

~~~yaml
app:
  extensions:
    - page:catalog/entity:
        config:
          showNavItemIcons: true
          groups:
            - overview:
                title: Overview
                icon: dashboard
            - quality:
                title: Quality
                icon: verified
            - documentation:
                title: Docs
                icon: description
~~~

Icon IDs must exist in `IconsApi` or the installed icon bundle. Using an unregistered icon string may result in a fallback icon.

## 7. Customizing the Sidebar in the Legacy Frontend System

Legacy apps typically define the sidebar in `packages/app/src/components/Root/Root.tsx`. You can use `Sidebar`, `SidebarItem`, `SidebarGroup`, `SidebarSubmenu`, and related components from `@backstage/core-components`.

Catalog submenu example:

~~~tsx
import {
  Sidebar,
  SidebarItem,
  SidebarSubmenu,
  SidebarSubmenuItem,
} from '@backstage/core-components';

<Sidebar>
  <SidebarItem icon={HomeIcon} to="catalog" text="Home">
    <SidebarSubmenu title="Catalog">
      <SidebarSubmenuItem
        title="Domains"
        to="catalog?filters[kind]=domain"
      />
      <SidebarSubmenuItem
        title="Systems"
        to="catalog?filters[kind]=system"
      />
      <SidebarSubmenuItem
        title="Components"
        to="catalog?filters[kind]=component"
      />
      <SidebarSubmenuItem
        title="APIs"
        to="catalog?filters[kind]=api"
      />
    </SidebarSubmenu>
  </SidebarItem>
  <SidebarItem icon={CreateIcon} to="create" text="Create" />
</Sidebar>
~~~

This is an abbreviated example. Production apps may also require `SidebarPage`, `SidebarScrollWrapper`, `SidebarGroup`, `SidebarDivider`, logos, and default items. When modifying the Root sidebar, preserve routes and features actively used by plugins.

Do not apply this legacy example to apps running the new frontend system. In the new frontend system, use page metadata, extension config, or `NavContentBlueprint`.

## 8. Rules for Designing Usable Navigation

### 8.1. Use Task-Oriented Labels

Labels should clearly describe what users will do or view:

- Catalog.
- Create Component.
- Search.
- TechDocs.
- Deployments.
- Security.

Avoid internal jargon or team names that new developers will not recognize. If a plugin has a proprietary tool name, consider naming the menu item after its purpose rather than just the product brand.

### 8.2. Keep Navigation Depth Reasonable

Stick to one primary menu level and one submenu level where possible. If a menu needs too many tiers, consider overview pages or functional groupings.

For example, Catalog can use tabs/groups to switch between Overview, APIs, Docs, and Dependencies instead of creating a separate top-level sidebar entry for every entity type.

### 8.3. Keep Current Location Clear

Users need to know:

- Which page they are on.
- Which tab is active.
- Which submenu is open.
- Which link is selected.
- Which entity or namespace they are viewing.

Do not rely solely on color to indicate the active state. Combine background, borders, icons, font weight, and semantic states supported by components.

### 8.4. Avoid Duplicate Navigation Items

When customizing the sidebar, plugin pages already register navigation items automatically. If you manually add another link to the same page without removing the item from `nav.rest()`, users will see duplicates.

Use `nav.take(id)` to place an item in a custom slot or exclude it from the remaining items before rendering the list.

### 8.5. Support Mobile and Narrow Viewports

Inspect the sidebar at narrow viewports:

- Menu opens and closes cleanly.
- Main content is not obscured.
- Focus is not lost after closing the menu.
- Submenus do not clip outside the viewport.
- Controls work with both keyboard and touch.
- Controls are neither too small nor packed too tightly.
- Page content reflows without requiring unnecessary horizontal scrolling.

Do not test only on large desktop monitors, since many developers use small laptop screens or split browser windows.

## 9. Accessibility for Frontend Plugins

Accessibility is a requirement for the whole experience, not an optional theme tweak. WCAG 2.2 is the appropriate reference standard when designing and testing Backstage.

### 9.1. Do Not Use Color as the Only Signal

For example, if a finding is Critical, do not merely color it red. Add:

- A "Critical" text label.
- A meaningful icon or symbol.
- Descriptive status text.
- Appropriate remediation links or actions.

Similarly, active states in the sidebar should carry indicators beyond background color alone.

### 9.2. Text Contrast

Under WCAG 2.2 Level AA:

- Normal text requires at least a 4.5:1 contrast ratio against its background.
- Large text requires at least 3:1.
- Logos and specific exceptions have separate rules.

Measure contrast for both light and dark themes. Check not just primary text, but also secondary text, disabled states, placeholders, badges, tooltips, links, tabs, and button text.

### 9.3. Contrast of Controls and Graphics

Visual information required to identify UI controls, states, or meaningful graphics requires at least a 3:1 contrast ratio against adjacent colors per WCAG 2.2 SC 1.4.11.

Check:

- Input borders and focus indicators.
- Control icons.
- Checkboxes/radios.
- Tab indicators.
- Status icons.
- Chart lines and graphical elements essential to understanding data.

### 9.4. Keyboard Accessibility

Every feature must be operable via keyboard:

- `Tab` and `Shift+Tab` move through controls.
- `Enter` or `Space` activates buttons/links per semantics.
- Arrow keys work properly for menus, tabs, listboxes, or widgets following those patterns.
- `Escape` closes popovers/dialogs/menus where appropriate.
- Focus can leave every component without keyboard traps.

Never turn a `<div>` with `onClick` into a button without `role`, `tabIndex`, and keyboard handling. Use `<button>`, `<a>`, or suitable BUI/React Aria components.

### 9.5. Focus Visible and Focus Order

When navigating by keyboard, users must see where focus currently sits. Never remove outlines or focus rings just to make the UI look cleaner.

Verify:

- Focus rings have sufficient contrast on both light and dark backgrounds.
- Focus order follows content and interaction sequence.
- Focus is never completely obscured by headers, sidebars, or dialogs.
- After closing a dialog/menu, focus returns to the trigger control.
- After navigation, focus and headings help users recognize the new page.

### 9.6. Accessible Names and Semantics

Controls must have names determinable by assistive technologies:

- Inputs have explicit labels.
- Icon-only buttons have accessible names.
- Links describe their destinations.
- Menu triggers expose expanded/collapsed state.
- Tables have headers and proper row/column associations.
- Navigation landmarks have labels when a page contains multiple navigation regions.
- Headings reflect content hierarchy.

If custom components implement menus or disclosures, manage `aria-expanded`, `aria-controls`, `role`, and keyboard behaviors matching the pattern. Avoid adding redundant ARIA attributes when native HTML already provides the right semantics.

### 9.7. Screen Readers

Verify what screen readers announce:

- Page titles and main headings.
- Menu, submenu, and active item names.
- Button, input, and icon labels.
- Error notifications and loading states.
- Updated outcomes after actions.
- Structured tables and data.
- Dialog/popover states.

Never use an unlabeled icon for an important action. Page reading order must remain logical even when CSS alters visual layout.

### 9.8. Text Resize, Zoom, and Reflow

Test at 200% zoom and narrow viewports. Users must not lose content or functionality when enlarging text. Standard content should reflow at a width equivalent to 320 CSS pixels without forcing page-wide horizontal scrolling, except for inherently two-dimensional content like complex data tables.

For wide tables, provide localized horizontal scroll containers or alternative views. Never let a single long Component name force the entire app to overflow horizontally.

### 9.9. Motion and Animation

Animation can clarify state transitions, but unnecessary motion should be avoided. Respect `prefers-reduced-motion` and never rely on flashing effects or continuous animation to convey critical information.

## 10. Using Backstage UI and React Aria for Interactive Components

BUI is designed to deliver consistent, accessible experiences. Components like `Button`, `Link`, `Menu`, `Dialog`, `Select`, `Tabs`, `Table`, and Form controls include built-in semantics and interaction behaviors.

When building custom components:

1. Prefer BUI components first.
2. Use React Aria / React Aria Components when custom interactions are needed.
3. Retain BUI design tokens for color, typography, spacing, and focus.
4. Provide explicit labels and accessible names.
5. Test with keyboard and screen readers.
6. Do not hand-roll menus, comboboxes, or dialogs from `<div>`s when ready-made components meet requirements.

BUI uses React Aria for interactive controls, supplying keyboard navigation, focus management, and ARIA attributes. While this reduces manual accessibility boilerplate, it does not guarantee full-page WCAG compliance if labels, copy, contrast, or page structure are flawed.

### 10.1. Example Labeled Button

~~~tsx
import { Button } from '@backstage/ui';

export function CreateComponentButton() {
  return (
    <Button variant="primary">
      Create Component
    </Button>
  );
}
~~~

The label directly describes the action. If rendering an icon-only button, provide an accessible name through the component's supported API.

### 10.2. Example Labeled Menu

~~~tsx
import {
  Menu,
  MenuTrigger,
  Button,
  MenuItem,
} from '@backstage/ui';

export function DeveloperMenu() {
  return (
    <MenuTrigger>
      <Button variant="secondary">Developer tools</Button>
      <Menu>
        <MenuItem id="catalog">Catalog</MenuItem>
        <MenuItem id="docs">TechDocs</MenuItem>
        <MenuItem id="create">Create Component</MenuItem>
      </Menu>
    </MenuTrigger>
  );
}
~~~

This example illustrates BUI menu structure. Check prop APIs and exports for your installed `@backstage/ui` version before applying.

## 11. Designing Themes and Navigation for DEVOPS_BACKSTAGE

You can start from a developer task-oriented navigation structure:

~~~text
DEVOPS_BACKSTAGE
  Home
  Discover
    Catalog
    APIs
    Search
  Build
    Create
    Templates
    CI/CD
  Operate
    Deployments
    Kubernetes
    Observability
  Govern
    Security
    Cost Insights
    Ownership
  Documentation
    TechDocs
~~~

This is an illustrative model. Not every item needs a separate plugin or top-level entry. Keep items users genuinely use and leverage plugin pages/subpages to avoid bloating the sidebar.

### 11.1. Theme Tokens for Portal Branding

Pick one primary color for main actions, a neutral scale for surfaces, and a consistent set of status colors. Ensure text, icons, and focus rings meet contrast requirements in both light and dark modes.

### 11.2. Page Titles and Icons

Write titles in terms developers understand. Icons should be consistent, meaningful, and never fully replace text labels. For plugin-provided pages, set title/icon via page extension config where supported.

### 11.3. Entity Page Groups

Catalog entity pages can be grouped by purpose:

- Overview: summary, owner, and metadata.
- Quality: code quality and security.
- Delivery: pipelines and deployments.
- Documentation: TechDocs and API contracts.
- Operations: monitoring, incidents, and runbooks.

Only create a group when there are enough related tabs. A group containing only a single tab adds unnecessary complexity.

## 12. Testing Themes and Navigation

### 12.1. Theme Visual Checks

Verify each theme across states:

| Component | Light | Dark | States to verify |
| --- | --- | --- | --- |
| App background | Yes | Yes | Background and scrollable regions |
| Card/dialog | Yes | Yes | Surface and border |
| Primary button | Yes | Yes | Hover, pressed, disabled |
| Text | Yes | Yes | Primary, secondary, muted |
| Form control | Yes | Yes | Focus, error, disabled |
| Tab/menu | Yes | Yes | Active, hover, focus |
| Badge/status | Yes | Yes | Success, warning, danger, info |
| Code/log | Yes | Yes | Monospace font and syntax highlighting |

Also verify logos and icons against light and dark backgrounds. Monochrome logos may need separate variants per mode.

### 12.2. Navigation Checks

- Every major page is reachable from navigation or a related page.
- No duplicate items exist.
- Active states accurately reflect the active route.
- Submenus open and close via keyboard.
- Links preserve valid routes when the app runs under a deployment base path.
- Page titles and breadcrumbs reflect context accurately.
- Sidebar does not cover content on small viewports.
- Users can navigate back from sub-pages.
- Pages hidden from menus still enforce proper access policies.

### 12.3. Accessibility Checks

- Measure contrast with a color contrast checker.
- Perform full flows using keyboard only.
- Inspect focus rings and focus order.
- Test with a screen reader such as NVDA or VoiceOver.
- Verify accessible names of icon buttons.
- Verify headings, landmarks, table headers, and form labels.
- Test at 200% zoom and 320 CSS pixels viewport width.
- Verify reduced motion support.
- Run `axe-core`, Lighthouse, or equivalent automated scanners.

Automated tools catch many common issues but do not replace manual verification. For instance, an automated tool can confirm a button has an accessible name, but cannot judge whether that label makes sense to a human.

## 13. Rollout Workflow for UI Changes

A controlled workflow for DEVOPS_BACKSTAGE:

1. Gather feedback from developers, Platform Engineering, and support teams.
2. Inventory which plugins use MUI vs. BUI.
3. Define design tokens for light/dark modes and typography.
4. Build experimental themes in development.
5. Inspect plugins that carry custom component overrides.
6. Organize navigation around workflows and page usage.
7. Customize the sidebar via the appropriate extension or legacy Root component.
8. Verify WCAG 2.2 AA compliance across key flows.
9. Run visual regression, keyboard, screen reader, and responsive checks.
10. Pilot with a small developer group in staging.
11. Collect feedback and refine.
12. Deploy to production while monitoring UI errors and user feedback.
13. Keep the old theme/navigation or a rollback commit ready until stable.

Avoid changing the entire palette, sidebar, and page layouts in one massive change without a baseline for comparison. Splitting changes helps pinpoint root causes if a plugin or workflow breaks.

## 14. Troubleshooting

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| BUI components ignore theme | Stylesheet not imported or wrong token selector | Check CSS import, `data-theme-mode`, and `@layer theme` |
| MUI plugin colors do not change | Component uses MUI theme or custom overrides | Check `UnifiedThemeProvider` and palette |
| Light theme works but dark theme breaks | Only light tokens defined or hard-coded colors | Add dark variables and check contrast |
| CSS overrides have no effect | CSS placed in wrong cascade layer or wrong selector | Use `@layer theme` and documented classes/tokens |
| Utility props get overridden | Custom CSS sits outside all layers | Place brand overrides inside `@layer theme` |
| New theme missing from Settings | Theme extension not installed or app module not loaded | Check `ThemeBlueprint` and frontend module |
| Default themes disappeared | Custom theme list replaced defaults or default extensions disabled | Re-register needed light/dark themes |
| Sidebar missing new page | Plugin lacks page extension or nav overridden | Check page metadata and `NavContentBlueprint` |
| Duplicate navigation items | Custom item added alongside auto-discovered item | Call `nav.take` before `nav.rest` |
| Hidden item still reachable by URL | Only hid item from sidebar | Check route and authorization separately |
| Icon not displaying | Icon ID not registered in `IconsApi` | Check icon bundle or use a registered icon |
| Links break under subpath deploy | Hard-coded URLs or bypassed router integration | Use app-compatible route/link components |
| Legacy sidebar drops plugin items | `Root.tsx` replaced sidebar without keeping items/routes | Restore needed `SidebarItem`s |
| Focus ring disappeared | CSS override removed outline or focus styles | Restore `focus-visible` styles and test with keyboard |
| Text hard to read in dark mode | Low contrast on secondary text or placeholders | Measure contrast and adjust tokens |
| Menu unusable via keyboard | Custom interaction lacks focus/keyboard handling | Use BUI/React Aria or implement proper pattern |
| Screen reader reads menu poorly | Missing labels, roles, states, or headings | Add semantics and accessible names |
| Page overflows horizontally at high zoom | Fixed widths or tables lack scroll containers | Use responsive layouts and check reflow |
| Icon-only button lacks identity | Missing accessible name | Add label/`aria-label` per component API |

### 14.1. BUI Theme Not Applying

Check in order:

1. Is `@backstage/ui` installed if required by the app?
2. Is the global BUI stylesheet imported at root?
3. Is `styles.css` imported into the app?
4. Do selectors match `[data-theme-mode='light']` or `[data-theme-mode='dark']`?
5. Are CSS overrides inside `@layer theme`?
6. Is unlayered CSS or higher-specificity selectors overriding them?

### 14.2. MUI and BUI Themes Out of Sync

Both systems use different tokens. Inspect whether a given component uses MUI or BUI, then update the corresponding theme system. BUI Theme Converter can generate an initial mapping, but always review results and tune neutral surfaces, hover, and pressed states separately.

### 14.3. Missing or Duplicate Navigation

In the new frontend system, inspect page extensions and nav item auto-discovery. When overriding the entire navbar, verify the component renders `navItems.rest()` and does not take the same item twice. In the legacy system, inspect `Root.tsx` and `SidebarItem`s.

### 14.4. Accessibility Regressions After Theme Changes

Theme updates can reduce contrast or remove focus rings even when components are unchanged. After every color change, re-run contrast, keyboard, and screen reader checks across hover, focus, active, disabled, and error states.

## 15. Production Checklist

- [ ] Identified whether the app uses the new frontend system, legacy, or hybrid mode.
- [ ] Inventoried components/plugins using MUI vs. BUI.
- [ ] Defined design tokens by role without hard-coding colors per component.
- [ ] Provided matching light and dark themes if mode switching is supported.
- [ ] BUI CSS imported at app root.
- [ ] Brand overrides placed inside `@layer theme`.
- [ ] MUI plugins receive themes via appropriate `UnifiedThemeProvider`.
- [ ] Custom themes registered via the mechanism matching the frontend system.
- [ ] Default themes disabled only after replacement themes are verified.
- [ ] Page titles, icons, and navigation labels are clear.
- [ ] No duplicate navigation items exist.
- [ ] Custom sidebars preserve necessary page/plugin items.
- [ ] Hiding navigation is never used in place of authorization.
- [ ] Navigation works on small screens and via keyboard.
- [ ] Text contrast meets WCAG 2.2 AA.
- [ ] Non-text controls/indicators meet contrast requirements.
- [ ] Focus indicators remain clearly visible.
- [ ] No keyboard traps exist.
- [ ] Controls have accessible names and labels.
- [ ] States are not communicated by color alone.
- [ ] Text resize, zoom, and reflow have been verified.
- [ ] Reduced motion is respected.
- [ ] Screen reader testing performed on key flows.
- [ ] Automated accessibility scans run and findings resolved.
- [ ] Staging review and rollback plan are in place.

## 16. Practice Exercise

DEVOPS_BACKSTAGE is currently using the default UI. The Platform team wants to apply brand identity, group navigation, and improve accessibility.

Carry out the following on an experimental branch:

1. Identify the active frontend system and which plugins use MUI/BUI.
2. Create a light/dark palette for DEVOPS_BACKSTAGE.
3. Create `styles.css` with BUI CSS variables and `@layer theme`.
4. Create an MUI theme based on `createUnifiedTheme` for legacy plugins.
5. Register the theme using `ThemeBlueprint` if the app uses the new frontend system.
6. Verify the theme choice appears in Settings.
7. Propose navigation organized under Discover, Build, Operate, and Govern.
8. If using the new frontend system, create a `NavContentBlueprint` using `navItems.take`/`rest`.
9. If using a legacy app, update the sidebar in `Root.tsx` accordingly.
10. Verify the menu has no duplicate items and pages still work.
11. Measure contrast for text, status badges, tabs, buttons, and focus rings.
12. Test keyboard-only operation, screen readers, 200% zoom, and narrow viewports.
13. Run `axe-core`/Lighthouse and fix reported issues.
14. Invite a small group of developers to pilot and gather feedback.

**Reference Hints:**

- BUI uses CSS variables; MUI plugins use `UnifiedThemeProvider`.
- New frontend system theme extensions are created with `ThemeBlueprint`.
- Navigation items can be automatically generated from page extensions.
- `NavContentBlueprint` replaces the entire navbar; use `navItems.take`/`rest` to prevent duplicates.
- Legacy sidebars are defined in `Root.tsx`.
- WCAG 2.2 AA requires 4.5:1 contrast for normal text, 3:1 for large text, 3:1 for non-text contrast, full keyboard operability, and visible focus.
- Minimum pointer target size is 24 x 24 CSS pixels per SC 2.5.8, subject to defined exceptions.
- BUI/React Aria assists with accessibility, but full-page verification is still required.

## 17. Key Takeaways

- Theme, navigation, and accessibility form integral parts of the developer portal experience.
- Backstage currently supports both MUI and Backstage UI; identify the right system before overriding.
- BUI uses CSS tokens, `data-theme-mode`, and `@layer theme`.
- MUI uses `createUnifiedTheme` and `UnifiedThemeProvider`.
- The new frontend system uses `ThemeBlueprint` to install custom themes.
- Page extensions can automatically create navigation items; only override the entire navbar when truly necessary.
- `NavContentBlueprint` replaces the navbar and supplies `navItems.take`/`rest`.
- Legacy sidebars are usually customized in `Root.tsx`.
- Hiding navigation does not protect the underlying page.
- BUI and React Aria provide accessibility foundations, yet labels, semantics, contrast, and copy still require careful design.
- WCAG 2.2 AA is the reference standard for contrast, keyboard, focus, reflow, and target sizes.
- Test light/dark modes, keyboards, screen readers, zoom, and responsiveness before production rollout.

## References

1. [Backstage — Customizing Your App's UI](https://backstage.io/docs/conf/user-interface/) — MUI/BUI architecture, CSS tokens, custom themes, BUI Theme Converter, and MUI themes.
2. [Backstage — Customize your App's theme](https://backstage.io/docs/golden-path/create-app/custom-theme/) — creating MUI themes and registering `ThemeBlueprint` for the new frontend system.
3. [Backstage — Common Extension Blueprints](https://backstage.io/docs/frontend-system/building-plugins/common-extension-blueprints/) — `Page`, `Theme`, `NavContent`, and extension blueprints.
4. [Backstage — App Built-in Extensions](https://backstage.io/docs/frontend-system/building-apps/built-in-extensions/) — `app/nav`, `app/layout`, and built-in extensions.
5. [Backstage — Configuring Extensions](https://backstage.io/docs/frontend-system/building-apps/configuring-extensions/) — enabling, disabling, and configuring app extensions.
6. [Backstage — Customizing Your Sidebar](https://backstage.io/docs/conf/user-interface/sidebar/) — `Sidebar`, `SidebarSubmenu`, and `Root.tsx` in the legacy frontend system.
7. [Backstage — Migrating Apps](https://backstage.io/docs/frontend-system/building-apps/migrating/) — migrating from legacy sidebars to `NavContentBlueprint` and installing frontend modules.
8. [Backstage UI — Installation and Styling](https://ui.backstage.io/get-started/installation) — global styles, CSS cascade layers, theme layer, and `BUIProvider`.
9. [Backstage UI — Components](https://ui.backstage.io/) — component library and React Aria-based accessibility guides.
10. [W3C — Web Content Accessibility Guidelines (WCAG) 2.2](https://www.w3.org/TR/WCAG22/) — Level A, AA, and AAA accessibility criteria.
11. [W3C — Contrast Minimum](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum) — text contrast ratios.
12. [W3C — Non-text Contrast](https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast) — control and graphic contrast.
13. [W3C — Keyboard Accessible](https://www.w3.org/WAI/WCAG22/Understanding/keyboard) — keyboard operability.
14. [W3C — Focus Visible](https://www.w3.org/WAI/WCAG22/Understanding/focus-visible) — focus indicators for keyboard users.
15. [W3C — Target Size Minimum](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum) — minimum target sizes in WCAG 2.2.
