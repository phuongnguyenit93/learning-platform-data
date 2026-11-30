# Tích hợp liên tục, tạo bản phát hành và kiểm tra trước khi đưa vào sử dụng

Một chương trình chạy đúng trên máy của lập trình viên chưa chắc chạy đúng khi cả nhóm cùng thay đổi mã, trên máy chủ kiểm thử hoặc khi người dùng thực sự truy cập. Để đưa một thay đổi phần mềm đến người dùng một cách có kiểm soát, nhóm phát triển cần một quy trình trả lời được ba câu hỏi:

1. **Mã mới có kết hợp được với phần còn lại của hệ thống không?**
2. **Ta đang định phát hành chính xác phiên bản nào, được tạo ra từ mã nguồn và phụ thuộc nào?**
3. **Có đủ bằng chứng để tin rằng phiên bản đó đáp ứng yêu cầu trước khi đưa vào sử dụng không?**

**Tích hợp liên tục (Continuous Integration — CI)** giúp phát hiện sớm lỗi khi hợp nhất thay đổi. **Quy trình tạo bản phát hành (release)** giúp tạo và định danh phiên bản có thể chuyển giao. **Kiểm tra trước khi đưa vào sử dụng** xác minh chất lượng, cấu hình, bảo mật, tương thích dữ liệu và khả năng vận hành trên môi trường gần thực tế.

Đây là chủ đề nền tảng của phát triển phần mềm trong khoa học máy tính: nó kết nối mã nguồn, thuật toán kiểm thử, đồ thị phụ thuộc, hệ điều hành, mạng, cơ sở dữ liệu và cả hoạt động triển khai hệ thống.

## 1. Phân biệt tích hợp, xây dựng, phát hành và triển khai

Những thuật ngữ dưới đây thường xuất hiện cùng nhau nhưng biểu thị các hoạt động khác nhau.

| Khái niệm | Câu hỏi chính | Kết quả thường thấy |
| --- | --- | --- |
| **Integration (tích hợp)** | Thay đổi mới có hoạt động cùng các thay đổi khác? | Mã nguồn chung được kiểm tra liên tục |
| **Build (xây dựng)** | Từ mã nguồn có tạo được chương trình chạy được? | Tệp biên dịch, gói thư viện, ảnh container |
| **Test (kiểm thử)** | Hành vi có đáp ứng điều kiện mong đợi? | Kết quả kiểm thử, báo cáo lỗi |
| **Release (phát hành)** | Phiên bản nào được chuẩn bị, xác nhận và công bố là bản dùng được? | Phiên bản, gói phát hành, ghi chú thay đổi |
| **Deploy (triển khai)** | Đưa phiên bản đó vào môi trường nào? | Ứng dụng được cài/chạy trong môi trường đích |
| **Operate (vận hành)** | Sau triển khai, hệ thống có đáp ứng mục tiêu? | Chỉ số, log, cảnh báo, phản hồi sự cố |

**Phát hành và triển khai không nhất thiết xảy ra cùng lúc.** Một đội có thể phát hành gói thư viện lên kho quản lý gói nhưng chưa có ứng dụng nào sử dụng ngay. Một dịch vụ web có thể được triển khai lên production trước nhưng bật tính năng cho người dùng sau bằng feature flag.

### 1.1. CI, Continuous Delivery và Continuous Deployment

- **Continuous Integration:** thành viên tích hợp các thay đổi nhỏ thường xuyên vào nhánh chung; mỗi thay đổi được tự động xây dựng và kiểm tra để nhận phản hồi sớm.
- **Continuous Delivery:** hệ thống duy trì phần mềm ở trạng thái có thể phát hành; quy trình đã tự động hóa phần lớn kiểm tra và chuẩn bị, nhưng việc đưa lên production có thể cần quyết định/phê duyệt của con người.
- **Continuous Deployment:** mọi thay đổi vượt qua các cổng kiểm tra đã định nghĩa có thể tự động được triển khai đến production, không cần phê duyệt thủ công cho từng lần.

Continuous Delivery và Continuous Deployment đều dựa nhiều vào CI, nhưng **CI thành công không đồng nghĩa đủ điều kiện triển khai**. Một bản build có thể vượt qua kiểm thử đơn vị nhưng vẫn chứa sai cấu hình, thay đổi schema không tương thích hoặc lỗi chỉ xảy ra với dữ liệu thật.

### 1.2. Đường đi từ mã nguồn đến người dùng

```mermaid
flowchart LR
    DEV["Lập trình viên"] --> PR["Commit / Pull Request"]
    PR --> CI["CI: build và kiểm tra"]
    CI -->|"Đạt"| ART["Artifact có định danh"]
    CI -->|"Không đạt"| FIX["Sửa và kiểm tra lại"]
    FIX --> PR
    ART --> STG["Triển khai staging"]
    STG --> GATE{"Đạt cổng phát hành?"}
    GATE -->|"Không"| FIX
    GATE -->|"Có"| REL["Phê duyệt / phát hành"]
    REL --> PROD["Triển khai production"]
    PROD --> OBS["Quan sát và xác minh"]
```

Sơ đồ là một quy trình tham khảo. Các dự án nhỏ có thể ít giai đoạn hơn; hệ thống tài chính hoặc hạ tầng quan trọng có thể cần nhiều bằng chứng và phê duyệt hơn.

## 2. Vì sao phải tích hợp liên tục?

Hãy tưởng tượng hai người cùng làm tính năng đặt hàng:

- Người A đổi `calculateTotal(items)` thành `calculateTotal(items, discountPolicy)`.
- Người B bổ sung API tạo đơn nhưng vẫn gọi `calculateTotal(items)`.

