# Tùy chỉnh chủ đề, điều hướng và khả năng truy cập

## Mục tiêu học tập

Sau bài học thuộc chương **Plugin frontend** của **DEVOPS_BACKSTAGE**, bạn có thể:

1. Giải thích cách Backstage hỗ trợ hai hệ giao diện MUI và Backstage UI (BUI), cùng ảnh hưởng của chúng tới việc tùy chỉnh theme.
2. Xây dựng theme theo nhận diện thương hiệu bằng CSS design tokens hoặc MUI theme.
3. Đăng ký light/dark theme và cho phép người dùng chọn theme phù hợp.
4. Tùy chỉnh logo, icon, tiêu đề trang và navigation theo frontend system mới hoặc legacy.
5. Thiết kế cấu trúc điều hướng dễ hiểu, nhất quán và hoạt động tốt trên màn hình nhỏ.
6. Áp dụng nguyên tắc accessibility theo WCAG 2.2 cho màu sắc, focus, bàn phím, nhãn, cấu trúc và tương tác.
7. Dùng BUI và React Aria để xây dựng component có hỗ trợ keyboard, focus management và screen reader.
8. Kiểm thử theme, navigation và accessibility bằng công cụ tự động cùng kiểm tra thủ công.
9. Triển khai thay đổi giao diện theo từng bước, có phản hồi người dùng và khả năng rollback.

## 1. Vì sao theme, navigation và accessibility cần được thiết kế cùng nhau?

Backstage là developer portal được sử dụng hàng ngày để khám phá service, đọc TechDocs, tạo repository, xem pipeline và theo dõi chất lượng phần mềm. Giao diện cần giúp developer nhận ra nơi cần đến, hiểu trạng thái hiện tại và thao tác mà không phải ghi nhớ quá nhiều đường dẫn.

Ba phần của trải nghiệm có quan hệ trực tiếp:

- **Theme** tạo hệ thống màu sắc, typography, spacing, trạng thái và nhận diện thương hiệu nhất quán.
- **Navigation** tổ chức các page và chức năng theo công việc mà developer cần thực hiện.
- **Accessibility** bảo đảm người dùng có thể nhận biết và thao tác giao diện bằng nhiều cách khác nhau, gồm bàn phím, screen reader, zoom và các thiết lập hiển thị cá nhân.

Ví dụ, một sidebar dùng màu thương hiệu có thể trông đẹp nhưng vẫn khó dùng nếu trạng thái active chỉ được biểu diễn bằng một sắc xanh nhạt. Một menu nhiều cấp có thể chứa đủ mọi plugin nhưng làm người dùng khó tìm Catalog hoặc Scaffolder. Một theme dark có thể giảm độ chói nhưng làm chữ phụ và focus ring gần như biến mất.

Với DEVOPS_BACKSTAGE, hãy xây dựng một giao diện nhận diện được thương hiệu, nhưng giữ nguyên các tín hiệu điều hướng, trạng thái và tương tác mà developer cần để hoàn thành công việc.

## 2. Hiểu hai hệ giao diện của Backstage

Backstage hiện hỗ trợ hai hệ giao diện cùng tồn tại:

| Hệ giao diện | Nền tảng | Cách tùy chỉnh | Phạm vi thường gặp |
| --- | --- | --- | --- |
| MUI (legacy) | Material UI và UnifiedThemeProvider | JavaScript theme object, palette, typography, spacing, shape và component overrides | Nhiều plugin hiện có và ứng dụng legacy |
| Backstage UI (BUI) | React, CSS và design tokens | CSS variables, cascade layers, data attributes và BUI components | Các thành phần mới và plugin đang phát triển theo BUI |

Không phải mọi plugin đều đã chuyển sang BUI. Một Backstage app có thể có trang dùng MUI và trang dùng BUI trong cùng một thời điểm. Vì vậy, thay đổi theme cần xác định component đang dùng hệ nào.

### 2.1. Cách nhận biết component

Khi cần tùy chỉnh một component:

1. Kiểm tra package và tài liệu của component.
2. Xem class name trong DOM hoặc source.
3. Nếu class có prefix bui-, ưu tiên BUI tokens và BUI theme.
4. Nếu component dùng MUI theme, kiểm tra UnifiedThemeProvider, palette và theme overrides.
5. Nếu plugin có theme API riêng, làm theo tài liệu của plugin.

Không nên dùng một CSS selector toàn cục để ghi đè tất cả component. Cách đó dễ làm hỏng trạng thái hover, disabled, focus và giao diện của plugin không liên quan.

### 2.2. Chọn cách tùy chỉnh ít xâm lấn nhất

Ưu tiên theo thứ tự:

1. Dùng theme tokens và cấu hình có sẵn.
2. Dùng extension config nếu app đã cung cấp setting.
3. Tạo theme hoặc icon extension.
4. Override extension khi cấu hình hiện có chưa đáp ứng yêu cầu.
5. Chỉ viết component/navigation hoàn toàn riêng khi thật sự cần.

Cách này giúp app giữ được khả năng nâng cấp và tương thích với plugin ecosystem.

## 3. Thiết kế design system cho DEVOPS_BACKSTAGE

Trước khi viết CSS, hãy xác định một bộ quy tắc giao diện chung. Design system không chỉ là màu chủ đạo; nó còn quy định typography, khoảng cách, đường viền, trạng thái, icon và cách phân cấp bề mặt.

### 3.1. Xác định token theo vai trò

