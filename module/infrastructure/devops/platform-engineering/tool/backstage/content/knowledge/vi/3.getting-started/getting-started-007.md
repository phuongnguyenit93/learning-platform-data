# Kiểm tra TypeScript, lint và bài kiểm thử có sẵn trong Backstage

## 1. Mục tiêu của bước kiểm tra

Sau khi khởi tạo và chạy được một ứng dụng Backstage, bước tiếp theo là **xác nhận mã nguồn có thể được kiểm tra và kiểm thử một cách lặp lại**. Một trang web mở được trên trình duyệt chưa chứng minh rằng các package trong monorepo đều biên dịch đúng, các quy ước mã nguồn được tuân thủ, hay plugin có hành vi đúng khi gặp dữ liệu và lỗi thực tế.

Trong module **DEVOPS_BACKSTAGE**, chúng ta xây dựng cổng thông tin lập trình viên tích hợp **Software Catalog**, metadata sở hữu, **Software Templates**, **TechDocs**, các plugin DevOps và quản lý danh tính. Một sai sót TypeScript, lint hoặc test ở bất kỳ lớp nào cũng có thể làm gián đoạn trải nghiệm tự phục vụ, từ trang Catalog, quá trình tạo service cho đến các API tích hợp backend.

Ba nhóm kiểm tra phục vụ những mục đích khác nhau:

| Nhóm | Câu hỏi chính | Ví dụ lỗi được phát hiện |
| --- | --- | --- |
| **TypeScript type checking** | Kiểu dữ liệu và hợp đồng giữa các package có nhất quán không? | Truy cập thuộc tính không tồn tại, truyền sai kiểu, dùng sai API của Backstage |
| **Lint** | Mã có tuân thủ các quy tắc chất lượng và cách dùng API đã cấu hình không? | Import không dùng, biến không dùng, vi phạm một ESLint rule của repository |
| **Tests** | Hành vi đã được mô tả bằng các trường hợp kiểm thử có còn đúng không? | Bộ lọc Catalog sai kết quả, hàm xử lý lỗi upstream sai, component không hiển thị trạng thái lỗi |

**Kết quả cần đạt:** người học xác định được script sẵn có, chạy và giải thích được ba nhóm kiểm tra, phân biệt lỗi môi trường với lỗi mã nguồn, sửa một lỗi có chủ đích và kiểm chứng lại bằng đúng câu lệnh đã thất bại.

## 2. Hiểu phạm vi monorepo trước khi chạy lệnh

Một ứng dụng Backstage thường đặt các ứng dụng thực thi trong `packages/` và các plugin tự phát triển trong `plugins/`:

```text
developer-portal/
├── package.json                  # Script cấp repository và khai báo workspace
├── yarn.lock
├── packages/
│   ├── app/                      # Giao diện Backstage
│   │   ├── package.json
│   │   └── src/
│   └── backend/                  # Máy chủ Backstage
│       ├── package.json
│       └── src/
└── plugins/
    ├── portal/                   # Plugin giao diện tự phát triển
    │   ├── package.json
    │   └── src/
    ├── portal-backend/           # Plugin backend
    │   ├── package.json
    │   └── src/
    └── portal-common/            # Type/contract dùng chung
        ├── package.json
        └── src/
```

Đây là **cấu trúc minh họa**. Một dự án mới có thể chỉ có `packages/app` và `packages/backend`; không cần tự tạo thêm các thư mục `plugins/` để làm bài kiểm tra này. Một số frontend/backend plugin được tải từ npm thay vì nằm trong source tree.

Mỗi workspace có `package.json` riêng và tên package khai báo ở trường `name`. Tên này có thể là `app`, `backend`, `@internal/plugin-portal` hoặc tên do dự án chọn. Lệnh `yarn workspace` cần **tên package**, không phải đường dẫn thư mục.

Việc kiểm tra có hai phạm vi:

