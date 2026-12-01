# Khai báo config schema cho plugin hoặc module riêng

## Mục tiêu bài học

Sau bài học này, bạn có thể:

- Giải thích vì sao một plugin hoặc module Backstage cần công bố **configuration schema** cho các giá trị mà nó sử dụng.
- Khai báo schema bằng TypeScript declaration (`config.d.ts`) hoặc JSON Schema theo chuẩn mở rộng của Backstage.
- Đăng ký schema trong `package.json` để Backstage CLI và ứng dụng có thể thu thập, hợp nhất và kiểm tra cấu hình.
- Phân biệt cấu hình chỉ dành cho backend, cấu hình có thể hiển thị ở frontend và dữ liệu nhạy cảm bằng `visibility`/`deepVisibility`.
- Kiểm tra cấu hình bằng `backstage-cli`, đọc giá trị theo kiểu dữ liệu và tổ chức hợp đồng cấu hình giữa plugin, module, nhóm nền tảng và người quản trị.

## 1. Vì sao plugin cần khai báo config schema?

Trong **DEVOPS_BACKSTAGE**, portal kết nối Software Catalog, Software Templates, TechDocs, hệ thống quản lý mã nguồn, CI/CD, monitoring và các dịch vụ nội bộ. Mỗi tích hợp thường có các tham số thay đổi theo môi trường hoặc theo tổ chức, chẳng hạn URL API, thời gian timeout, tên project mặc định, danh sách endpoint hoặc credential để gọi hệ thống ngoài.

Backstage lưu các giá trị cấu hình tĩnh trong các tệp YAML như `app-config.yaml`. Tuy nhiên, chỉ viết một khóa trong YAML chưa đủ để người vận hành biết plugin chấp nhận những trường nào, kiểu dữ liệu là gì, trường nào bắt buộc và giá trị nào được phép xuất hiện trong frontend. **Configuration schema** mô tả hợp đồng đó.

Ví dụ, nhóm nền tảng phát triển plugin nội bộ `inventory` để tra cứu hệ thống tài sản kỹ thuật. Plugin cần URL dịch vụ, timeout và token truy cập. Nếu không có schema, một người vận hành có thể viết `requestTimeoutSeconds: "15"` thay vì số `15`, đặt sai tên khóa hoặc vô tình khai báo token ở vùng có thể gửi tới trình duyệt. Schema giúp phát hiện những lỗi cấu trúc này sớm.

| Thành phần | Vai trò |
| --- | --- |
| `app-config.yaml` và các tệp cấu hình liên quan | Chứa giá trị cụ thể cho từng lần triển khai. |
| Configuration schema | Mô tả cấu trúc, kiểu dữ liệu, tính bắt buộc, mô tả và phạm vi hiển thị của giá trị. |
| Mã plugin/module | Đọc và sử dụng cấu hình trong lúc chạy, áp dụng mặc định cho trường tùy chọn và xử lý nghiệp vụ. |
| Backstage config loader và CLI | Thu thập schema từ các package, hợp nhất, nạp cấu hình và kiểm tra dữ liệu. |

Schema không thay thế tệp cấu hình và cũng không thay thế logic của plugin. Nó là hợp đồng để ứng dụng, người cài đặt và công cụ kiểm tra hiểu cùng một cấu trúc.

```mermaid
flowchart TD
    P[Package plugin hoặc module] --> M[package.json: configSchema]
    M --> S[config.d.ts hoặc schema JSON]
    S --> L[Backstage config loader]
    A[app-config.yaml và config theo môi trường] --> L
    L --> V[Hợp nhất schema và kiểm tra cấu hình]
    V --> R[Plugin / module đọc config khi chạy]
    V --> F[Frontend config đã lọc theo visibility]
```

## 2. Schema được đặt ở đâu và Backstage tìm như thế nào?

Mỗi package trong hệ sinh thái Backstage có thể đóng góp một phần schema. Package công bố điểm vào schema qua trường cấp cao nhất **`configSchema`** trong `package.json`. Trường này có thể chứa schema JSON trực tiếp hoặc đường dẫn tương đối tới một tệp schema. Các định dạng tệp được hỗ trợ gồm `.json` và `.d.ts`.

Với plugin backend, frontend plugin hoặc backend module được đóng gói thành package riêng, cách tổ chức thông dụng là đặt tệp `config.d.ts` ở thư mục gốc của package và khai báo:

```json
{
  "name": "@acme/backstage-plugin-inventory-backend",
  "files": [
    "dist",
    "config.d.ts"
  ],
  "configSchema": "config.d.ts"
}
```

`configSchema` trỏ tới tệp cần đọc; mục `files` bảo đảm `config.d.ts` được đưa vào package khi đóng gói/phát hành. Nếu bỏ quên mục này, schema có thể hoạt động trong workspace nhưng không có mặt trong package đã publish, khiến ứng dụng tiêu thụ package không nhận được hợp đồng cấu hình.

Backstage thu thập schema từ các package thuộc hệ sinh thái trong repository và các dependency liên quan, bao gồm package gốc và dependency bắc cầu. Sau đó, các phần schema được ghép thành một schema tổng để kiểm tra cấu hình của ứng dụng. Một package có thể được nhận diện qua dependency thuộc namespace `@backstage` hoặc thông qua việc công bố `configSchema`; chi tiết nhận diện có thể thay đổi theo phiên bản.