| Nhóm token | Mục đích | Ví dụ |
| --- | --- | --- |
| Brand | Nhận diện thương hiệu và hành động chính | Primary color, logo |
| Background | Phân biệt nền ứng dụng, card và dialog | App background, neutral surfaces |
| Foreground | Màu chữ và icon | Primary text, secondary text |
| Status | Trạng thái thành công, cảnh báo, lỗi và thông tin | Success, warning, danger, info |
| Border | Phân tách bề mặt và control | Subtle border, strong border |
| Typography | Font, kích thước, weight và line height | Body, heading, monospace |
| Spacing | Khoảng cách giữa control và section | Small, medium, large |
| Shape | Bo góc, đường viền và elevation | Radius, shadow |

Tên token nên mô tả vai trò thay vì gắn với một màu cụ thể. Ví dụ primary-action dễ bảo trì hơn blue-button, vì màu thương hiệu có thể thay đổi nhưng vai trò của nút vẫn giữ nguyên.

### 3.2. Xây dựng palette có light và dark mode

Theme cần có cặp màu tương ứng cho:

- App background và surface.
- Primary/secondary text.
- Border và divider.
- Primary action và text trên primary action.
- Hover, pressed và disabled.
- Success, warning, danger và info.
- Focus ring.

Không chỉ kiểm tra màu nền và chữ ở trạng thái bình thường. Hãy kiểm tra card, menu, popover, dialog, input, tab, badge, bảng và trạng thái lỗi ở cả light và dark mode.

### 3.3. Typography cho nội dung kỹ thuật

Developer portal thường hiển thị tên Component, entity reference, code, log, YAML, URL và dữ liệu dạng bảng. Nên phân biệt:

- Font sans-serif cho nội dung và heading.
- Font monospace cho code, identifier và log.
- Heading có phân cấp rõ.
- Body text đủ lớn và line-height dễ đọc.
- Nội dung dài không bị ép thành một dòng.
- Tên entity và đường dẫn dài có cách wrap hoặc truncate hợp lý.

Không dùng font display trang trí cho nội dung kỹ thuật dài. Nếu font thương hiệu không hỗ trợ đầy đủ ký tự tiếng Việt hoặc các ký tự code, hãy có fallback font phù hợp.

## 4. Tùy chỉnh theme cho Backstage UI (BUI)

BUI dùng CSS variables và design tokens. Các component có class prefix bui-, còn thuộc tính component thường được thể hiện qua data-* attributes.

BUI được cài mặc định trong các Backstage app mới. Styles mặc định được nạp ở root của ứng dụng; nếu app chưa có package hoặc stylesheet tương ứng, hãy làm theo hướng dẫn cài đặt của phiên bản Backstage đang sử dụng.

### 4.1. Tạo file theme CSS

Tạo file:

~~~text
packages/app/src/styles.css
~~~

Ví dụ:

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

Các giá trị màu chỉ là ví dụ. Hãy kiểm tra contrast trước khi dùng thực tế. Đặc biệt, không lấy nguyên một palette light rồi đảo màu cơ học để tạo dark theme; trạng thái surface, border, disabled và text secondary cần được cân chỉnh riêng.

### 4.2. Import theme stylesheet

Import stylesheet vào app root, ví dụ trong packages/app/src/App.tsx:

~~~tsx
import './styles.css';
~~~

Nếu ứng dụng có file CSS root khác, có thể import stylesheet theme từ đó. Đảm bảo nó được nạp trong app và không bị một stylesheet khác ghi đè ngoài ý muốn.

BUI tổ chức CSS theo cascade layers: tokens, base, components, theme, utilities. Layer theme dành cho brand overrides của ứng dụng. Đặt CSS tùy chỉnh trong @layer theme giúp ghi đè component styles nhưng vẫn cho utility props như padding/margin hoạt động.

CSS đặt ngoài mọi layer có thể thắng toàn bộ layer của BUI, kể cả utilities. Tránh thêm override toàn cục ngoài layer nếu không có lý do rõ ràng.

### 4.3. Tùy chỉnh component theo class và token

Có thể thay đổi style của một component cụ thể:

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

Hãy kiểm tra class name được component công bố trong tài liệu BUI. Class name và CSS variable có thể thay đổi theo phiên bản; không dựa vào selector nội bộ không được tài liệu hóa nếu có token phù hợp.

### 4.4. Dùng surface tokens thay vì tô màu thủ công

BUI có neutral background scale từ app background tới các surface nâng cao. Ví dụ:

- Neutral 0 dùng cho app background.
- Neutral 1 dùng cho card, dialog và panel.
- Neutral 2 dùng cho nội dung nằm trên surface đã nâng.
- Các cấp tiếp theo tạo độ sâu thị giác khi component lồng nhau.

Các trạng thái hover, pressed và disabled cũng có token tương ứng. Khi dùng BUI components như Box, Flex, Grid, Card, Button và Text, ưu tiên props và token của component để màu nền, border và trạng thái tương thích với theme.

## 5. Tùy chỉnh MUI theme cho plugin legacy

Các plugin MUI cũ dùng theme object được cung cấp qua UnifiedThemeProvider. Có thể kế thừa palette mặc định để giữ các cấu hình Backstage cần thiết, sau đó điều chỉnh palette, typography và component style.

### 5.1. Tạo light và dark theme

Ví dụ packages/app/src/theme/themes.ts:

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