1. **Toàn repository:** phù hợp để xác nhận baseline sau khi khởi tạo hoặc trước khi tích hợp nhánh và triển khai. Một thay đổi vào shared type có thể ảnh hưởng nhiều package.
2. **Một workspace:** phù hợp khi đang sửa một plugin cụ thể, cần vòng phản hồi nhanh; sau đó vẫn phải kiểm tra các consumer và phạm vi toàn repository theo chính sách CI.

Các lệnh dưới đây dùng Yarn vì đây là công cụ thường gặp ở dự án Backstage. **Script và cờ CLI phụ thuộc phiên bản Backstage, Yarn, cách scaffold và cấu hình của chính repository.** Trước khi chạy, luôn xem các script đang khai báo trong `package.json`; không suy ra script từ ví dụ của một phiên bản khác.

## 3. Chuẩn bị môi trường và phát hiện script thực tế

Mở terminal ở thư mục gốc của repository Backstage, xác nhận Node.js và Yarn mà dự án sử dụng:

```bash
node --version
yarn --version
yarn run
```

`yarn run` giúp liệt kê các script đang có; mở `package.json` ở root và `package.json` của workspace cần kiểm tra để xác nhận tên và nội dung script. Nếu repository có trường `packageManager`, cấu hình Corepack, `.nvmrc` hoặc tài liệu quy định Node.js, hãy dùng phiên bản tương ứng. Không nên tự nâng Node/Yarn chỉ để né lỗi test vì phiên bản không tương thích có thể tạo ra lỗi mới.

Ví dụ **minh họa**, không phải cấu hình cố định của mọi bản Backstage:

```json
{
  "scripts": {
    "tsc": "tsc",
    "lint": "backstage-cli repo lint",
    "test": "backstage-cli repo test"
  }
}
```

Một số dự án sử dụng `backstage-cli package lint`, `backstage-cli package test` ở workspace; dự án khác có thể dùng ESLint, Jest, Vitest hoặc một script wrapper riêng. **Tên `tsc`, `lint`, `test` chỉ có ý nghĩa khi thực sự được định nghĩa** trong package đang chạy.

Nếu dependency chưa được cài, hãy khôi phục chúng theo hướng dẫn repository, với package manager và lockfile hiện có. Sau đó kiểm tra trạng thái Git để biết có thay đổi cục bộ chưa commit:

```bash
git status --short
```

Điều này đặc biệt hữu ích khi kiểm tra baseline: nếu test thất bại trước khi sửa code, cần ghi nhận rõ đó là vấn đề tồn tại từ đầu hay do thay đổi của mình. Không xóa lockfile, xóa thư mục làm việc hay cập nhật hàng loạt dependency để chữa một lỗi chưa được phân loại.

## 4. Kiểm tra TypeScript

### 4.1. Chạy type checking

Khi root `package.json` có script `tsc`, chạy:

```bash
yarn tsc
```

Trong một số repository, `tsc` gọi TypeScript compiler trực tiếp; trong những repository khác, script có thể kiểm tra nhiều project reference. Phải xem script và `tsconfig.json`/project references để hiểu **những package nào thực sự được kiểm tra**. Type checking có thể được thực hiện với tùy chọn `--noEmit` nhằm không sinh file JavaScript, nhưng chỉ thêm cờ nếu script và cấu hình dự án hỗ trợ.

Ví dụ lỗi:

```text
src/api/getEntity.ts:12:18 - error TS2339:
Property 'ownerName' does not exist on type 'Entity'.
```

Lỗi `TS2339` có nghĩa mã đang truy cập thuộc tính không có trong type được khai báo. Trong Backstage, metadata entity thường có cấu trúc riêng; không nên giả định một entity luôn có trường `ownerName` ở cấp root. Với Catalog, thông tin owner thường thuộc mô hình entity trong `spec.owner` của loại entity phù hợp, và phải xử lý trường hợp chưa được khai báo.

Ví dụ TypeScript minh họa cách tiếp cận an toàn đối với giá trị không chắc chắn:

```ts
type ServiceMetadata = {
  name: string;
  owner?: string;
};

export function ownerLabel(service: ServiceMetadata): string {
  return service.owner?.trim() || 'Chưa xác định';
}
```

Ví dụ dùng một type tự định nghĩa để nêu cách xử lý optional field; **không tuyên bố `ServiceMetadata` là type `Entity` chính thức của Catalog**. Khi viết plugin thực tế, cần import type từ package API chính thức và làm việc với schema của entity đó.

### 4.2. Những lỗi TypeScript phổ biến trong Backstage

| Thông báo thường gặp | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| `TS2307 Cannot find module` | Thiếu dependency, import sai tên package, entrypoint chưa export, cài đặt chưa hoàn tất | Kiểm tra `dependencies`, tên package workspace, import/export và quá trình cài đặt |
| `TS2339 Property does not exist` | Trường dữ liệu không có trong type, sử dụng sai phiên bản API | Kiểm tra type thực tế và API tương thích |
| `TS2322 Type ... is not assignable` | Giá trị, callback hoặc props không khớp kiểu | Đối chiếu hai phía của phép gán và sửa contract |
| `TS18048 ... is possibly undefined` | Truy cập dữ liệu optional khi chưa kiểm tra | Dùng guard, optional chaining hoặc fallback có ý nghĩa nghiệp vụ |
| Lỗi type chỉ xuất hiện ở package khác | Shared type thay đổi làm ảnh hưởng consumer | Kiểm tra package `-common`, các export công khai và nơi import |

**Không dùng `as any`, `@ts-ignore` hoặc tắt `strict` hàng loạt để làm xanh bước kiểm tra.** Đây thường là cách che mất lỗi hợp đồng ở ranh giới frontend/backend. Nếu cần assert kiểu, phải có cơ sở kiểm chứng dữ liệu thực tế; TypeScript chỉ bảo đảm ở thời điểm biên dịch và không tự validate dữ liệu HTTP lúc chạy.

## 5. Chạy lint và phân tích kết quả

Lint kiểm tra các quy tắc mã nguồn được repository cấu hình. Backstage thường dùng ESLint và các quy tắc phù hợp với TypeScript, React và các API Backstage, nhưng bộ quy tắc cụ thể khác nhau theo phiên bản/template.

Nếu có script `lint`, chạy tại root:

```bash
yarn lint
```

Trường hợp cần kiểm tra riêng một workspace, lấy `name` từ `package.json` của workspace đó rồi chạy script của package:

```bash
# Ví dụ chỉ áp dụng khi package và script này tồn tại
yarn workspace @internal/plugin-portal lint
```

Ví dụ một lỗi lint:

```ts
const apiUrl = '/api/catalog';

export function headerTitle() {
  return 'Developer Portal';
}
```

Nếu quy tắc `no-unused-vars`/`@typescript-eslint/no-unused-vars` được bật, biến `apiUrl` không dùng có thể làm lint báo lỗi. Cách sửa là bỏ biến hoặc thực sự dùng nó có chủ đích, chứ không thêm comment vô nghĩa để bỏ qua quy tắc.

Phân biệt các kết quả:

- **Error:** vi phạm quy tắc mức lỗi, thường làm script trả exit code khác 0.
- **Warning:** cảnh báo chất lượng; pipeline có thể vẫn thất bại nếu cấu hình giới hạn số warning.
- **Formatter:** Prettier hoặc công cụ format khác có thể được cấu hình thành một script riêng; `lint` không mặc nhiên bao gồm kiểm tra format.

Một số script cho phép tự sửa các lỗi an toàn với `--fix`, nhưng cách truyền tham số phụ thuộc wrapper. Hãy xem script và cách dùng CLI trước khi chạy auto-fix, đồng thời xem diff sau khi sửa. Tự động format không thay thế việc đánh giá một thay đổi về logic.

## 6. Chạy các bài kiểm thử có sẵn

### 6.1. Phân biệt các loại test

Trong portal Backstage, tests có thể nằm ở nhiều cấp:

| Cấp kiểm thử | Ví dụ Backstage | Phụ thuộc cần thiết |
| --- | --- | --- |
| **Unit test** | Chuẩn hóa entity reference, phân loại trạng thái build, xử lý fallback owner | Logic TypeScript thuần, dữ liệu mô phỏng |
| **Component test** | Catalog card hiển thị owner, trang Scaffolder báo lỗi validation | React Testing Library hoặc công cụ tương đương, API mocks |
| **Backend integration test** | Endpoint plugin phản hồi đúng, xác thực/permission được áp dụng | Test backend, service mocks hoặc tài nguyên test |
| **End-to-end test** | Người dùng đăng nhập, mở Catalog, tạo service và xem TechDocs | Frontend, backend và tích hợp môi trường kiểm thử |

Không phải repository mới nào cũng có đủ các cấp test. Mục tiêu của bước khởi tạo là **xác minh và hiểu các bài test đang tồn tại**, chưa bắt buộc xây bộ E2E đầy đủ.

### 6.2. Chạy test đã khai báo

Nếu root `package.json` có script `test`, có thể bắt đầu bằng:

```bash
yarn test
```

Một số cấu hình có chế độ watch khi chạy tương tác. Để dùng trong CI hoặc kiểm tra một lượt, xem CLI của script đó có chấp nhận cờ không, ví dụ với runner dựa trên Jest:

```bash
# Ví dụ khi script test chuyển tiếp cờ Jest tương ứng
yarn test --watch=false
```

Nếu cần thu hẹp phạm vi đến plugin có sẵn test:

```bash
# Thay tên workspace bằng giá trị `name` thực tế
yarn workspace @internal/plugin-portal test --watch=false
```

Nếu script wrapper không nhận `--watch=false`, hãy dùng tùy chọn non-watch chính thức của runner mà repository khai báo. Không kết luận test thành công chỉ vì lệnh dừng mà không tìm thấy bài kiểm thử. Kiểm tra tổng số test suites/tests được phát hiện và xem liệu runner có dùng chế độ `passWithNoTests` hay không.

### 6.3. Đọc kết quả chạy test

Ví dụ output minh họa:

```text
PASS src/utils/ownerLabel.test.ts
  ownerLabel
    ✓ trả về owner khi có dữ liệu
    ✓ dùng giá trị fallback khi thiếu owner

Test Suites: 1 passed, 1 total
Tests:       2 passed, 2 total
```

Ở đây, một suite với hai test đều PASS. Tuy nhiên điều này chỉ chứng minh **hai trường hợp được mô tả** đã qua; nó không chứng minh toàn bộ ứng dụng không có lỗi. Một suite PASS không liên quan đến endpoint backend thì cũng không bảo đảm API backend an toàn hay hoạt động đúng.

Khi test FAIL, đọc theo thứ tự: **tên suite/test → kỳ vọng (`expected`) → giá trị thực tế (`received`) → stack trace → setup/mocks**. Đặc biệt, phân biệt assertion không đúng với test không thể khởi động do thiếu cấu hình môi trường, database hoặc mock.

## 7. Ví dụ thực hành với một hàm TypeScript trong plugin

Giả sử plugin frontend nội bộ hiển thị nhãn chủ sở hữu cho service. Đây là hàm thuần dễ kiểm tra bằng type check, lint và unit test. Đường dẫn bên dưới là **minh họa** trong một workspace có cấu hình chạy TypeScript/Jest phù hợp:

```ts
// plugins/portal/src/utils/ownerLabel.ts
export type OwnerInfo = {
  displayName?: string;
};

export function ownerLabel(owner: OwnerInfo | undefined): string {
  const name = owner?.displayName?.trim();
  return name ? name : 'Chưa xác định chủ sở hữu';
}
```

Viết test mô tả cả giá trị bình thường lẫn các trường hợp thiếu dữ liệu:

```ts
// plugins/portal/src/utils/ownerLabel.test.ts
import { ownerLabel } from './ownerLabel';

describe('ownerLabel', () => {
  it('hiển thị tên owner hợp lệ', () => {
    expect(ownerLabel({ displayName: 'Platform Team' })).toBe('Platform Team');
  });

  it('loại khoảng trắng thừa', () => {
    expect(ownerLabel({ displayName: '  Platform Team  ' }))
      .toBe('Platform Team');
  });

  it('trả về fallback nếu owner không tồn tại', () => {
    expect(ownerLabel(undefined)).toBe('Chưa xác định chủ sở hữu');
  });

  it('trả về fallback nếu tên chỉ chứa khoảng trắng', () => {
    expect(ownerLabel({ displayName: '   ' }))
      .toBe('Chưa xác định chủ sở hữu');
  });
});
```

Ví dụ này dùng các hàm toàn cục `describe`, `it`, `expect` của Jest. Chúng chỉ hoạt động nếu workspace đã có cấu hình Jest cùng type definitions phù hợp; với runner khác, phải dùng API và cấu hình tương ứng. Type `OwnerInfo` là contract minh họa, không phải entity schema của Catalog.

Thứ tự kiểm tra hợp lý là chạy **type check → lint → các test liên quan → bộ test toàn repository**. Nếu test fail khi owner rỗng, sửa logic fallback rồi chạy lại chính test đó; khi đã PASS mới mở rộng phạm vi để xem có package khác bị ảnh hưởng.

## 8. Luồng kiểm tra đề xuất sau khi khởi tạo

```mermaid
flowchart TD
    A[Kiểm tra Node/Yarn và scripts] --> B[Xác nhận dependencies và baseline]
    B --> C[TypeScript type checking]
    C --> D{PASS?}
    D -- Không --> E[Sửa lỗi type hoặc dependency]
    E --> C
    D -- Có --> F[Lint]
    F --> G{PASS?}
    G -- Không --> H[Sửa vi phạm lint]
    H --> F
    G -- Có --> I[Chạy test có sẵn]
    I --> J{PASS?}
    J -- Không --> K[Phân tích assertion, mock và môi trường]
    K --> I
    J -- Có --> L[Kiểm tra số test và phạm vi]
    L --> M[Ghi nhận kết quả để tái lập trong CI]
```

Một trình tự ví dụ, **chỉ chạy dòng tương ứng khi script tồn tại**, là:

```bash
node --version
yarn --version
yarn run
git status --short
yarn tsc
yarn lint
yarn test --watch=false
```

Các lệnh trên được minh họa theo cú pháp shell thông dụng; không nên copy mù quáng vào một repository chưa xác minh scripts hoặc phiên bản runner. Khi chạy qua pipeline, điều quan trọng là giữ nguyên các điều kiện và command đang được sử dụng ở local để kết quả có thể tái hiện.

### Phạm vi kiểm tra khi sửa shared package

Giả sử `portal-common` export type `ServiceHealth` được cả `portal` và `portal-backend` sử dụng. Khi sửa `ServiceHealth`, một test riêng của `portal-common` có thể vẫn xanh nhưng frontend hoặc backend không compile được. Khi đó, cần kiểm tra **mọi package tiêu thụ contract** và cuối cùng chạy các lệnh repository-level phù hợp.

Ngược lại, khi chỉ đổi một đoạn văn trong component frontend, chạy test targeted trước giúp phản hồi nhanh; không cần luôn chạy E2E tốn tài nguyên trong mỗi vòng chỉnh sửa. Phạm vi cuối cùng vẫn theo chính sách CI và mức rủi ro của thay đổi.

## 9. Phân loại và xử lý lỗi thường gặp