### 2.1. Schema thuộc về package sử dụng cấu hình

Nguyên tắc quan trọng là package nào yêu cầu một giá trị cấu hình thì package đó nên mô tả hợp đồng của giá trị ấy. Ví dụ:

- Backend plugin `inventory` khai báo URL API, timeout và token mà backend cần.
- Frontend plugin khai báo các tùy chọn giao diện cần được cung cấp cho trình duyệt, với `visibility: frontend` cho đúng trường được phép công khai.
- Backend module mở rộng một plugin có thể đóng góp schema cho nhánh cấu hình mà module đọc. Nhóm phát triển cần thống nhất namespace và hợp đồng với plugin chủ quản để người vận hành có một cấu trúc dễ hiểu.

Một module không nên tự tạo nhiều khóa cấp cao nhất chỉ vì nó nằm trong package riêng. Nếu module là phần mở rộng của plugin `inventory`, hãy xác định rõ các trường module sử dụng nằm trong namespace nào của plugin và bảo đảm schema, ví dụ cấu hình và mã đọc thống nhất với nhau.

Ví dụ, package backend module `sync` mở rộng plugin `inventory` có thể khai báo metadata Backstage cùng schema như sau:

```json
{
  "name": "@acme/backstage-plugin-inventory-backend-module-sync",
  "backstage": {
    "role": "backend-plugin-module",
    "pluginId": "inventory",
    "pluginPackage": "@acme/backstage-plugin-inventory-backend"
  },
  "files": ["dist", "config.d.ts"],
  "configSchema": "config.d.ts"
}
```

`pluginId` xác định plugin mà module mở rộng; `pluginPackage` chỉ ra package plugin đích theo quy ước metadata. Các trường metadata này mô tả quan hệ package/module, còn `configSchema` vẫn là điểm khai báo schema của package module. Module chỉ mở rộng plugin mà nó được thiết kế để gắn vào; khi chia sẻ namespace cấu hình, cần thống nhất đường dẫn với plugin chủ quản.

### 2.2. Chọn tên khóa có quy ước

Backstage khuyến nghị tên khóa theo `camelCase`, ví dụ `baseUrl`, `requestTimeoutSeconds`, `defaultOwner`. Tránh tạo thêm khóa cấp cao nhất nếu có thể đặt cấu hình trong nhánh đã có hoặc dùng một namespace gọn theo tên sản phẩm/tích hợp, chẳng hạn `acmeInventory`.

Nên ưu tiên object thay vì array cho các tập cấu hình cần ghi đè từng phần. Các object có thể được merge theo nhánh, còn array thường được thay thế như một giá trị hoàn chỉnh khi hợp nhất cấu hình. Ví dụ, bản staging có thể chỉ thay `endpoints.catalog` mà vẫn giữ các endpoint khác nếu cấu trúc được thiết kế thành object.

## 3. Khai báo schema bằng TypeScript `config.d.ts`

Định dạng TypeScript là cách thuận tiện để mô tả cấu hình bằng interface, đồng thời viết mô tả và visibility ngay cạnh thuộc tính. Tệp `.d.ts` phải export một kiểu/interface có tên **`Config`** để công cụ Backstage trích xuất schema.

Giả sử plugin nội bộ `inventory` cần cấu hình như sau:

```text
acmeInventory
├── baseUrl                    string, bắt buộc nếu bật cấu hình plugin
├── requestTimeoutSeconds      number, tùy chọn
├── defaultOwner               string, tùy chọn
├── uiTitle                    string, chỉ dùng ở frontend
└── apiToken                   string, secret chỉ dùng ở backend
```

Tạo `config.d.ts` tại thư mục gốc package:

```ts
export interface Config {
  acmeInventory?: {
    /**
     * Base URL của dịch vụ Inventory.
     * Ví dụ: https://inventory.example.internal/api
     */
    baseUrl: string;

    /**
     * Thời gian chờ request tính bằng giây; cần là số dương.
     */
    requestTimeoutSeconds?: number;

    /** Nhóm sở hữu mặc định cho entity do tích hợp tạo ra. */
    defaultOwner?: string;

    /**
     * Tiêu đề hiển thị trên trang Inventory.
     * @visibility frontend
     */
    uiTitle?: string;

    /**
     * Token backend sử dụng để gọi dịch vụ Inventory.
     * @visibility secret
     */
    apiToken: string;
  };
}
```

Trong ví dụ:

- `acmeInventory?` cho biết toàn bộ tích hợp là tùy chọn. Một ứng dụng chưa cài plugin hoặc chưa bật tích hợp có thể không khai báo nhánh này.
- Khi nhánh `acmeInventory` xuất hiện, `baseUrl` và `apiToken` là thuộc tính bắt buộc vì chúng không có dấu `?`.
- `requestTimeoutSeconds` và `defaultOwner` là tùy chọn; code đọc cấu hình cần có giá trị mặc định phù hợp nếu không có giá trị trong YAML.
- `@visibility frontend` cho phép `uiTitle` xuất hiện trong cấu hình frontend.
- `@visibility secret` đánh dấu `apiToken` là dữ liệu nhạy cảm, chỉ dành cho backend và được xử lý thận trọng hơn ở một số ngữ cảnh như log/hiển thị cấu hình.