Trên nhánh riêng, cả hai có thể thấy mã chạy ổn theo trạng thái cục bộ. Khi ghép nhánh, API của B có thể gọi sai chữ ký và thất bại. Nếu tích hợp sau nhiều tuần, sẽ khó xác định những thay đổi nào gây lỗi; nếu tích hợp thường xuyên, sự khác biệt nhỏ và phạm vi tìm lỗi hẹp hơn.

CI giảm thời gian phát hiện lỗi thông qua một vòng phản hồi:

```text
Thay đổi nhỏ
    ↓
Lưu vào hệ thống quản lý phiên bản
    ↓
Máy CI lấy đúng commit, thiết lập môi trường
    ↓
Chạy kiểm tra tự động và lưu kết quả
    ↓
Đạt → xem xét và tích hợp
Lỗi  → sửa nhanh khi còn nhớ ngữ cảnh
```

Các nguyên tắc thực hành:

1. **Commit nhỏ, thường xuyên:** thay đổi nhỏ giúp kiểm tra và tìm nguyên nhân dễ hơn.
2. **Tất cả thành viên dùng chung tiêu chuẩn:** CI thực thi các bước đã thống nhất, tránh phụ thuộc vào máy của một cá nhân.
3. **Nhánh chính luôn có tín hiệu chất lượng rõ ràng:** tránh hợp nhất khi kiểm tra bắt buộc đang thất bại; có thể thiết lập bảo vệ nhánh và required checks.
4. **Phản hồi nhanh và đáng tin:** một bộ kiểm thử thất thường hoặc quá chậm dễ bị bỏ qua.
5. **Lỗi kiểm tra phải được xử lý:** không coi màu xanh của pipeline là mục đích nếu các kiểm tra đã bị vô hiệu hóa.

CI không tự loại bỏ xung đột thiết kế, lỗi hiểu sai yêu cầu hay lỗi bảo mật. Nó chỉ có thể phát hiện những vấn đề mà quy trình đã được trang bị để kiểm tra.

## 3. Pipeline CI gồm những bước gì?

Một **pipeline** là chuỗi công việc có đầu vào, đầu ra và điều kiện thành công. Mỗi bước nên để lại kết quả có thể kiểm chứng: mã thoát chương trình, báo cáo, tệp build hoặc nhật ký.

### 3.1. Các bước cơ bản

| Giai đoạn | Mục đích | Ví dụ điều kiện thất bại |
| --- | --- | --- |
| Checkout | Lấy mã nguồn tại commit cụ thể | Commit không tải được |
| Thiết lập môi trường | Chọn runtime, công cụ, phụ thuộc | Sai phiên bản trình biên dịch |
| Static checks | Kiểm tra cú pháp, kiểu, format, lint | Lỗi kiểu hoặc quy tắc mã |
| Unit tests | Kiểm tra logic nhỏ, cô lập | Tính tổng tiền sai |
| Integration tests | Kiểm tra tương tác giữa thành phần | Truy vấn schema không tương thích |
| Build/package | Biên dịch và đóng gói kết quả | Không tạo được artifact |
| Security/quality scans | Phát hiện một phần rủi ro phụ thuộc, mã, bí mật | Phát hiện vượt ngưỡng chính sách |
| Publish artifact | Lưu sản phẩm build có thể truy vết | Thiếu tệp hoặc upload thất bại |

Thứ tự có thể tối ưu: các bước nhanh, ít tốn tài nguyên thường chạy trước; những bước độc lập có thể chạy song song. Tuy nhiên, **đóng gói và công bố artifact** nên chỉ diễn ra sau khi các cổng chất lượng cần thiết đã đạt.

### 3.2. Pipeline là đồ thị phụ thuộc, không nhất thiết là một danh sách tuyến tính

Giả sử kiểm thử đơn vị và quét phụ thuộc đều cần cài đặt thư viện nhưng không phụ thuộc nhau. Chúng có thể chạy song song, rồi bước phát hành đợi cả hai hoàn tất:

```mermaid
flowchart TD
    SRC["Checkout + setup"] --> LINT["Lint / typecheck"]
    SRC --> UNIT["Unit tests"]
    SRC --> SCAN["Dependency scan"]
    LINT --> GATE{"Các kiểm tra bắt buộc đạt?"}
    UNIT --> GATE
    SCAN --> GATE
    GATE -->|"Có"| BUILD["Build và đóng gói"]
    GATE -->|"Không"| STOP["Chặn quy trình"]
```

Ở góc nhìn khoa học máy tính, đây là **đồ thị có hướng** của những công việc và quan hệ phụ thuộc. Một bộ điều phối CI chỉ có thể bắt đầu một công việc khi các điều kiện cần trước đó đã thỏa mãn.

### 3.3. Đầu vào phải được kiểm soát

Cùng một commit có thể cho kết quả khác nhau nếu môi trường không giống nhau. Các nguồn khác biệt bao gồm:

- Phiên bản ngôn ngữ/runtime và trình biên dịch.
- Phiên bản thư viện phụ thuộc, kể cả phụ thuộc gián tiếp.
- Hệ điều hành, kiến trúc CPU và các gói hệ thống.
- Múi giờ, locale, đồng hồ hệ thống và thứ tự dữ liệu.
- Biến môi trường, cờ build và cấu hình.
- Nguồn dữ liệu, kết nối mạng hay dịch vụ ngoài.