| Hiện tượng | Cách đọc tình huống | Hành động phù hợp |
| --- | --- | --- |
| `yarn: command not found` | Yarn chưa sẵn sàng trong shell | Xác minh Node/Corepack và trình quản lý package được dự án yêu cầu |
| Lệnh báo `Command ... not found` | Script hoặc executable không được khai báo/cài đặt | Xem `package.json` và workspace đang đứng; không đoán script |
| TypeScript không tìm thấy package nội bộ | Sai `name`, thiếu dependency hoặc entrypoint export | Kiểm tra cấu hình workspace và `package.json` của hai phía |
| Type checking lỗi ở shared type | Contract thay đổi và các consumer chưa cập nhật | Chỉnh type và toàn bộ caller cùng đợt thay đổi |
| Lint báo import không dùng | Import còn sót sau refactor | Bỏ import hoặc sửa usage có chủ đích |
| Snapshot test fail sau đổi UI | UI kết quả khác snapshot đã lưu | Kiểm tra thay đổi có đúng yêu cầu rồi mới cập nhật snapshot |
| Test backend fail do port/database | Môi trường hoặc setup test chưa đáp ứng | Kiểm tra test fixture, mock, connection string, port và tài nguyên cần dùng |
| Test chạy thành công nhưng báo `0 tests` | Không tìm được bài test hoặc runner cho phép bỏ qua | Kiểm tra pattern phát hiện test và scope, không tính là bằng chứng kiểm thử |
| Local PASS nhưng CI FAIL | Khác Node/Yarn, lockfile, config, secrets, hệ điều hành hoặc cờ command | So sánh phiên bản công cụ, scripts, biến môi trường an toàn và log đầu tiên báo lỗi |
| Test thỉnh thoảng fail | Có thể phụ thuộc thời gian, mạng, thứ tự chạy hoặc shared state | Cố định thời gian trong test, mock I/O, cô lập dữ liệu và kiểm tra tính độc lập |

### Một ví dụ phân tích lỗi cụ thể

Giả sử `yarn tsc` báo một component yêu cầu prop `entityRef: string` nhưng caller có `entityRef: string | undefined`. Hai cách xử lý có ý nghĩa khác nhau:

- Nếu entity chưa sẵn sàng, hiển thị trạng thái chờ hoặc lỗi ngay tại caller và chỉ render component khi có `entityRef`.
- Nếu component được thiết kế để nhận entity chưa xác định, sửa contract prop và xử lý fallback ngay bên trong component.

Ép `entityRef!` để loại cảnh báo không giải quyết sự thiếu hụt dữ liệu runtime. Nên chọn giải pháp dựa trên hành vi người dùng mong muốn, rồi thêm test cho trường hợp thiếu entity nếu đây là một nhánh quan trọng.

## 10. Kiểm tra trong CI và quan hệ với vận hành Backstage

Trong CI, các kiểm tra thường được thực thi dưới dạng công việc riêng hoặc chuỗi lệnh với **exit code** xác định. Quy ước chung là exit code `0` biểu thị tiến trình chạy thành công; mã khác `0` biểu thị thất bại. Tuy nhiên, thành công của runner chỉ đúng đối với những bài kiểm tra thực sự được chạy và điều kiện nó được cấu hình.

Khi đưa kiểm tra vào pipeline:

1. Cố định phiên bản Node/Yarn tương thích với Backstage và dùng lockfile hiện tại để bảo đảm dependency tái lập.
2. Xác định rõ scripts và workspace được chạy; có thể dùng kiểm tra targeted cho pull request và kiểm tra đầy đủ trước khi hợp nhất hoặc phát hành.
3. Lưu log của lần chạy, đặc biệt là lỗi đầu tiên; với test runner hỗ trợ, lưu test report/coverage dưới dạng artifact để dễ phân tích.
4. Không để test sử dụng token sản xuất hoặc thao tác tài nguyên thật nếu có thể dùng mock/fixture; tích hợp với Git, CI/CD và cloud phải dùng quyền hạn tối thiểu trong môi trường test.
5. Xem xét các test cho authentication, authorization/permission policy và dữ liệu nhạy cảm đối với backend plugin cung cấp năng lực tạo hoặc triển khai tài nguyên.