Các JSDoc tag như `@visibility` và `@deepVisibility` là annotation để công cụ chuyển interface thành schema. Các ràng buộc số nâng cao có thể được mô tả trực tiếp bằng JSON Schema. Annotation không thay thế kiểu TypeScript và không tự thực thi logic nghiệp vụ trong plugin.

### 3.1. Đăng ký schema trong package metadata

Sau khi tạo `config.d.ts`, cập nhật `package.json` của đúng package:

```json
{
  "name": "@acme/backstage-plugin-inventory-backend",
  "files": [
    "dist",
    "config.d.ts"
  ],
  "configSchema": "config.d.ts"
}
```

Nếu package đã có `name`, `files`, scripts, dependencies hoặc metadata khác, chỉ bổ sung `config.d.ts` vào danh sách `files` và thêm trường `configSchema`. Không thay toàn bộ `package.json` bằng đoạn minh họa.

Sau khi đóng gói, kiểm tra package thực sự chứa tệp schema. Khi phát triển trong monorepo, hãy kiểm tra cả cấu hình package build/pack và nội dung package phát hành, bởi một schema chỉ tồn tại trong thư mục làm việc nhưng bị loại khỏi package sẽ không giúp ứng dụng cài plugin.

### 3.2. Ràng buộc và giá trị mặc định

Schema có thể mô tả kiểu và các ràng buộc dữ liệu phù hợp với JSON Schema, ví dụ `minimum`, `maximum`, `minLength`, `pattern` hoặc `enum` tùy dạng khai báo. Dùng chúng cho điều kiện cấu trúc có thể kiểm tra tĩnh.

Không nên coi schema là nơi thực thi mọi quy tắc nghiệp vụ. Chẳng hạn schema có thể yêu cầu `requestTimeoutSeconds` là số dương, nhưng việc endpoint có truy cập được hay người dùng có quyền gọi API phải được kiểm tra ở runtime và hệ thống đích.

Tương tự, schema không tự điền giá trị mặc định vào ứng dụng. Với trường tùy chọn, code nên xác định default một cách rõ ràng:

```ts
const timeoutSeconds =
  config.getOptionalNumber('acmeInventory.requestTimeoutSeconds') ?? 15;
```

Giá trị `15` trong ví dụ là quyết định của plugin. Nếu tổ chức muốn thay đổi theo môi trường, có thể khai báo nó trong `app-config.yaml` thay vì buộc người dùng phải sửa mã nguồn.

## 4. Khai báo schema bằng JSON Schema

Nếu nhóm muốn làm việc trực tiếp với JSON Schema hoặc tự động sinh schema từ một nguồn khác, có thể đặt tệp `config.schema.json` tại thư mục gốc package và trỏ `configSchema` tới tệp đó. Tệp JSON nên khai báo meta-schema của Backstage:

```json
{
  "$schema": "https://backstage.io/schema/config-v1",
  "type": "object",
  "properties": {
    "acmeInventory": {
      "type": "object",
      "description": "Cấu hình tích hợp Inventory của Acme",
      "properties": {
        "baseUrl": {
          "type": "string",
          "description": "Base URL của dịch vụ Inventory"
        },
        "requestTimeoutSeconds": {
          "type": "integer",
          "minimum": 1,
          "description": "Timeout request tính bằng giây"
        },
        "uiTitle": {
          "type": "string",
          "description": "Tiêu đề hiển thị trên giao diện",
          "visibility": "frontend"
        },
        "apiToken": {
          "type": "string",
          "description": "Token gọi API từ backend",
          "visibility": "secret"
        }
      },
      "required": ["baseUrl", "apiToken"]
    }
  }
}
```

Trong `package.json`, thay đường dẫn schema tương ứng:

```json
{
  "files": ["dist", "config.schema.json"],
  "configSchema": "config.schema.json"
}
```

Schema JSON sử dụng JSON Schema Draft-07 cùng các từ khóa mở rộng của Backstage như `visibility` và `deepVisibility`. Trường `required` liệt kê thuộc tính bắt buộc trong object; `minimum` giới hạn giá trị số; `description` cung cấp mô tả cho công cụ và tài liệu cấu hình.

**Chỉ chọn một nguồn schema cho mỗi package.** Nếu đã khai báo `configSchema: "config.d.ts"`, không cần đồng thời tạo một schema JSON khác cho cùng package rồi khai báo chồng chéo. TypeScript phù hợp với nhóm muốn duy trì interface/JSDoc; JSON Schema phù hợp với quy trình quản lý schema thuần JSON hoặc sinh tự động.

## 5. Visibility: cấu hình nào được phép tới frontend?

Schema Backstage có ba mức `visibility` chính:

| Giá trị | Phạm vi | Trường hợp sử dụng |
| --- | --- | --- |
| `backend` | Chỉ backend; đây là mặc định nếu không khai báo. | URL nội bộ, timeout, tham số kết nối và tùy chọn chỉ server cần. |
| `frontend` | Có thể được cung cấp cho cả frontend và backend. | Tiêu đề, nhãn, URL công khai hoặc tùy chọn giao diện không nhạy cảm. |
| `secret` | Chỉ backend và có thể được loại khỏi một số ngữ cảnh ghi log/hiển thị cấu hình. | Token, mật khẩu, client secret hoặc credential cần bảo vệ. |