Dùng **lockfile** và cài đặt tuân theo lockfile, cố định công cụ quan trọng, mô tả rõ biến cấu hình và hạn chế bước tải tài nguyên không kiểm soát. Những biện pháp này tăng tính lặp lại, nhưng không đảm bảo build có kết quả byte-for-byte giống nhau trong mọi điều kiện. Muốn build thực sự có thể tái tạo, còn phải kiểm soát nguồn phụ thuộc, thời gian đóng gói, đường dẫn, metadata và công cụ.

## 4. Ví dụ: cấu hình CI cho một dự án TypeScript

Giả sử dự án Node.js dùng TypeScript có `package.json`, `package-lock.json`, kiểm thử với Vitest và công cụ lint. Trong `package.json`, nhóm quy ước các lệnh:

```json
{
  "scripts": {
    "lint": "eslint .",
    "typecheck": "tsc --noEmit",
    "test:ci": "vitest run",
    "build": "tsc -p tsconfig.json"
  }
}
```

Đoạn trên là phần `scripts` minh họa, không phải toàn bộ manifest của dự án. Các gói `eslint`, `typescript` và `vitest` phải thực sự được khai báo trong dự án; `tsconfig.json` cần cấu hình thư mục đầu ra như `dist/` để khớp ví dụ dưới.

Một workflow tham khảo của GitHub Actions:

```yaml
name: Continuous Integration

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  verify-and-build:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout source
        uses: actions/checkout@v4

      - name: Set up Node.js
        uses: actions/setup-node@v4
        with:
          node-version: "22"
          cache: npm

      - name: Install dependencies from lockfile
        run: npm ci

      - name: Lint
        run: npm run lint

      - name: Check types
        run: npm run typecheck

      - name: Run tests
        run: npm run test:ci

      - name: Build
        run: npm run build

      - name: Store build output
        uses: actions/upload-artifact@v4
        with:
          name: compiled-app
          path: dist/
          if-no-files-found: error
```

Ý nghĩa từng lựa chọn:

- Workflow chạy khi có pull request hoặc push vào `main`. Mỗi lần chạy gắn với một commit cụ thể.
- `npm ci` cài đặt từ lockfile và thất bại nếu manifest/lockfile không phù hợp; thích hợp cho môi trường CI hơn quy trình cài đặt có thể sửa lockfile.
- `vitest run` chạy kiểm thử và kết thúc, thay vì vào chế độ theo dõi thay đổi khi lập trình.
- `upload-artifact` lưu đầu ra build để sử dụng hoặc kiểm tra tiếp. Tệp trong `dist/` **chưa chắc là gói triển khai đầy đủ**, vì có thể còn thiếu runtime dependencies, cấu hình hoặc tài nguyên cần thiết.
- Quyền `contents: read` minh họa nguyên tắc **ít quyền nhất** cho công việc chỉ cần đọc kho mã.

Ví dụ chỉ dựng pipeline CI, chưa có bước triển khai production. Trong dự án có yêu cầu bảo mật chặt, nên pin phiên bản công cụ phù hợp và các Action bên thứ ba theo **commit SHA đã kiểm tra**, giới hạn quyền của token, quản lý bí mật và thiết kế riêng quy trình xử lý pull request từ nguồn không tin cậy. `ubuntu-latest` và `node-version: "22"` thuận tiện để bắt đầu nhưng có thể trôi phiên bản theo thời gian.

### 4.1. CI cần có tín hiệu thất bại thực sự

Một pipeline trông như chạy thành công nhưng không đáng tin nếu:

- Lệnh kiểm thử chỉ in “PASS” mà không kiểm tra điều gì.
- Lỗi kiểm thử bị nuốt bởi lệnh luôn trả mã thoát bằng 0.
- Các kiểm tra quan trọng được gắn cơ chế bỏ qua lỗi.
- Không có kiểm tra bắt buộc trước khi merge.
- Bản build đang được kiểm tra không phải mã định đưa đi triển khai.

Với tiến trình thông thường, **mã thoát khác 0** cho biết bước chạy thất bại. Trình điều phối CI dùng kết quả này để quyết định có tiếp tục hay chặn các bước phụ thuộc.

### 4.2. Không nhất thiết chỉ có một môi trường kiểm thử

Một số lỗi chỉ xuất hiện trên Windows, Linux hoặc phiên bản runtime khác. Có thể dùng **ma trận (matrix)** để chạy kiểm tra trên nhiều cấu hình, chẳng hạn một thư viện hỗ trợ hai phiên bản Node.js. Ma trận chỉ cần thiết khi những cấu hình ấy thực sự được sản phẩm hỗ trợ; tăng số cấu hình làm tăng thời gian và chi phí kiểm tra.

## 5. Xây dựng và định danh bản phát hành

Sau khi thay đổi vượt qua các cổng CI, nhóm cần biết **chính xác sẽ giao sản phẩm nào**.

### 5.1. Artifact là gì?

**Artifact** là sản phẩm do quá trình build/package tạo ra, ví dụ:

- Tệp `.jar` của ứng dụng Java.
- Gói `.tgz` hoặc bộ tệp đã biên dịch của dự án JavaScript.
- Ảnh container được xác định bằng **digest**.
- Tệp thực thi của chương trình Go hoặc Rust.
- Bộ cài đặt ứng dụng di động.
- Gói thư viện đã xuất bản.

Một artifact hữu ích cho việc phát hành nên có thông tin truy vết: commit mã nguồn, thời điểm quy trình chạy, bộ công cụ hoặc công thức build, kết quả kiểm tra, phiên bản và checksum/digest khi thích hợp.

**Tên phiên bản và danh tính nội dung không phải cùng một thứ.** Nhãn `v2.4.1` giúp con người hiểu bản phát hành. SHA-256 hoặc digest giúp xác định nội dung byte của artifact. Một nhãn có thể bị gán lại nếu quy trình quản trị cho phép, còn digest thay đổi khi nội dung thay đổi.