createBaseThemeOptions giúp giữ các giá trị mặc định cần thiết cho Backstage. createUnifiedTheme tạo theme có cấu trúc tương thích với hệ thống theme của Backstage.

Nếu thay typography, palette hoặc component overrides, hãy kiểm tra các plugin MUI đang sử dụng cùng theme đó. Không phải mọi component đều lấy màu từ cùng một token hoặc cùng một palette slot.

### 5.2. Đăng ký theme trong frontend system mới

Trong frontend system mới, custom theme được đăng ký bằng ThemeBlueprint và đóng gói trong frontend module.

Ví dụ theme MUI:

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

Sau đó thêm module vào features của createApp hoặc cài theo cơ chế feature discovery của ứng dụng.

Theme extension được thêm bên cạnh các theme mặc định. Nếu muốn thay thế hoàn toàn light/dark theme mặc định, có thể disable extension mặc định trong app-config.yaml:

~~~yaml
app:
  extensions:
    - theme:app/light: false
    - theme:app/dark: false
~~~

Chỉ disable theme mặc định sau khi theme thay thế đã được cài và kiểm tra. Nếu không, người dùng có thể mất lựa chọn theme hoặc app hiển thị không đúng mode.

### 5.3. Đăng ký theme trong ứng dụng legacy

Với ứng dụng dùng frontend system cũ, truyền theme vào createApp:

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

Nếu truyền danh sách custom themes thay cho default list, hãy bảo đảm có cả light và dark mode nếu người dùng cần chuyển đổi. Mỗi theme cần id duy nhất, title, variant và Provider phù hợp.

### 5.4. Duy trì MUI và BUI song song

Một app có thể dùng MUI theme cho plugin cũ và CSS tokens cho BUI. Vì hai hệ có nền tảng khác nhau, không phải MUI palette token nào cũng có ánh xạ một-một sang BUI token.

Có thể dùng BUI Theme Converter làm điểm khởi đầu để tạo CSS variables từ MUI theme hiện có. Kết quả là ánh xạ best-effort, cần xem lại các surface, neutral layers và trạng thái hover/pressed trước khi dùng.

## 6. Tùy chỉnh điều hướng trong frontend system mới

Frontend system mới tự khám phá page extensions và tạo navigation item dựa trên metadata của page. Plugin cung cấp page có thể tự xuất hiện trên sidebar; thường không cần thêm SidebarItem thủ công cho từng plugin.

### 6.1. Đặt title, icon và path ở page extension

Một page extension có thể khai báo title/icon làm metadata mặc định cho navigation. Cấu hình page có thể thay đổi path hoặc metadata theo khả năng mà plugin công bố.

Trước khi viết sidebar mới, hãy kiểm tra:

- Plugin đã khai báo page chưa?
- Page có title và icon rõ chưa?
- Có cần đổi path hay chỉ đổi nhãn hiển thị?
- Navigation item có bị ẩn do config không?
- Page có cần xuất hiện trong nhóm điều hướng riêng không?

Ưu tiên cấu hình page thay vì tạo lại navigation item trùng với page extension.

### 6.2. Tùy chỉnh toàn bộ sidebar bằng NavContentBlueprint

Khi cần nhóm, sắp xếp hoặc thay đổi cách hiển thị navigation, có thể override built-in app/nav extension bằng NavContentBlueprint.

Ví dụ:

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

navItems cung cấp:

- take(id): lấy một navigation item cụ thể và loại nó khỏi danh sách còn lại.
- rest(): lấy các item chưa được lấy.
- withComponent(...): chuyển metadata item thành component mà sidebar có thể render.

Ví dụ lấy Home, Catalog và Scaffolder ra vị trí riêng; phần còn lại được sắp xếp theo title. ID page phải khớp extension ID thực tế của app. Không đoán ID của plugin tùy chỉnh.

NavContentBlueprint thay thế toàn bộ navbar. Khi override, app chịu trách nhiệm render lại các thành phần cần thiết như logo, nhóm menu, divider, khu vực cuộn và item còn lại. Hãy giữ các hành vi tương tác, responsive và accessibility của sidebar.

### 6.3. Ẩn một item khác với disable page

Có hai nhu cầu khác nhau:

- Ẩn item khỏi sidebar nhưng vẫn để page có thể truy cập bằng URL hoặc link khác.
- Disable page extension để page không còn được cài trong app.

Khi dùng custom sidebar, có thể gọi nav.take('page:...') nhưng không render kết quả trước khi gọi nav.rest(). Item được lấy sẽ không xuất hiện trong phần còn lại. Nếu muốn disable page, dùng extension config tương ứng, ví dụ page:<plugin-id>: false.

Không dùng ẩn navigation để kiểm soát quyền truy cập. Nếu page chứa dữ liệu cần bảo vệ, phải dùng permission và authorization ở backend/API.

### 6.4. Tùy chỉnh nhóm navigation

Có thể tổ chức sidebar theo công việc, ví dụ:

| Nhóm | Nội dung |
| --- | --- |
| Discover | Home, Catalog, API Docs, Search |
| Build | Scaffolder, CI/CD, repository |
| Operate | Kubernetes, deployments, observability |
| Govern | Security, cost, ownership, policies |
| Documentation | TechDocs |

Không nhất thiết phải tạo đủ mọi nhóm. Chỉ thêm nhóm có nhiều chức năng liên quan và được người dùng sử dụng thường xuyên. Menu quá dài hoặc quá sâu làm tăng thời gian tìm kiếm.