### 5.1. `@visibility` áp dụng cho thuộc tính được đánh dấu

Trong TypeScript, annotation được đặt trong JSDoc của thuộc tính:

```ts
export interface Config {
  inventoryUi: {
    /** @visibility frontend */
    title: string;
  };

  inventoryBackend: {
    /** Mặc định backend-only */
    apiBaseUrl: string;
  };
}
```

`title` được đưa vào cấu hình frontend; `apiBaseUrl` chỉ dành cho backend. Nếu đánh dấu `@visibility frontend` trên một thuộc tính có kiểu object, annotation thông thường chỉ áp dụng cho chính thuộc tính đó. Những thuộc tính con không được đánh dấu có thể không được đưa vào frontend như người viết mong đợi; vì vậy cần hiểu rõ phạm vi trước khi đánh dấu một object phức tạp.

### 5.2. `@deepVisibility` áp dụng đệ quy

Khi một object có nhiều trường con cần cùng phạm vi, sử dụng `@deepVisibility`:

```ts
export interface Config {
  backend: {
    /**
     * Tất cả trường con của credentials đều là secret.
     * @deepVisibility secret
     */
    credentials: {
      clientId: string;
      clientSecret: string;
      accessToken: string;
    };
  };
}
```

`@deepVisibility secret` áp dụng từ thuộc tính `credentials` xuống các trường con. Điều này tránh việc một trường mới được thêm vào object credential vô tình mang visibility mặc định. Với object cần hiển thị frontend, chỉ dùng `deepVisibility frontend` khi **mọi trường con** đều thực sự an toàn để công khai.

### 5.3. Visibility không phải cơ chế mã hóa secret

Đánh dấu `secret` giúp Backstage biết phạm vi và cách xử lý nhạy cảm của trường cấu hình. Nó **không mã hóa giá trị trong YAML**, không tự tạo secret store và không thay thế phân quyền ở hệ thống ngoài. Secret vẫn phải được cấp từ môi trường hoặc hệ thống quản lý secret, giới hạn người có quyền đọc, tránh đưa vào log và luân chuyển theo chính sách.

Ví dụ, không ghi token thật trực tiếp vào `app-config.yaml`:

```yaml
acmeInventory:
  baseUrl: https://inventory.example.internal/api
  requestTimeoutSeconds: 15
  defaultOwner: group:default/platform
  uiTitle: Inventory của tổ chức
  apiToken:
    $env: ACME_INVENTORY_TOKEN
```

Ở đây `$env` yêu cầu config loader lấy nội dung từ biến môi trường `ACME_INVENTORY_TOKEN`. Schema vẫn mô tả `apiToken` là chuỗi; cơ chế include chỉ cung cấp giá trị lúc nạp cấu hình. Máy chạy backend và pipeline triển khai phải được cấp biến môi trường này thông qua cơ chế secret phù hợp.

Một cách tổ chức thường gặp là để giá trị không nhạy cảm trong `app-config.yaml`, còn giá trị local/secret trong `app-config.local.yaml` hoặc nguồn cấu hình bảo mật của môi trường. Tệp local cần được loại khỏi version control theo chính sách repository. Khi triển khai, không giả định biến môi trường có sẵn chỉ vì máy phát triển đã cấu hình nó.

### 5.4. Xung đột visibility khi nhiều package đóng góp schema

Schema được hợp nhất từ nhiều package. Nếu hai package cùng mô tả một đường dẫn cấu hình nhưng khai báo visibility mâu thuẫn, chẳng hạn package này coi trường là `frontend` còn package khác coi cùng trường là `secret`, quá trình hợp nhất có thể báo lỗi. Đây là xung đột hợp đồng cần được giải quyết ở thiết kế package, không nên cố vượt qua bằng cách đổi cấu hình YAML.

## 6. Plugin và module đọc cấu hình như thế nào?

Schema xác định hợp đồng và giúp kiểm tra cấu hình. Mã chạy vẫn cần đọc các giá trị thông qua Config API, vốn có kiểm tra kiểu và tạo thông báo lỗi khi trường bắt buộc bị thiếu hoặc có kiểu không đúng.

### 6.1. Backend plugin sử dụng `rootConfig`

Với backend system hiện đại, plugin có thể khai báo dependency `coreServices.rootConfig` trong `registerInit`:

```ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';

export const inventoryPlugin = createBackendPlugin({
  pluginId: 'inventory',
  register(env) {
    env.registerInit({
      deps: {
        config: coreServices.rootConfig,
      },
      async init({ config }) {
        const baseUrl = config.getString('acmeInventory.baseUrl');
        const apiToken = config.getString('acmeInventory.apiToken');
        const timeoutSeconds =
          config.getOptionalNumber('acmeInventory.requestTimeoutSeconds') ?? 15;

        // Khởi tạo client Inventory bằng các giá trị đã đọc.
        // Không ghi apiToken vào log.
        void baseUrl;
        void apiToken;
        void timeoutSeconds;
      },
    });
  },
});
```