### 5.2. Quy tắc “build một lần, triển khai nhiều nơi”

Thực hành tốt với các ứng dụng có thể đóng gói bất biến:

1. Tạo artifact từ một commit đã được kiểm tra.
2. Lưu artifact trong kho có kiểm soát quyền và thời hạn.
3. Triển khai **cùng artifact** lên staging.
4. Sau khi đủ điều kiện, triển khai **cùng artifact** lên production; khác nhau chỉ ở cấu hình phù hợp với môi trường.

Như vậy, kết quả kiểm tra staging và phiên bản production liên hệ với **cùng nội dung chương trình**. Nếu build lại riêng cho production, ta phải xét thêm rủi ro lệch phụ thuộc, công cụ và nguồn dữ liệu.

Không bao giờ đặt mật khẩu production hoặc khóa bí mật vào artifact. Thông tin nhạy cảm nên được cung cấp ở runtime qua cơ chế quản lý bí mật phù hợp.

### 5.3. Đặt phiên bản và ghi chú thay đổi

Một cách đặt phiên bản phổ biến là **Semantic Versioning** với mẫu `MAJOR.MINOR.PATCH`:

| Dạng thay đổi | Ví dụ | Ý nghĩa theo SemVer |
| --- | --- | --- |
| `2.3.4` → `2.3.5` | Sửa lỗi tương thích ngược | Tăng PATCH |
| `2.3.4` → `2.4.0` | Bổ sung khả năng tương thích ngược | Tăng MINOR |
| `2.3.4` → `3.0.0` | Thay đổi không tương thích với API đã công bố | Tăng MAJOR |

SemVer phù hợp đặc biệt với sản phẩm có **API công khai** được định nghĩa rõ. Không phải hệ thống nào cũng phải dùng SemVer; có thể chọn số build hoặc phiên bản theo ngày nếu phù hợp. SemVer không tự nói rằng bản phát hành hoàn toàn không có lỗi hay mã nguồn phía trong không thay đổi.

Một bản phát hành cần thông tin đủ để người khác đánh giá và sử dụng:

- Phiên bản, commit nguồn, artifact/digest.
- Tính năng mới, lỗi được sửa và thay đổi hành vi.
- Thay đổi không tương thích; cách chuyển đổi dữ liệu/API nếu có.
- Các yêu cầu môi trường và cấu hình.
- Những rủi ro đã biết, cách xác minh và phương án khôi phục.

### 5.4. Phân biệt release candidate và bản phát hành chính thức

Một **release candidate** (ví dụ `2.4.0-rc.1`) là ứng viên cần được xác nhận tiếp trước khi công bố chính thức. Nếu ứng viên có lỗi, nhóm sửa mã, tạo artifact mới và phát hành ứng viên tiếp theo; không âm thầm sửa nội dung bên trong một artifact đã được định danh và phân phối.

## 6. Chiến lược kiểm thử trước khi đưa vào sử dụng

Không có một phép kiểm tra đơn lẻ chứng minh phần mềm đúng trong mọi trường hợp. Cần phối hợp các lớp kiểm tra vì mỗi lớp tìm được những kiểu vấn đề khác nhau.

| Loại kiểm tra | Phạm vi thường thấy | Phát hiện tốt | Giới hạn |
| --- | --- | --- | --- |
| Static analysis / lint / typecheck | Mã nguồn | Lỗi cú pháp, kiểu, mẫu mã dễ sai | Không chứng minh logic nghiệp vụ đúng |
| Unit test | Hàm, lớp, quy tắc | Công thức sai, điều kiện biên | Có thể bỏ sót lỗi tích hợp |
| Integration test | Nhiều thành phần, DB, broker | Không tương thích giao diện, SQL sai | Phụ thuộc môi trường, tốn thời gian |
| API/contract test | Giao tiếp giữa các hệ thống | Thay đổi cấu trúc yêu cầu/phản hồi | Không bao phủ mọi luồng người dùng |
| End-to-end (E2E) | Hành trình gần thực tế | Lỗi liên kết giao diện, backend, dịch vụ | Chậm và dễ nhạy với môi trường |
| Performance / load | Tải và tài nguyên | Độ trễ tăng, nghẽn tài nguyên | Kết quả phụ thuộc mô hình tải |
| Security checks | Mã, phụ thuộc, cấu hình, quyền | Một số lỗ hổng và bí mật bị lộ | Không thay thế đánh giá bảo mật |
| Smoke test | Chức năng sống còn | Dịch vụ không khởi động, điểm truy cập hỏng | Chỉ bao phủ phần rất nhỏ |

### 6.1. Ví dụ kiểm thử chức năng tính tổng tiền

Giả sử đơn hàng có giá tính bằng số nguyên đồng Việt Nam. Hàm sau kiểm tra số lượng và giá; dùng số nguyên an toàn của JavaScript để tránh kết quả số học vượt giới hạn chính xác.

```ts
type Line = { quantity: number; unitPriceVnd: number };

export function calculateTotal(lines: readonly Line[]): number {
  return lines.reduce((sum, line) => {
    if (!Number.isSafeInteger(line.quantity) || line.quantity <= 0) {
      throw new Error("Invalid quantity");
    }
    if (!Number.isSafeInteger(line.unitPriceVnd) || line.unitPriceVnd < 0) {
      throw new Error("Invalid price");
    }

    const subtotal = line.quantity * line.unitPriceVnd;
    const next = sum + subtotal;

    if (!Number.isSafeInteger(subtotal) || !Number.isSafeInteger(next)) {
      throw new Error("Amount exceeds safe integer range");
    }
    return next;
  }, 0);
}
```