### 6.5. Tùy chỉnh icon và tab của Catalog

Page và navigation item nên có title/icon nhất quán. Với entity page, frontend system mới hỗ trợ group và icon cho tab. Có thể bật icon và cấu hình group trong app-config:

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

Icon ID phải có trong IconsApi hoặc icon bundle đã cài. Nếu dùng một chuỗi icon không được đăng ký, app có thể hiển thị fallback icon.

## 7. Tùy chỉnh sidebar trong frontend system legacy

Ứng dụng legacy thường định nghĩa sidebar trong packages/app/src/components/Root/Root.tsx. Có thể sử dụng Sidebar, SidebarItem, SidebarGroup, SidebarSubmenu và các component liên quan từ @backstage/core-components.

Ví dụ submenu Catalog:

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

Đây là ví dụ rút gọn. Ứng dụng thực tế có thể cần SidebarPage, SidebarScrollWrapper, SidebarGroup, SidebarDivider, logo và các phần mặc định khác. Khi thay đổi Root sidebar, giữ lại các route và chức năng đang được plugin sử dụng.

Không áp dụng ví dụ legacy này vào app dùng frontend system mới. Với frontend system mới, hãy dùng page metadata, extension config hoặc NavContentBlueprint.

## 8. Quy tắc thiết kế navigation dễ dùng

### 8.1. Dùng nhãn mô tả công việc

Nhãn nên nói rõ người dùng sẽ làm gì hoặc xem gì:

- Catalog.
- Create Component.
- Search.
- TechDocs.
- Deployments.
- Security.

Tránh nhãn nội bộ hoặc tên nhóm mà developer mới không hiểu. Nếu plugin có tên sản phẩm riêng, có thể đặt tên menu theo mục đích sử dụng thay vì chỉ dùng tên thương hiệu.

### 8.2. Giữ số cấp điều hướng hợp lý

Nên có một cấp menu chính và một cấp submenu nếu có thể. Nếu menu cần quá nhiều tầng, hãy xem xét page tổng hợp hoặc nhóm chức năng.

Ví dụ, Catalog có thể dùng tab/group để chuyển giữa Overview, API, Docs và Dependencies thay vì tạo một mục sidebar riêng cho mọi loại entity.

### 8.3. Giữ trạng thái hiện tại rõ ràng

Người dùng cần biết:

- Page hiện tại là gì.
- Tab hiện tại là tab nào.
- Submenu nào đang mở.
- Link nào đã được chọn.
- Họ đang ở entity nào hoặc namespace nào.

Không chỉ dùng màu để biểu diễn trạng thái active. Có thể kết hợp background, border, icon, text weight và trạng thái ngữ nghĩa mà component hỗ trợ.

### 8.4. Tránh navigation item trùng lặp

Khi custom sidebar, các page plugin đã tự đăng ký navigation item. Nếu tự thêm một link riêng tới cùng page mà không lấy item khỏi nav.rest(), người dùng có thể thấy hai mục trùng nhau.

Dùng nav.take(id) để đưa item vào vị trí riêng hoặc loại item khỏi phần còn lại trước khi render danh sách.

### 8.5. Hỗ trợ mobile và màn hình nhỏ

Kiểm tra sidebar khi viewport hẹp:

- Menu có thể mở/đóng dễ dàng.
- Nội dung chính không bị che.
- Focus không biến mất sau khi đóng menu.
- Submenu không bị cắt ngoài viewport.
- Có thể thao tác bằng bàn phím và touch.
- Các control không quá nhỏ hoặc đặt quá sát nhau.
- Page content reflow mà không yêu cầu cuộn ngang không cần thiết.

Không chỉ kiểm thử trên màn hình desktop vì nhiều developer dùng laptop màn hình nhỏ hoặc cửa sổ browser chia đôi.

## 9. Accessibility cho frontend plugin

Accessibility là yêu cầu của toàn bộ trải nghiệm, không chỉ là một tùy chọn theme. WCAG 2.2 là chuẩn tham chiếu phù hợp khi thiết kế và kiểm thử Backstage.

### 9.1. Không dùng màu sắc làm tín hiệu duy nhất

Ví dụ, nếu một finding là Critical, không chỉ tô đỏ. Hãy bổ sung:

- Nhãn "Critical".
- Icon hoặc biểu tượng có ý nghĩa.
- Văn bản mô tả trạng thái.
- Link hoặc action xử lý phù hợp.

Tương tự, trạng thái active trong sidebar nên có thêm tín hiệu ngoài màu nền.

### 9.2. Contrast của chữ

Theo WCAG 2.2 mức AA:

- Chữ thông thường cần contrast ít nhất 4.5:1 với nền.
- Chữ lớn cần ít nhất 3:1.
- Logo và một số trường hợp ngoại lệ có quy định riêng.

Đo contrast cho cả light và dark theme. Không chỉ kiểm tra primary text; cần kiểm tra secondary text, disabled state, placeholder, badge, tooltip, link, tab và text trên nút.

### 9.3. Contrast của control và đồ họa

Thông tin thị giác cần thiết để nhận biết control, trạng thái hoặc đồ họa có ý nghĩa cần contrast ít nhất 3:1 với màu liền kề theo WCAG 2.2 SC 1.4.11.

Hãy kiểm tra:

- Viền input và trạng thái focus.
- Icon điều khiển.
- Checkbox/radio.
- Tab indicator.
- Biểu tượng trạng thái.
- Đường biểu đồ và thành phần đồ họa cần để hiểu dữ liệu.