Ví dụ này giả định nhánh `acmeInventory` đã được cung cấp khi plugin khởi tạo. `getString()` yêu cầu giá trị phải tồn tại và là chuỗi; `getOptionalNumber()` trả về `undefined` nếu không có giá trị nhưng vẫn kiểm tra kiểu khi giá trị xuất hiện. Toán tử `?? 15` áp dụng mặc định trong code.

Trong backend module, module cũng có thể nhận `coreServices.rootConfig` làm dependency khi đăng ký khởi tạo. Nếu module mở rộng plugin hiện có, hãy đọc nhánh cấu hình mà plugin và module đã thống nhất. Không tạo thêm một Config API riêng chỉ để đọc YAML.

### 6.2. Frontend plugin chỉ đọc trường có visibility phù hợp

Frontend plugin sử dụng `configApiRef` từ `@backstage/core-plugin-api`:

```tsx
import { configApiRef, useApi } from '@backstage/core-plugin-api';

export const InventoryHeader = () => {
  const config = useApi(configApiRef);
  const title =
    config.getOptionalString('acmeInventory.uiTitle') ?? 'Inventory';

  return <h1>{title}</h1>;
};
```

`uiTitle` cần được đánh dấu `@visibility frontend` trong schema của package đóng góp trường đó. Nếu quên annotation, mặc định là backend-only và frontend không nhận được giá trị này. **Không đọc `apiToken` ở frontend**; credential phải ở backend, nơi thực hiện request tới hệ thống ngoài.

### 6.3. Required và optional phải thống nhất giữa schema và code

| Schema | Cách đọc thường dùng | Hành vi |
| --- | --- | --- |
| Thuộc tính bắt buộc, ví dụ `baseUrl: string` | `getString('...')` | Lỗi nếu thiếu hoặc sai kiểu. |
| Thuộc tính tùy chọn, ví dụ `requestTimeoutSeconds?: number` | `getOptionalNumber('...') ?? 15` | Dùng mặc định nếu thiếu; lỗi nếu có nhưng sai kiểu. |
| Thuộc tính secret bắt buộc | `getString('...')` ở backend | Yêu cầu secret đã được nạp; không log giá trị. |
| Thuộc tính frontend tùy chọn | `getOptionalString('...')` qua Config API frontend | Chỉ đọc được khi schema cho phép visibility frontend. |

Nếu schema cho phép bỏ trống nhưng code luôn gọi getter bắt buộc, ứng dụng vẫn có thể dừng khi khởi động. Ngược lại, nếu schema yêu cầu trường nhưng ví dụ cấu hình không cung cấp nó, `config:check` sẽ phát hiện trước khi triển khai. Hãy thiết kế schema, tệp cấu hình mẫu và code đọc cùng một hợp đồng.

## 7. Kiểm tra schema và cấu hình bằng Backstage CLI

Sau khi thêm schema, hãy chạy kiểm tra từ thư mục gốc Backstage app, nơi có `package.json` và cấu hình ứng dụng.

### 7.1. Kiểm tra toàn bộ cấu hình

```bash
yarn backstage-cli config:check
```

Lệnh này nạp cấu hình mặc định và kiểm tra các giá trị với schema được thu thập từ package trong repository. Để yêu cầu kiểm tra nghiêm ngặt, bao gồm cả khóa không được schema nhận diện:

```bash
yarn backstage-cli config:check --strict
```

Khi cần kiểm tra một package cụ thể, có thể dùng `--package` với tên package:

```bash
yarn backstage-cli config:check --strict --package @acme/backstage-plugin-inventory-backend
```

Nếu muốn kiểm tra nhiều tệp cấu hình ngoài mặc định, truyền rõ từng tệp bằng `--config`:

```bash
yarn backstage-cli config:check --strict \
  --config app-config.yaml \
  --config app-config.staging.yaml
```

Khi đã truyền `--config`, cần liệt kê cả tệp cơ sở mà bạn muốn nạp. Không giả định rằng `app-config.yaml` tự động được ghép thêm nếu đã chỉ định một danh sách cấu hình riêng.

### 7.2. Xem cấu hình frontend được phép nhận

```bash
yarn backstage-cli config:print --frontend
```

Lệnh này giúp kiểm tra phần cấu hình đã được lọc cho frontend. Nếu trường `uiTitle` không xuất hiện, hãy kiểm tra schema có `@visibility frontend` hay chưa, package có được thu thập schema hay không và các tệp cấu hình có cung cấp giá trị không.

Khi in cấu hình trong CI hoặc chia sẻ log, không dùng tùy chọn hiển thị secret trừ khi có quy trình kiểm soát chặt chẽ. Kết quả lệnh có thể chứa thông tin nội bộ; hãy coi log cấu hình là dữ liệu cần bảo vệ.

### 7.3. Xuất schema đã hợp nhất

```bash
yarn --silent backstage-cli config:schema --format=json
```

Lệnh này xuất schema tổng hợp từ các package được phát hiện. `--silent` giúp loại thông báo phụ của Yarn khi muốn pipe kết quả JSON sang công cụ khác. Có thể giới hạn theo package bằng `--package` nếu cần điều tra phần schema của một package.