Kiểm thử bằng Vitest:

```ts
import { describe, expect, it } from "vitest";
import { calculateTotal } from "./pricing";

describe("calculateTotal", () => {
  it("tính đúng tổng nhiều dòng hàng", () => {
    expect(calculateTotal([
      { quantity: 2, unitPriceVnd: 50_000 },
      { quantity: 1, unitPriceVnd: 30_000 }
    ])).toBe(130_000);
  });

  it("trả 0 với danh sách rỗng", () => {
    expect(calculateTotal([])).toBe(0);
  });

  it("từ chối số lượng âm", () => {
    expect(() => calculateTotal([
      { quantity: -1, unitPriceVnd: 10_000 }
    ])).toThrow("Invalid quantity");
  });

  it("từ chối tổng vượt giới hạn số nguyên an toàn", () => {
    expect(() => calculateTotal([
      { quantity: 2, unitPriceVnd: Number.MAX_SAFE_INTEGER }
    ])).toThrow("Amount exceeds safe integer range");
  });
});
```

Các kiểm thử này có ích trong CI vì chạy nhanh, ổn định và không cần cơ sở dữ liệu. Nhưng chúng không chứng minh hệ thống dùng đúng giá bán từ nguồn đáng tin cậy, lưu đơn chính xác hoặc xử lý đồng thời tốt. Những rủi ro đó cần kiểm thử ở các ranh giới tương ứng.

### 6.2. Kiểm thử tích hợp nên gần hành vi thật

Với kho đơn hàng dùng PostgreSQL, một kiểm thử tích hợp có thể:

1. Khởi tạo schema thử nghiệm từ migration.
2. Ghi đơn hàng qua API của repository.
3. Đọc lại đơn, kiểm tra giá trị đã lưu.
4. Thử ghi mã đơn trùng để xác nhận ràng buộc duy nhất.
5. Kiểm tra rollback giao dịch khi một bước thất bại.

Chỉ mock mọi lời gọi cơ sở dữ liệu thì không phát hiện được tên cột sai, kiểu dữ liệu sai, chỉ mục thiếu hoặc hành vi giao dịch không đúng.

### 6.3. Kiểm thử E2E không nên gánh mọi trường hợp

Một luồng E2E cho bán hàng có thể thực hiện: đăng nhập → tìm sản phẩm → thêm vào giỏ → đặt hàng → xem xác nhận. Những tình huống có tính nghiệp vụ phức tạp như chiết khấu 7%, 10% hay giới hạn số lượng thường được kiểm thử nhanh và đầy đủ hơn ở cấp unit/integration.

Nên đặt phần lớn kiểm thử logic ở tầng thấp, và chọn một tập **luồng người dùng quan trọng** ở tầng cao. Đây là một hướng cân bằng chi phí, không phải quy định cứng về số lượng từng loại kiểm thử.

## 7. Các cổng kiểm tra trước khi triển khai

Một **quality gate** là điều kiện phải thỏa mãn để được chuyển sang giai đoạn tiếp theo. Có thể gắn cổng với commit, artifact hoặc môi trường đích.

### 7.1. Cổng mã nguồn

Trước khi merge hoặc đưa vào nhánh phát hành, thường cần:

- Build và các bài kiểm tra bắt buộc thành công.
- Những thay đổi quan trọng được xem xét mã nguồn.
- Không có lỗi bảo mật vượt ngưỡng chấp nhận theo chính sách dự án.
- Các tệp khai báo phụ thuộc, migration và cấu hình được rà soát khi thay đổi.
- Kết quả kiểm tra gắn với **đúng commit** sắp được merge.

Nếu pull request thay đổi trong lúc kiểm tra đang chạy, phải tránh dùng kết quả cũ để phê duyệt một commit mới chưa được kiểm tra.

### 7.2. Cổng trước production

Kiểm tra nên bao quát môi trường thực thi thực tế:

| Nhóm kiểm tra | Câu hỏi kiểm chứng |
| --- | --- |
| Định danh bản phát hành | Artifact có khớp commit/phiên bản đã duyệt? |
| Tương thích | Runtime, hệ điều hành, kiến trúc và dịch vụ bên ngoài có đáp ứng? |
| Cấu hình | Biến môi trường, endpoint, chứng chỉ, quyền và giới hạn có chính xác? |
| Cơ sở dữ liệu | Migration có an toàn với dữ liệu hiện có và phiên bản ứng dụng đang chạy? |
| Hiệu năng | Độ trễ, thông lượng, bộ nhớ có đạt mục tiêu với tải dự kiến? |
| Bảo mật | Không lộ bí mật; quyền truy cập và chính sách bảo vệ được thực thi? |
| Khả năng quan sát | Log, metric, trace, health check và cảnh báo có hoạt động? |
| Khôi phục | Có thể dừng phát hành, rollback hoặc roll forward theo phương án xác định? |

Không phải ứng dụng nhỏ nào cũng cần toàn bộ kiểm tra với cùng mức độ. Mức độ kiểm soát nên tăng theo tác động khi xảy ra sự cố, yêu cầu tuân thủ và số người dùng bị ảnh hưởng.

### 7.3. Staging là nơi diễn tập, không phải bằng chứng tuyệt đối

Môi trường **staging** thường mô phỏng production về cách triển khai, cấu hình và các thành phần kết nối. Nó hữu ích để thử:

- Quy trình áp dụng migration.
- Khởi động, readiness/health check.
- Giao tiếp với dịch vụ giả lập hoặc tài khoản thử nghiệm của nhà cung cấp.
- Những hành trình nghiệp vụ quan trọng.
- Quy trình dừng phát hành hoặc khôi phục.