### 9.4. Keyboard accessibility

Mọi chức năng cần có thể thao tác bằng bàn phím:

- Tab và Shift+Tab di chuyển qua control.
- Enter hoặc Space kích hoạt button/link theo semantics.
- Arrow keys hoạt động đúng với menu, tab, listbox hoặc widget có pattern tương ứng.
- Escape đóng popover/dialog/menu khi phù hợp.
- Focus có thể rời khỏi component, không bị keyboard trap.

Không biến một div có onClick thành button mà thiếu role, tabIndex và keyboard handling. Hãy dùng button, a hoặc component BUI/React Aria phù hợp.

### 9.5. Focus visible và focus order

Khi điều hướng bằng bàn phím, người dùng cần thấy focus đang ở đâu. Không xóa outline hoặc focus ring chỉ để giao diện trông gọn hơn.

Kiểm tra:

- Focus ring có đủ contrast với cả nền sáng và tối.
- Focus order theo đúng thứ tự nội dung và thao tác.
- Focus không bị header, sidebar hoặc dialog che hoàn toàn.
- Sau khi đóng dialog/menu, focus quay về control đã mở nó.
- Sau navigation, focus và heading giúp người dùng nhận biết trang mới.

### 9.6. Accessible name và semantics

Control phải có tên có thể xác định bằng công nghệ hỗ trợ:

- Input có label rõ.
- Icon-only button có accessible name.
- Link có nội dung mô tả đích đến.
- Menu trigger thể hiện expanded/collapsed state.
- Table có header và quan hệ hàng/cột.
- Landmark navigation có label khi trang có nhiều vùng điều hướng.
- Heading phản ánh cấu trúc nội dung.

Nếu custom component tạo menu hoặc disclosure, cần quản lý aria-expanded, aria-controls, role và keyboard behavior đúng với pattern được dùng. Không thêm ARIA tùy tiện khi native HTML đã có semantics phù hợp.

### 9.7. Screen reader

Kiểm tra nội dung mà screen reader đọc được:

- Tên page và heading chính.
- Tên menu, submenu và item đang active.
- Label của button, input và icon.
- Thông báo lỗi và trạng thái loading.
- Kết quả cập nhật sau thao tác.
- Bảng và dữ liệu có cấu trúc.
- Trạng thái dialog/popover.

Không dùng icon không có accessible name cho một thao tác quan trọng. Nội dung trang phải có thứ tự đọc hợp lý kể cả khi CSS thay đổi layout.

### 9.8. Text resize, zoom và reflow

Kiểm thử ở mức zoom 200% và viewport hẹp. Người dùng không nên mất nội dung hoặc chức năng chỉ vì tăng kích thước chữ. Nội dung thông thường cần reflow ở chiều rộng tương đương 320 CSS pixels mà không buộc cuộn ngang toàn trang, trừ các nội dung cần layout hai chiều như bảng dữ liệu đặc thù.

Với bảng rộng, cung cấp vùng cuộn riêng hoặc cách trình bày thay thế. Không làm cả app bị tràn ngang vì một cột tên Component quá dài.

### 9.9. Motion và animation

Animation có thể giúp người dùng hiểu chuyển trạng thái, nhưng cần tránh chuyển động không cần thiết. Tôn trọng prefers-reduced-motion và không dùng hiệu ứng nhấp nháy hoặc chuyển động liên tục để truyền thông tin quan trọng.

## 10. Dùng Backstage UI và React Aria cho component tương tác

BUI được thiết kế để tạo trải nghiệm nhất quán và accessible. Các component như Button, Link, Menu, Dialog, Select, Tabs, Table và Form controls có semantics và hành vi tương tác đã được xây dựng sẵn.

Khi tạo component riêng:

1. Ưu tiên dùng BUI component.
2. Dùng React Aria/React Aria Components nếu cần custom interaction.
3. Giữ design tokens của BUI cho màu, typography, spacing và focus.
4. Bổ sung label và accessible name.
5. Kiểm thử keyboard và screen reader.
6. Không tự xây menu, combobox hoặc dialog từ các div nếu component có sẵn đáp ứng yêu cầu.

BUI sử dụng React Aria cho các control tương tác, hỗ trợ keyboard navigation, focus management và ARIA attributes. Điều đó giúp giảm công việc tự triển khai accessibility, nhưng không bảo đảm toàn bộ page đạt WCAG nếu label, nội dung, contrast hoặc cấu trúc vẫn sai.

### 10.1. Ví dụ nút có nhãn

~~~tsx
import { Button } from '@backstage/ui';

export function CreateComponentButton() {
  return (
    <Button variant="primary">
      Tạo Component
    </Button>
  );
}
~~~

Nhãn mô tả hành động trực tiếp. Nếu chỉ hiển thị icon, cần accessible name thông qua API phù hợp của component.

### 10.2. Ví dụ menu có label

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

Ví dụ minh họa cấu trúc menu BUI. Kiểm tra API props và component export của phiên bản @backstage/ui đang cài trước khi áp dụng.

## 11. Thiết kế theme và navigation cho DEVOPS_BACKSTAGE

Có thể bắt đầu từ cấu trúc điều hướng theo công việc developer:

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

Đây là mô hình gợi ý. Không phải mọi mục đều cần plugin riêng hoặc phải xuất hiện ở top-level. Hãy giữ các mục người dùng thực sự sử dụng và tận dụng page/subpage của plugin để giảm độ dài sidebar.