**Coverage không đồng nghĩa với chất lượng**: coverage cao vẫn có thể bỏ sót các tình huống khó như service mất kết nối, entity không có owner, API trả `403`, TechDocs chưa được publish hoặc Scaffolder action thất bại giữa chừng. Khi mở rộng portal tự phục vụ, hãy thêm test theo hành vi nghiệp vụ và ranh giới tích hợp có nguy cơ xảy ra lỗi thực tế.

## 11. Bài thực hành tự kiểm tra

Thực hiện trên một repository Backstage đã khởi tạo và cài đặt dependency, không cần thêm plugin mới:

1. **Xác định scripts:** xem root `package.json`, các workspace hiện có và xác nhận lệnh type check, lint, test thực sự được hỗ trợ.
2. **Ghi baseline:** chạy lần lượt ba nhóm kiểm tra. Ghi phiên bản Node/Yarn, tên script, số lượng test được phát hiện và các kết quả PASS/FAIL. Nếu một script không tồn tại, ghi rõ là **chưa cấu hình**.
3. **Khảo sát một test có sẵn:** xác định function/component/router được kiểm tra, input, expected result và các mock. Giải thích vì sao test có giá trị.
4. **Thực hành phân tích lỗi trong nhánh thử nghiệm:** ở một hàm thuần hoặc một component không nhạy cảm, chủ động tạo lỗi type/lint nhỏ để quan sát vị trí và mã lỗi, sau đó khôi phục phần thay đổi đó bằng chỉnh sửa có kiểm soát. Không cố tình làm hỏng backend thực tế đang chạy.
5. **Chạy lại kiểm tra:** xác minh lệnh từng fail đã PASS; kiểm tra lại nhóm kiểm tra liên quan và trạng thái Git để chắc rằng không sót thay đổi ngoài ý muốn.
6. **Ghi kết luận:** tóm tắt phạm vi thực sự được type checked, linted và tested; chỉ ra một khoảng trống kiểm thử cần được bổ sung ở giai đoạn phát triển plugin.

Ví dụ bảng ghi nhận kết quả, điền bằng dữ liệu **đo từ chính repository**, không sao chép các kết quả giả định:

| Hạng mục | Lệnh/script thực tế | Phạm vi | Kết quả | Ghi chú |
| --- | --- | --- | --- | --- |
| TypeScript | ... | ... | PASS / FAIL / N/A | Lỗi type đầu tiên hoặc phiên bản TS |
| Lint | ... | ... | PASS / FAIL / N/A | Số error/warning nếu có |
| Tests | ... | ... | PASS / FAIL / N/A | Số suite/test được phát hiện |

## 12. Tiêu chí hoàn thành

Người học hoàn thành chủ đề **Khởi tạo — Kiểm tra TypeScript, lint và bài kiểm thử có sẵn** khi có thể:

- Giải thích sự khác biệt giữa **type check**, **lint** và **test**, đồng thời chỉ ra vì sao cả ba đều cần thiết với một developer portal.
- Xác định được **script thực tế và phạm vi** của từng lệnh trong Backstage monorepo, tránh nhầm package name với thư mục.
- Chạy hoặc nêu chính xác lý do chưa chạy được các kiểm tra, đọc được lỗi đầu tiên và phân biệt lỗi môi trường, contract và hành vi.
- Chứng minh test thực sự được phát hiện; hiểu rằng `PASS` của một bài test không chứng minh mọi tích hợp Catalog, Scaffolder hay TechDocs đã được kiểm tra.
- Kiểm tra lại sau sửa lỗi và ghi được thông tin tối thiểu để đồng đội hoặc CI tái lập kết quả.

Ở phạm vi **DEVOPS_BACKSTAGE**, đây là nền tảng kỹ thuật cần có trước khi phát triển plugin mới, thêm tích hợp DevOps hoặc cấu hình các luồng tự phục vụ tác động tới hệ thống thật. TypeScript kiểm soát hợp đồng mã nguồn, lint giúp duy trì quy ước, còn test bảo vệ hành vi người dùng và các ranh giới tích hợp khi portal tiếp tục mở rộng.