Staging có thể khác production về quy mô, dữ liệu, mạng, chính sách bảo mật hoặc tải. Vì vậy, kiểm thử đạt ở staging làm giảm rủi ro nhưng không thay thế việc theo dõi sau triển khai. **Không sao chép dữ liệu nhạy cảm thực tế sang staging khi chưa có biện pháp bảo vệ phù hợp**; có thể dùng dữ liệu tổng hợp hoặc dữ liệu đã được xử lý theo chính sách.

## 8. Những vấn đề đặc biệt trước khi đưa vào sử dụng

### 8.1. Migration cơ sở dữ liệu và tương thích ngược

Một thay đổi schema có thể làm ứng dụng cũ đang chạy bị lỗi dù phiên bản mới đã vượt qua CI.

Ví dụ: ứng dụng cũ đọc cột `full_name`, phiên bản mới chuyển thành `display_name`. Nếu xóa `full_name` ngay trong bước triển khai, những instance cũ có thể vẫn còn xử lý yêu cầu và truy vấn vào cột đã biến mất.

Một chiến lược an toàn hơn là **expand → migrate → contract**:

1. **Expand:** thêm cột mới hoặc cấu trúc mới nhưng giữ phần cũ đang được sử dụng.
2. **Migrate:** cập nhật ứng dụng để hỗ trợ quá trình chuyển đổi, thực hiện backfill và kiểm chứng dữ liệu.
3. **Contract:** chỉ xóa cột hoặc hành vi cũ sau khi không còn phiên bản nào phụ thuộc vào nó, và đã xác nhận dữ liệu chuyển đổi đầy đủ.

Việc chuyển đổi dữ liệu có thể tốn thời gian và gây khóa bảng; cần đánh giá trên quy mô gần thực tế. Rollback mã ứng dụng **không tự đảo ngược migration**, đặc biệt với thao tác xóa hoặc ghi đè dữ liệu.

### 8.2. Bí mật và cấu hình

- Không commit mật khẩu, token hoặc khóa riêng vào Git hay log build.
- Tách cấu hình theo môi trường và cấp quyền theo nhu cầu thực tế của từng bước.
- Không đưa bí mật production vào job xử lý pull request không tin cậy.
- Quản lý việc xoay vòng và thu hồi bí mật.
- Không cho phép một cấu hình mặc định nguy hiểm âm thầm chạy production.

Sự khác biệt môi trường phải được ghi nhận, vì “chạy được trên máy CI” không đồng nghĩa “có quyền gọi đúng dịch vụ ở production”.

### 8.3. Kiểm tra an toàn chuỗi cung ứng

Một bản phát hành phụ thuộc không chỉ vào mã của đội phát triển mà cả thư viện, action CI, công cụ build và nơi lưu artifact. Các biện pháp hữu ích gồm:

- Kiểm soát và cập nhật phụ thuộc có chủ đích, quét lỗ hổng theo mức độ ảnh hưởng.
- Giới hạn quyền của runner và token CI; chỉ công bố artifact từ nguồn đã tin cậy.
- Lưu liên hệ giữa commit, kết quả CI và digest của artifact.
- Kiểm tra checksum/chữ ký hoặc attestation khi mô hình rủi ro yêu cầu.
- Cung cấp danh mục thành phần phần mềm (**SBOM**) khi cần truy vết phụ thuộc.

Không có biện pháp đơn lẻ nào bảo đảm tuyệt đối không có mã độc hoặc lỗ hổng. Các lớp bảo vệ giúp giảm khả năng và tác động khi một thành phần bị xâm phạm.

## 9. Chiến lược triển khai và kiểm tra sau triển khai

Ngay cả khi mọi bước trước production đều đạt, vẫn có thể xuất hiện lỗi từ dữ liệu thật, khối lượng truy cập hoặc tương tác bên ngoài.

### 9.1. Một số chiến lược phát hành

| Cách triển khai | Nguyên tắc | Đánh đổi |
| --- | --- | --- |
| All-at-once | Thay toàn bộ phiên bản cùng lúc | Đơn giản, nhưng phạm vi ảnh hưởng lớn nếu lỗi |
| Rolling update | Thay từng nhóm instance | Hạn chế gián đoạn; cần tương thích giữa các phiên bản đồng thời |
| Blue-green | Chuẩn bị môi trường mới rồi chuyển lưu lượng | Dễ chuyển hướng; chi phí duy trì hai môi trường và bài toán dữ liệu |
| Canary | Cho một phần nhỏ lưu lượng dùng phiên bản mới | Phát hiện lỗi trước khi mở rộng; cần định tuyến và metric phù hợp |
| Feature flag | Bật/tắt hành vi cho nhóm người dùng | Giảm phạm vi tác động của tính năng; tăng độ phức tạp quản lý cờ |

**Rollback** là quay lại phiên bản hoặc trạng thái trước đó; **roll forward** là phát hành bản sửa mới. Chọn cách nào phụ thuộc sự cố, dữ liệu đã được thay đổi, yêu cầu tương thích và thời gian khôi phục.

### 9.2. Đặt tiêu chí quan sát sau triển khai

Một hệ thống có thể trả HTTP 200 nhưng vẫn tạo đơn sai tiền. Vì vậy, cần quan sát cả **chỉ số kỹ thuật** và **dấu hiệu nghiệp vụ**.