### 7.4. Mở tài liệu cấu hình tại chỗ

```bash
yarn backstage-cli config:docs
```

Lệnh này mở tài liệu tham chiếu schema của ứng dụng local, giúp người tích hợp xem khóa nào được hỗ trợ, mô tả và phạm vi sử dụng. Đây là cách hữu ích để rà soát cấu hình trước khi bàn giao portal cho nhóm ứng dụng hoặc người quản trị.

### 7.5. Đưa kiểm tra vào quy trình review

Trong CI, nên chạy `config:check --strict` cùng các bước build/lint phù hợp. Review cần xác nhận:

- Schema mới nằm trong package đúng và được đưa vào gói phát hành.
- Cấu hình mẫu và cấu hình theo môi trường tuân theo schema.
- Các trường secret được đánh dấu đúng và không lộ ra frontend/log.
- Code đọc required/optional khớp với schema.
- Không có xung đột khi hợp nhất schema từ plugin và module.

Lệnh kiểm tra schema không chứng minh API bên ngoài đang hoạt động, token còn hiệu lực hay người dùng có quyền truy cập. Những điều đó cần kiểm thử tích hợp và kiểm soát ở runtime.

## 8. Các lỗi thường gặp khi khai báo config schema

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `config:check` báo khóa không được nhận diện khi dùng `--strict` | Package chưa được phát hiện, thiếu `configSchema`, sai đường dẫn hoặc tên khóa không khớp. | Kiểm tra `package.json`, vị trí `config.d.ts`/JSON và tên nhánh YAML. |
| Schema hoạt động trong workspace nhưng mất khi cài package đã publish | Tệp schema chưa được khai báo trong `package.json.files` hoặc package phát hành không chứa tệp. | Kiểm tra gói đã pack/publish và thêm tệp schema vào danh sách `files`. |
| Trình tạo schema không nhận `Config` | `.d.ts` không export một interface/type tên `Config`, hoặc cú pháp/annotation không được hỗ trợ. | Kiểm tra tên export, định dạng TypeScript declaration và JSDoc theo tài liệu Backstage. |
| `Expected number` nhưng YAML đang ghi `"15"` | Giá trị số được đặt trong dấu nháy nên trở thành chuỗi. | Đổi thành `15` nếu schema yêu cầu number/integer; không dựa vào ép kiểu ngầm. |
| Thiếu trường bắt buộc khi khởi động | Schema/code yêu cầu trường nhưng config môi trường chưa cấp giá trị. | Bổ sung giá trị qua nguồn cấu hình hoặc thay đổi thiết kế thành optional kèm default rõ ràng. |
| Frontend không đọc được một trường | Thuộc tính mặc định là `backend`, chưa có `@visibility frontend`, hoặc schema package chưa được thu thập. | Kiểm tra annotation, schema tổng và kết quả `config:print --frontend`. |
| Frontend không nhận các trường con của object | Đánh dấu `@visibility frontend` ở object cha nhưng chưa xác định visibility cho các thuộc tính con. | Đánh dấu đúng leaf field hoặc dùng `@deepVisibility frontend` khi toàn bộ object an toàn. |
| Cảnh báo/xung đột visibility giữa các package | Nhiều schema khai báo cùng đường dẫn với phạm vi mâu thuẫn, đặc biệt `frontend` và `secret`. | Thống nhất chủ sở hữu hợp đồng và sửa schema tại package chịu trách nhiệm. |
| Code gọi `getString()` nhưng cấu hình thiếu | Code đang coi một trường tùy chọn là bắt buộc. | Chuyển sang `getOptionalString()` và default hợp lý, hoặc khai báo trường bắt buộc và cấp giá trị ở mọi môi trường. |
| Secret xuất hiện trong cấu hình hoặc log | Thiếu `visibility: secret`, in toàn bộ config hoặc đưa credential vào YAML đã commit. | Đánh dấu secret, nạp từ secret store/environment, giới hạn log và rà soát quyền truy cập. |

### 8.1. Cách khoanh vùng lỗi theo lớp

Khi `config:check` thất bại, phân biệt bốn lớp để tìm nguyên nhân:

1. **Phát hiện package:** Backstage có nhìn thấy package chứa schema không? Kiểm tra dependency, package metadata và vị trí làm việc.
2. **Đọc schema:** `configSchema` có trỏ đúng tệp, tệp có cú pháp hợp lệ và export đúng `Config` không?
3. **Hợp nhất schema:** Có nhiều package khai báo cùng đường dẫn với kiểu hoặc visibility không tương thích không?
4. **Kiểm tra giá trị:** YAML có đúng tên khóa, kiểu dữ liệu, trường bắt buộc và nguồn biến môi trường không?

Nếu `config:check` thành công nhưng plugin lỗi khi chạy, kiểm tra tiếp lớp đọc config và kết nối hệ thống ngoài. Schema chỉ xác nhận hình dạng dữ liệu; nó không xác minh endpoint, DNS, TLS, token hoặc quyền API.

## 9. Nguyên tắc thiết kế schema bền vững

### 9.1. Chỉ đưa vào config những gì thực sự cần thay đổi theo môi trường