### 11.1. Theme tokens cho nhận diện portal

Chọn một màu primary cho action chính, một neutral scale cho bề mặt và một bộ status colors nhất quán. Bảo đảm text, icon và focus ring có contrast trong cả light/dark mode.

### 11.2. Page title và icon

Dùng title theo ngôn ngữ mà developer hiểu. Icon cần nhất quán, có ý nghĩa và không thay thế hoàn toàn text label. Với các page do plugin tạo, đặt title/icon trong page extension config nếu được hỗ trợ.

### 11.3. Entity page groups

Catalog entity page có thể chia nhóm theo mục đích:

- Overview: thông tin, owner và metadata.
- Quality: code quality và security.
- Delivery: pipeline và deployment.
- Documentation: TechDocs và API contracts.
- Operations: monitoring, incidents và runbooks.

Chỉ tạo group khi có đủ tab liên quan. Một group chỉ có một tab có thể khiến giao diện phức tạp hơn mức cần thiết.

## 12. Kiểm thử theme và navigation

### 12.1. Theme visual checks

Kiểm tra từng theme ở các trạng thái:

| Thành phần | Light | Dark | Trạng thái cần kiểm tra |
| --- | --- | --- | --- |
| App background | Có | Có | Nền và vùng cuộn |
| Card/dialog | Có | Có | Surface và border |
| Primary button | Có | Có | Hover, pressed, disabled |
| Text | Có | Có | Primary, secondary, muted |
| Form control | Có | Có | Focus, error, disabled |
| Tab/menu | Có | Có | Active, hover, focus |
| Badge/status | Có | Có | Success, warning, danger, info |
| Code/log | Có | Có | Monospace và syntax highlight |

Kiểm tra thêm logo và icon trên nền sáng/tối. Logo đơn sắc có thể cần phiên bản riêng cho từng mode.

### 12.2. Navigation checks

- Mọi page quan trọng có đường dẫn từ navigation hoặc một page liên quan.
- Không có item trùng.
- Active state phản ánh đúng route.
- Submenu mở/đóng được bằng keyboard.
- Link giữ đúng route khi app chạy dưới deployment base path.
- Page title và breadcrumb phản ánh đúng ngữ cảnh.
- Sidebar không che nội dung ở viewport nhỏ.
- Người dùng có thể quay lại từ page con.
- Page bị ẩn khỏi menu vẫn có policy truy cập phù hợp.

### 12.3. Accessibility checks

- Kiểm tra contrast bằng công cụ đo màu.
- Dùng keyboard-only để thao tác toàn bộ flow.
- Kiểm tra focus ring và focus order.
- Dùng screen reader như NVDA hoặc VoiceOver.
- Kiểm tra accessible name của icon button.
- Kiểm tra heading, landmarks, table headers và form labels.
- Zoom 200% và viewport 320 CSS pixels.
- Kiểm tra reduced motion.
- Dùng axe-core, Lighthouse hoặc công cụ tương đương để tìm lỗi tự động.

Công cụ tự động có thể phát hiện nhiều lỗi phổ biến nhưng không thay thế kiểm tra thủ công. Ví dụ, công cụ có thể xác nhận button có accessible name nhưng không đánh giá nhãn đó có dễ hiểu hay không.

## 13. Quy trình triển khai thay đổi giao diện

Một quy trình có kiểm soát cho DEVOPS_BACKSTAGE:

1. Thu thập phản hồi từ developer, Platform Engineering và nhóm hỗ trợ.
2. Kiểm kê các plugin đang dùng MUI và BUI.
3. Xây design tokens cho light/dark và typography.
4. Tạo theme thử nghiệm trong môi trường development.
5. Kiểm tra các plugin có component override riêng.
6. Tổ chức navigation theo workflow và page usage.
7. Tùy chỉnh sidebar bằng extension hoặc legacy Root component phù hợp.
8. Kiểm tra WCAG 2.2 AA cho các luồng chính.
9. Chạy visual regression, keyboard, screen reader và responsive checks.
10. Thử với một nhóm developer trong staging.
11. Thu thập phản hồi và điều chỉnh.
12. Triển khai production, theo dõi lỗi UI và phản hồi.
13. Giữ lại theme/navigation cũ hoặc commit rollback cho đến khi ổn định.

Không nên thay toàn bộ palette, sidebar và page layout trong cùng một thay đổi lớn nếu không có baseline để so sánh. Tách các thay đổi giúp xác định nguyên nhân khi một plugin hoặc flow bị ảnh hưởng.