| Tín hiệu | Gợi ý kiểm tra |
| --- | --- |
| Health/readiness | Tiến trình có sẵn sàng nhận yêu cầu không? |
| Tỉ lệ lỗi | 5xx, exception và lỗi nghiệp vụ có tăng? |
| Độ trễ | p95/p99 có vượt ngưỡng chấp nhận? |
| Tài nguyên | CPU, RAM, kết nối DB, hàng đợi có bất thường? |
| Chức năng cốt lõi | Tạo đơn, thanh toán, đăng nhập có đúng? |
| Dữ liệu | Migration, tác vụ nền, sự kiện có xử lý đủ? |

Các ngưỡng nên dựa trên mức nền và mục tiêu dịch vụ đã định nghĩa. Không thể áp một con số lỗi hoặc độ trễ cho mọi ứng dụng.

### 9.3. Phát hành thành công chỉ khi đã kiểm chứng hoạt động

Sau triển khai, nên xác nhận:

1. Hệ thống đang chạy **đúng digest/phiên bản** dự kiến.
2. Ứng dụng sẵn sàng phục vụ và các bước smoke test đạt.
3. Các chỉ số quan trọng không suy giảm ngoài ngưỡng cho phép.
4. Tác vụ nền, migration và liên kết dịch vụ hoạt động bình thường.
5. Nhóm có thể dừng mở rộng lưu lượng hoặc khôi phục nếu phát hiện bất thường.

Cần xác định ai theo dõi và phản ứng khi có sự cố, kể cả với phát hành tự động.

## 10. Tình huống thực tế: bản build xanh nhưng vẫn không thể phát hành

Một đội phát triển tính năng áp dụng mã giảm giá:

- CI chạy typecheck, unit test và build đều đạt.
- Ứng dụng mới dùng cột `discount_code` trong bảng `orders`.
- Migration tạo cột mới chưa được đưa vào quy trình triển khai.
- Ở staging, người dùng thử tạo đơn thì truy vấn ghi dữ liệu thất bại.

**Phân tích theo từng ranh giới:**

1. **CI đã làm đúng phần được yêu cầu:** mã biên dịch và các kiểm thử đang có đều thành công.
2. **Thiếu một loại kiểm tra:** chưa kiểm thử truy vấn với schema được tạo từ migration thực tế.
3. **Thiếu bước chuẩn bị release:** migration không nằm trong kế hoạch triển khai.
4. **Cổng staging đã phát hiện sai lệch:** chưa được phép đưa phiên bản đó lên production.

**Hướng khắc phục:**

- Thêm kiểm thử tích hợp chạy migration từ trạng thái schema xác định, rồi kiểm tra thao tác ghi đơn.
- Đặt migration và thứ tự cập nhật ứng dụng vào runbook phát hành.
- Đánh giá việc phiên bản cũ và mới cùng hoạt động trong giai đoạn chuyển tiếp.
- Tạo artifact mới từ commit sửa lỗi, chạy lại các cổng cần thiết và kiểm chứng ở staging.

Không nên “chữa cháy” bằng cách sửa thủ công schema production rồi coi pipeline cũ là đã đạt. Làm vậy khó tái lập kết quả và để môi trường lệch khỏi trạng thái được quản lý bằng mã.

## 11. Thiết kế quy trình phát hành mẫu cho một ứng dụng web

Giả sử nhóm có API đặt hàng và PostgreSQL. Một quy trình có thể được tổ chức như sau:

### Giai đoạn A — Khi lập trình viên mở pull request

1. Kiểm tra định dạng, kiểu dữ liệu và lint.
2. Chạy unit test cho tính giá, xác thực và trạng thái đơn hàng.
3. Chạy integration test cho repository và migration.
4. Quét phụ thuộc theo chính sách, xem xét mã nguồn.
5. Chỉ cho merge nếu required checks gắn với commit hiện tại thành công.

### Giai đoạn B — Sau khi thay đổi vào nhánh chính

1. Checkout commit đã tích hợp; dựng artifact triển khai.
2. Gắn định danh theo phiên bản/commit và ghi nhận digest.
3. Lưu artifact cùng kết quả kiểm tra và thông tin truy vết.
4. Không sửa nội dung artifact đã chuẩn bị cho phát hành.

### Giai đoạn C — Kiểm tra trên staging

1. Dùng chính artifact sẽ triển khai production.
2. Chuẩn bị schema và cấu hình staging theo quy trình xác định.
3. Chạy smoke test, API test và hành trình người dùng trọng yếu.
4. Xác nhận tương thích giữa ứng dụng, cơ sở dữ liệu và dịch vụ khác.
5. Kiểm tra log, metric, cảnh báo và kế hoạch khôi phục.

### Giai đoạn D — Đưa vào production

1. Xác nhận phiên bản/digest, cấu hình và cổng phát hành đã đạt.
2. Áp dụng migration tương thích theo kế hoạch.
3. Dùng rolling update hoặc canary khi cần giảm phạm vi rủi ro.
4. Kiểm tra readiness, smoke test và chỉ số trong khoảng quan sát.
5. Mở rộng lưu lượng hoặc dừng/khôi phục dựa trên tiêu chí rõ ràng.

### Giai đoạn E — Ghi nhận và học từ kết quả

Lưu lại phiên bản đã triển khai, thời điểm, người hoặc hệ thống phê duyệt, kết quả và sự cố nếu có. Khi có lỗi, cải tiến kiểm thử hoặc cổng phát hành dựa trên nguyên nhân thực sự, thay vì bổ sung tùy tiện nhiều kiểm tra không liên quan.

## 12. Những sai lầm phổ biến