Không biến mọi hằng số của plugin thành cấu hình. Nếu một lựa chọn là chi tiết triển khai cố định, không cần cho người vận hành tùy chỉnh và không thay đổi theo môi trường, có thể phù hợp hơn khi giữ trong API hoặc code. Static config nên dành cho những giá trị mà tổ chức cần thay đổi giữa local, staging và production mà không sửa mã.

### 9.2. Tổ chức namespace và ownership rõ ràng

Sử dụng một namespace gọn, có ý nghĩa cho tích hợp. Tránh tạo các khóa cấp cao nhất chung chung như `token`, `url` hoặc `settings` vì dễ xung đột khi ứng dụng cài thêm plugin. Ví dụ `acmeInventory.baseUrl` cho biết rõ nhánh nào thuộc tích hợp Inventory.

Với backend module mở rộng plugin khác, thống nhất với nhóm sở hữu plugin về nhánh cấu hình và tài liệu. Schema có thể đến từ nhiều package nhưng người vận hành cần một hợp đồng nhất quán, không phải đoán module nào đọc khóa nào.

### 9.3. Ưu tiên object cho cấu hình có thể ghi đè

Ví dụ:

```yaml
acmeInventory:
  endpoints:
    catalog:
      baseUrl: https://catalog.example.internal
      timeoutSeconds: 10
    build:
      baseUrl: https://build.example.internal
      timeoutSeconds: 30
```

Cấu trúc object giúp tệp staging chỉ cần ghi đè nhánh `endpoints.build.timeoutSeconds` nếu cơ chế merge cho phép, trong khi giữ các giá trị còn lại. Với array, khi hợp nhất cấu hình, toàn bộ array có thể bị thay thế; do đó hãy chọn cấu trúc dựa trên nhu cầu override, không chỉ dựa trên cách dữ liệu được hiển thị.

### 9.4. Mô tả trường cho người vận hành

Một schema tốt giải thích ý nghĩa, đơn vị và điều kiện của trường. Ví dụ `requestTimeoutSeconds` rõ hơn `timeout`; mô tả nên cho biết đây là số giây, có giá trị tối thiểu nào và ảnh hưởng tới request nào. Dùng `enum` khi chỉ có tập lựa chọn hợp lệ; dùng `minimum`/`maximum` khi giới hạn số có ý nghĩa. Tránh mô tả chỉ lặp lại tên thuộc tính.

### 9.5. Thiết kế secret theo nguyên tắc đặc quyền tối thiểu

- Đặt credential ở backend, đánh dấu `secret` hoặc `deepVisibility secret` phù hợp.
- Lấy giá trị từ secret manager, environment hoặc nguồn được tổ chức phê duyệt.
- Không đưa token vào entity Catalog, TechDocs, template output công khai hoặc log lỗi.
- Cấp token với scope tối thiểu mà plugin cần; có quy trình rotate và revoke.
- Rà soát các trang/plugin hiển thị cấu hình để bảo đảm secret không bị đưa ra người dùng không có thẩm quyền.

### 9.6. Duy trì tương thích khi thay đổi schema

Schema là hợp đồng giữa plugin và người triển khai. Khi đổi tên khóa hoặc chuyển kiểu dữ liệu, hãy xem đó là thay đổi có thể ảnh hưởng người dùng:

- Ưu tiên bổ sung trường optional trước, triển khai code hỗ trợ cả cấu hình cũ và mới trong giai đoạn chuyển đổi.
- Nếu bỏ trường cũ, thông báo rõ, cập nhật ví dụ cấu hình và hướng dẫn migration.
- Không âm thầm đổi `string` thành `number` hoặc chuyển visibility từ `backend` sang `frontend` mà không đánh giá tác động.
- Thêm kiểm tra `config:check --strict` vào CI để phát hiện cấu hình cũ không còn hợp lệ.

## 10. Bài thực hành: khai báo schema cho plugin Inventory

### Đề bài

Bạn là thành viên nhóm nền tảng của **DEVOPS_BACKSTAGE**. Nhóm đang xây dựng backend plugin `inventory` để lấy thông tin tài sản kỹ thuật từ một API nội bộ. Hãy khai báo schema cho các trường `baseUrl`, `requestTimeoutSeconds`, `defaultOwner`, `uiTitle` và `apiToken`, đăng ký schema trong `package.json`, rồi kiểm tra cấu hình bằng Backstage CLI.

Không sử dụng token thật trong bài tập. Dùng biến môi trường minh họa và giá trị URL giả định.

### Bước 1. Tạo `config.d.ts`

```ts
export interface Config {
  acmeInventory?: {
    baseUrl: string;
    requestTimeoutSeconds?: number;
    defaultOwner?: string;

    /** @visibility frontend */
    uiTitle?: string;

    /** @visibility secret */
    apiToken: string;
  };
}
```

Đảm bảo tệp nằm ở thư mục gốc package backend plugin.

### Bước 2. Đăng ký schema

Thêm vào `package.json` hiện tại:

```json
{
  "files": ["dist", "config.d.ts"],
  "configSchema": "config.d.ts"
}
```

Nếu `files` đã có các mục khác, giữ nguyên chúng và chỉ bổ sung `config.d.ts`.

### Bước 3. Cung cấp cấu hình mẫu