## 14. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| BUI component không nhận theme | Stylesheet chưa import hoặc token selector sai | Kiểm tra CSS import, data-theme-mode và layer theme |
| MUI plugin không đổi màu | Component dùng MUI theme hoặc override riêng | Kiểm tra UnifiedThemeProvider và palette |
| Light theme hoạt động nhưng dark theme sai | Chỉ định nghĩa token light hoặc màu hardcode | Bổ sung dark variables và kiểm tra contrast |
| CSS override không có tác dụng | CSS nằm sai cascade layer hoặc selector không đúng | Dùng @layer theme và class/token được công bố |
| Utility props bị ghi đè | CSS custom nằm ngoài mọi layer | Đặt brand overrides trong theme layer |
| Theme mới không xuất hiện trong Settings | Theme extension chưa được cài hoặc app module chưa được load | Kiểm tra ThemeBlueprint và frontend module |
| Theme mặc định biến mất | Custom theme list thay thế defaults hoặc extension mặc định bị disable | Đăng ký lại light/dark theme cần thiết |
| Sidebar không có page mới | Plugin chưa có page extension hoặc nav bị override | Kiểm tra page metadata và NavContentBlueprint |
| Navigation item bị trùng | Custom item được thêm cùng item auto-discovered | Dùng nav.take trước nav.rest |
| Item ẩn nhưng page vẫn truy cập được | Chỉ ẩn item khỏi sidebar | Kiểm tra route và authorization riêng |
| Icon không hiển thị | Icon ID chưa được đăng ký trong IconsApi | Kiểm tra icon bundle hoặc dùng icon đã có |
| Link điều hướng sai khi deploy subpath | Dùng URL hardcode hoặc bỏ qua router integration | Dùng route/link component phù hợp với app |
| Sidebar legacy mất plugin item | Root.tsx đã thay sidebar nhưng thiếu item/route | Khôi phục các SidebarItem cần thiết |
| Focus ring biến mất | CSS override đã xóa outline hoặc focus styles | Khôi phục focus-visible style và kiểm thử keyboard |
| Text khó đọc ở dark mode | Secondary text hoặc placeholder contrast thấp | Đo contrast và điều chỉnh token |
| Menu không dùng được bằng keyboard | Custom interaction thiếu focus/keyboard behavior | Dùng BUI/React Aria hoặc triển khai đúng pattern |
| Screen reader đọc menu không rõ | Thiếu label, role, state hoặc heading | Bổ sung semantics và accessible name |
| Page tràn ngang ở zoom cao | Width cố định hoặc bảng không có vùng cuộn riêng | Dùng responsive layout và kiểm tra reflow |
| Icon-only button không được nhận diện | Thiếu accessible name | Thêm label/aria-label theo component API |

### 14.1. BUI theme không áp dụng

Kiểm tra theo thứ tự:

1. @backstage/ui đã được cài nếu app yêu cầu chưa?
2. Global BUI stylesheet đã được import ở root chưa?
3. File styles.css có được import vào app không?
4. Selector có đúng [data-theme-mode='light'] hoặc [data-theme-mode='dark'] không?
5. CSS override có nằm trong @layer theme không?
6. Có CSS ngoài layer hoặc selector specificity cao hơn đang ghi đè không?

### 14.2. Theme MUI và BUI không đồng bộ

Hai hệ dùng token khác nhau. Kiểm tra component thực tế đang dùng MUI hay BUI, rồi cập nhật đúng hệ theme. BUI Theme Converter có thể giúp tạo mapping ban đầu, nhưng phải review kết quả và điều chỉnh riêng các neutral surfaces, hover và pressed states.

### 14.3. Navigation bị mất hoặc trùng

Trong frontend system mới, kiểm tra page extension và nav item auto-discovery. Nếu override toàn bộ navbar, xác minh component có render navItems.rest() và không lấy một item hai lần. Trong legacy system, kiểm tra Root.tsx và các SidebarItem.

### 14.4. Accessibility regression sau khi đổi theme

Theme có thể làm giảm contrast hoặc xóa focus ring dù component không đổi. Sau mỗi lần đổi màu, chạy lại contrast test, keyboard test và screen reader test. Kiểm tra cả trạng thái hover, focus, active, disabled và error.

## 15. Checklist production

- [ ] Xác định app đang dùng frontend system mới, legacy hay hybrid.
- [ ] Kiểm kê component/plugin dùng MUI và BUI.
- [ ] Xây design tokens theo vai trò, không hardcode màu theo component.
- [ ] Có light và dark theme phù hợp nếu hỗ trợ chuyển mode.
- [ ] BUI CSS được import tại app root.
- [ ] Brand overrides nằm trong @layer theme.
- [ ] MUI plugin dùng theme qua UnifiedThemeProvider phù hợp.
- [ ] Custom theme được đăng ký bằng cơ chế phù hợp với frontend system.
- [ ] Default theme chỉ bị disable sau khi theme thay thế hoạt động.
- [ ] Page title, icon và navigation labels rõ ràng.
- [ ] Không có navigation item trùng lặp.
- [ ] Custom sidebar giữ lại page/plugin item cần thiết.
- [ ] Ẩn navigation không được dùng thay cho authorization.
- [ ] Navigation hoạt động trên màn hình nhỏ và bằng keyboard.
- [ ] Text contrast đạt WCAG 2.2 AA.
- [ ] Non-text controls/indicators có contrast phù hợp.
- [ ] Focus indicator luôn nhìn thấy.
- [ ] Không có keyboard trap.
- [ ] Control có accessible name và label.
- [ ] Trạng thái không chỉ được phân biệt bằng màu.
- [ ] Text resize, zoom và reflow được kiểm tra.
- [ ] Reduced motion được tôn trọng.
- [ ] Kiểm tra screen reader trên các luồng chính.
- [ ] Chạy automated accessibility scan và xử lý kết quả.
- [ ] Có staging review và kế hoạch rollback.

## 16. Bài tập thực hành

DEVOPS_BACKSTAGE đang dùng giao diện mặc định. Nhóm Platform muốn áp dụng nhận diện thương hiệu, nhóm lại navigation và cải thiện accessibility.

Hãy thực hiện trên một branch thử nghiệm:

1. Xác định frontend system và plugin nào dùng MUI/BUI.
2. Tạo light/dark palette cho DEVOPS_BACKSTAGE.
3. Tạo styles.css với BUI CSS variables và @layer theme.
4. Tạo MUI theme dựa trên createUnifiedTheme cho plugin legacy.
5. Đăng ký theme bằng ThemeBlueprint nếu app dùng frontend system mới.
6. Kiểm tra lựa chọn theme xuất hiện trong Settings.
7. Đề xuất navigation theo nhóm Discover, Build, Operate và Govern.
8. Nếu app dùng frontend system mới, tạo NavContentBlueprint và dùng navItems.take/rest.
9. Nếu app legacy, cập nhật sidebar trong Root.tsx theo cấu trúc phù hợp.
10. Kiểm tra menu không có item trùng và page vẫn hoạt động.
11. Đo contrast cho text, status badge, tab, button và focus ring.
12. Kiểm tra keyboard-only, screen reader, zoom 200% và viewport hẹp.
13. Chạy axe-core/Lighthouse và xử lý các lỗi phát hiện được.
14. Mời một nhóm developer dùng thử và ghi nhận phản hồi.

**Gợi ý đối chiếu:**

- BUI dùng CSS variables; MUI plugin dùng UnifiedThemeProvider.
- Theme extension của frontend system mới được tạo bằng ThemeBlueprint.
- Navigation item có thể được tự động tạo từ page extensions.
- NavContentBlueprint thay thế toàn bộ navbar; dùng navItems.take/rest để tránh item trùng.
- Sidebar legacy được định nghĩa trong Root.tsx.
- WCAG 2.2 AA yêu cầu contrast chữ thông thường 4.5:1, chữ lớn 3:1, non-text contrast 3:1, keyboard operation và focus visible.
- Mục tiêu pointer target size tối thiểu là 24 x 24 CSS pixels theo SC 2.5.8, trừ các ngoại lệ được quy định.
- BUI/React Aria hỗ trợ accessibility nhưng vẫn cần kiểm tra toàn page.

## 17. Ghi nhớ

- Theme, navigation và accessibility là một phần của trải nghiệm developer portal.
- Backstage hiện hỗ trợ MUI và Backstage UI; cần xác định đúng hệ trước khi override.
- BUI dùng CSS tokens, data-theme-mode và cascade layer theme.
- MUI dùng createUnifiedTheme và UnifiedThemeProvider.
- Frontend system mới dùng ThemeBlueprint để cài custom theme.
- Page extensions có thể tự tạo navigation items; chỉ override toàn bộ navbar khi thật sự cần.
- NavContentBlueprint thay thế navbar và cung cấp navItems.take/rest.
- Legacy sidebar thường được tùy chỉnh trong Root.tsx.
- Navigation ẩn không đồng nghĩa page đã được bảo vệ.
- BUI và React Aria cung cấp các nền tảng accessibility, nhưng label, semantics, contrast và nội dung vẫn cần được thiết kế đúng.
- WCAG 2.2 AA là chuẩn tham chiếu cho contrast, keyboard, focus, reflow và target size.
- Kiểm thử cả light/dark, keyboard, screen reader, zoom và responsive trước production.

## Tài liệu tham khảo

1. [Backstage — Customizing Your App's UI](https://backstage.io/docs/conf/user-interface/) — kiến trúc MUI/BUI, CSS tokens, custom theme, BUI Theme Converter và MUI theme.
2. [Backstage — Customize your App's theme](https://backstage.io/docs/golden-path/create-app/custom-theme/) — tạo MUI theme và đăng ký ThemeBlueprint cho frontend system mới.
3. [Backstage — Common Extension Blueprints](https://backstage.io/docs/frontend-system/building-plugins/common-extension-blueprints/) — Page, Theme, NavContent và các extension blueprint.
4. [Backstage — App Built-in Extensions](https://backstage.io/docs/frontend-system/building-apps/built-in-extensions/) — app/nav, app/layout và extension mặc định.
5. [Backstage — Configuring Extensions](https://backstage.io/docs/frontend-system/building-apps/configuring-extensions/) — bật, tắt và cấu hình app extensions.
6. [Backstage — Customizing Your Sidebar](https://backstage.io/docs/conf/user-interface/sidebar/) — Sidebar, SidebarSubmenu và Root.tsx trong frontend system legacy.
7. [Backstage — Migrating Apps](https://backstage.io/docs/frontend-system/building-apps/migrating/) — migration từ sidebar legacy sang NavContentBlueprint và cách cài frontend module.
8. [Backstage UI — Installation and Styling](https://ui.backstage.io/get-started/installation) — global styles, CSS cascade layers, theme layer và BUIProvider.
9. [Backstage UI — Components](https://ui.backstage.io/) — component library và hướng dẫn accessibility dựa trên React Aria.
10. [W3C — Web Content Accessibility Guidelines (WCAG) 2.2](https://www.w3.org/TR/WCAG22/) — tiêu chí accessibility cấp A, AA và AAA.
11. [W3C — Contrast Minimum](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum) — contrast ratio cho text.
12. [W3C — Non-text Contrast](https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast) — contrast của control và đồ họa.
13. [W3C — Keyboard Accessible](https://www.w3.org/WAI/WCAG22/Understanding/keyboard) — khả năng thao tác bằng bàn phím.
14. [W3C — Focus Visible](https://www.w3.org/WAI/WCAG22/Understanding/focus-visible) — focus indicator cho keyboard users.
15. [W3C — Target Size Minimum](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum) — kích thước target tối thiểu trong WCAG 2.2.