| Sai lầm | Hệ quả | Điều chỉnh |
| --- | --- | --- |
| Chỉ chạy kiểm thử ở máy cá nhân | Kết quả phụ thuộc cấu hình từng người | Đưa kiểm tra bắt buộc vào CI |
| Dùng phụ thuộc không được kiểm soát | Build thay đổi theo thời gian | Dùng lockfile và cố định công cụ cần thiết |
| Pipeline “xanh” dù không có kiểm thử hữu ích | Tạo cảm giác an toàn giả | Kiểm thử hành vi rủi ro cao; không bỏ qua lỗi |
| Build lại mỗi lần chuyển môi trường | Staging và production có thể chạy khác nội dung | Tái sử dụng cùng artifact bất biến |
| Đặt secret vào mã hoặc artifact | Dễ rò rỉ thông tin nhạy cảm | Quản lý bí mật ở môi trường thực thi |
| Chỉ kiểm thử mock, bỏ qua DB thật | Không phát hiện lỗi schema và transaction | Bổ sung integration test |
| Xóa cột dữ liệu ngay khi triển khai | Phiên bản cũ bị lỗi, rollback khó | Thiết kế migration tương thích |
| Cho toàn bộ người dùng nhận bản mới ngay | Phạm vi ảnh hưởng lớn khi phát sinh lỗi | Cân nhắc canary, rolling hoặc feature flag |
| Không theo dõi sau triển khai | Chậm phát hiện lỗi chỉ xuất hiện với dữ liệu thật | Thiết lập metric, smoke test và người phụ trách |
| Đòi “100% test coverage” để bảo đảm đúng | Coverage cao vẫn có thể thiếu tình huống quan trọng | Đo chất lượng theo rủi ro, điều kiện biên và hợp đồng |

## 13. Bài tập vận dụng

**Bài tập 1 — Phân loại hoạt động.** Một nhóm tải mã về, chạy unit test, tạo tệp `app.jar`, gắn nhãn `v1.2.0`, sao chép tệp lên máy chủ và kiểm tra trang chủ. Hãy chỉ ra hoạt động nào thuộc build, kiểm thử, release, deploy và kiểm tra sau deploy.

*Gợi ý:* Tạo `app.jar` là build; chạy unit test là kiểm thử; chuẩn bị phiên bản `v1.2.0` và thông tin phát hành thuộc release; sao chép/cài vào máy chủ thuộc deploy; kiểm tra ứng dụng trên máy chủ là một phần xác minh sau deploy.

**Bài tập 2 — Tìm lỗ hổng của pipeline.** CI một dự án chỉ chạy `npm run build`, trong khi chức năng tính tiền dùng SQL và có migration. Hãy đề xuất ba bước bổ sung quan trọng nhất và giải thích lỗi nào mỗi bước có thể phát hiện.

*Gợi ý:* Unit test công thức và điều kiện biên; integration test với database/migration; smoke test trên staging hoặc môi trường tương đương.

**Bài tập 3 — Phân tích phiên bản.** Staging đã kiểm tra artifact A với digest X. Khi triển khai production, đội chạy lại lệnh build và tạo artifact B có digest Y. Vì sao kết quả staging chưa bảo đảm cho B? Cần điều chỉnh quy trình như thế nào?

*Gợi ý:* Hai artifact có thể không cùng nội dung do khác phụ thuộc hoặc môi trường. Lưu và tái sử dụng artifact đã kiểm tra; đối chiếu digest tại điểm triển khai.

**Bài tập 4 — Thiết kế migration.** Bản mới chuyển dữ liệu từ cột `address` sang `shipping_address`, trong khi có nhiều instance ứng dụng cũ đang chạy. Hãy đề xuất thứ tự thay đổi để không làm mất khả năng phục vụ của phiên bản cũ.

*Gợi ý:* Thêm trường mới, hỗ trợ giai đoạn chuyển đổi dữ liệu, backfill và giám sát, rồi mới bỏ trường cũ sau khi mọi thành phần không còn dùng nó.

**Bài tập 5 — Chọn chiến lược triển khai.** Một API có 100.000 lượt gọi mỗi giờ và cần độ sẵn sàng cao. Một tính năng vừa sửa ảnh hưởng đến logic xử lý đơn. Hãy so sánh triển khai toàn bộ ngay với canary, đề xuất metric để quyết định mở rộng hoặc dừng.

*Gợi ý:* Theo dõi tỉ lệ lỗi, độ trễ, tỉ lệ tạo đơn thành công và lỗi dữ liệu; cân nhắc chi phí định tuyến lưu lượng và tính tương thích khi chạy đồng thời nhiều phiên bản.

## 14. Tự kiểm tra trước khi kết thúc bài

Hãy thử trả lời các câu sau mà không xem lại nội dung:

1. Vì sao “build thành công” chưa đồng nghĩa “an toàn để triển khai”?
2. Continuous Integration, Continuous Delivery và Continuous Deployment khác nhau ở điểm nào?
3. Artifact có thể truy vết về commit và digest mang lại lợi ích gì?
4. Unit test và integration test phát hiện những nhóm lỗi khác nhau ra sao?
5. Vì sao migration cơ sở dữ liệu cần tính đến phiên bản ứng dụng đang chạy?
6. Sau triển khai, cần quan sát điều gì để quyết định tiếp tục hoặc khôi phục?

**Điểm cốt lõi:** CI rút ngắn vòng phản hồi khi tích hợp mã; quy trình tạo bản phát hành giữ cho phiên bản có định danh và có thể truy vết; các cổng kiểm tra trước và sau triển khai giúp biến “chương trình chạy được” thành “hệ thống đủ điều kiện phục vụ người dùng”. Chất lượng phát hành đến từ sự kết hợp giữa kiểm thử đúng rủi ro, kiểm soát môi trường, dữ liệu, phụ thuộc và phản hồi vận hành — không phải từ một biểu tượng pipeline màu xanh.