Trong `app-config.local.yaml` hoặc tệp local phù hợp:

```yaml
acmeInventory:
  baseUrl: https://inventory.example.internal/api
  requestTimeoutSeconds: 15
  defaultOwner: group:default/platform
  uiTitle: Inventory
  apiToken:
    $env: ACME_INVENTORY_TOKEN
```

Đảm bảo môi trường local có biến `ACME_INVENTORY_TOKEN` với giá trị giả lập an toàn. Không commit token hoặc tệp chứa secret.

### Bước 4. Kiểm tra schema và cấu hình

Từ thư mục gốc Backstage app, chạy:

```bash
yarn backstage-cli config:check --strict
yarn backstage-cli config:print --frontend
yarn --silent backstage-cli config:schema --format=json
```

Xác nhận `acmeInventory.uiTitle` được hiển thị trong phần frontend, trong khi `apiToken` không xuất hiện ở đó. Nếu plugin package chưa được cài vào app hoặc chưa được nhận diện trong workspace, cần kiểm tra dependency/package discovery trước khi kết luận schema sai.

### Bước 5. Đọc giá trị trong backend

Trong backend plugin hoặc module, đọc `baseUrl`, `apiToken` bằng getter bắt buộc và timeout bằng getter tùy chọn kèm default. Không ghi token vào log. Đối chiếu các đường dẫn trong code với YAML và schema.

### Tiêu chí hoàn thành

- [ ] Package có `config.d.ts` export interface `Config`.
- [ ] `package.json` khai báo `configSchema` và đóng gói tệp schema.
- [ ] Schema thể hiện đúng required/optional và kiểu dữ liệu.
- [ ] `uiTitle` có visibility frontend; `apiToken` có visibility secret.
- [ ] Cấu hình mẫu dùng `$env` để nạp token, không chứa token thật.
- [ ] `config:check --strict` hoàn tất thành công.
- [ ] `config:print --frontend` chỉ hiển thị trường được phép công khai.
- [ ] Backend code đọc cấu hình theo đúng kiểu và không ghi secret vào log.

### Câu hỏi tự kiểm tra

**1. Vì sao phải khai báo `configSchema` trong `package.json`?**

Đây là điểm vào để Backstage tìm schema của package. Nếu không có khai báo này, schema trong tệp có thể không được thu thập để hợp nhất và kiểm tra cấu hình.

**2. Vì sao `config.d.ts` cần nằm trong `files`?**

Vì package đã phát hành cần mang theo tệp schema để ứng dụng tiêu thụ plugin có thể thu thập nó. Chỉ có tệp trong workspace không bảo đảm tệp sẽ được đóng gói.

**3. `visibility: secret` có mã hóa token trong YAML không?**

Không. Visibility xác định phạm vi sử dụng và cách xử lý cấu hình trong Backstage. Token vẫn cần được nạp từ secret store/environment và bảo vệ bằng quyền truy cập phù hợp.

**4. Vì sao frontend không đọc được `apiToken`?**

Đó là hành vi đúng: token được đánh dấu secret nên chỉ backend được phép sử dụng. Frontend chỉ nhận những trường có visibility frontend.

**5. `config:check` thành công có chứng minh API Inventory hoạt động không?**

Không. Lệnh chỉ kiểm tra cấu hình với schema. Cần kiểm tra kết nối, TLS, token và quyền ở bước kiểm thử tích hợp/runtime.

## Tài liệu tham khảo

- [Defining Configuration for your Plugin](https://backstage.io/docs/conf/defining/): khai báo schema TypeScript/JSON, `configSchema`, visibility và kiểm tra.
- [Static Configuration in Backstage](https://backstage.io/docs/conf/): cách cấu hình được thu thập và sử dụng giữa frontend/backend.
- [Reading Backstage Configuration](https://backstage.io/docs/conf/reading/): Config API, getter bắt buộc/tùy chọn và cách truy cập trong frontend/backend plugin.
- [Writing Backstage Configuration Files](https://backstage.io/docs/conf/writing/): cách tổ chức file, merge config và nạp giá trị qua `$env`/`$file`.
- [Config Module](https://backstage.io/docs/tooling/cli/module-config/): các lệnh `config:check`, `config:print`, `config:schema` và `config:docs`.
- [Building Backend Plugins and Modules](https://backstage.io/docs/backend-system/building-plugins-and-modules/index/): sử dụng `coreServices.rootConfig` trong backend plugin/module.
- [Package Metadata](https://backstage.io/docs/tooling/package-metadata/): vai trò package, `pluginId`, `pluginPackage` và `configSchema`.

## Kết luận

Khai báo config schema là bước biến các khóa YAML thành một hợp đồng rõ ràng giữa plugin/module và người vận hành Backstage. Package công bố schema qua `configSchema`; schema mô tả kiểu, trường bắt buộc, nội dung và visibility; config loader hợp nhất schema từ các package; CLI kiểm tra giá trị trước khi chạy; plugin/module đọc cấu hình qua Config API. Với portal DEVOPS_BACKSTAGE, quy trình này giúp tích hợp Catalog, Templates, TechDocs và công cụ DevOps có thể cấu hình theo môi trường, dễ review và hạn chế rò rỉ credential.
