# Đưa fitness function kiến trúc vào quy trình CI với thông báo vi phạm rõ ràng

## 1. Vì sao cần kiểm tra kiến trúc tự động?

Clean Architecture đặt ra các quy tắc như Domain không phụ thuộc framework, Application không phụ thuộc adapter và dependency phải hướng vào trong. Khi dự án lớn dần, một import tiện tay hoặc một module gọi trực tiếp database có thể làm các quy tắc này suy yếu mà unit test nghiệp vụ vẫn xanh.

**Architecture fitness function** là một phép kiểm tra tự động, có thể lặp lại, dùng để đo một thuộc tính kiến trúc và báo khi thuộc tính đó bị vi phạm. Ví dụ:

- Domain không import HTTP controller, ORM hoặc thư viện giao diện.
- Application không phụ thuộc implementation của adapter.
- Các module không tạo dependency cycle.
- Adapter chỉ gọi module khác qua contract được phép.

Đưa fitness function vào CI biến quy tắc kiến trúc thành một quality gate có phản hồi ngay trong pull request. Người viết code biết file nào vi phạm, phụ thuộc nào gây lỗi và nên sửa theo hướng nào.

### Kết quả học tập

Sau bài này, người học có thể:

1. Chuyển Dependency Rule thành các kiểm tra tự động có thể chạy local và CI.
2. Chọn fitness function có phạm vi rõ và tín hiệu đo được.
3. Thiết kế thông báo vi phạm gồm rule, file nguồn, dependency đích và hướng sửa.
4. Thiết lập CI gate để vi phạm nghiêm trọng làm thất bại build.
5. Xử lý nợ kiến trúc hiện hữu mà không mở rộng ngoại lệ vô thời hạn.
6. Kiểm thử chính fitness function để biết nó thực sự bắt được dependency sai.

## 2. Một fitness function tốt cần những thuộc tính nào?

Một quy tắc kiến trúc chỉ hữu ích khi nhóm có thể hiểu và hành động dựa trên kết quả:

| Thuộc tính | Câu hỏi cần trả lời |
| --- | --- |
| Có thể đo | Kiểm tra chính xác thuộc tính nào? |
| Tự động | Có thể chạy lặp lại mà không cần người đọc code thủ công không? |
| Có thể tái lập | Cùng commit và cấu hình có cho cùng kết quả không? |
| Có ngưỡng rõ | Vi phạm nào làm CI fail, vi phạm nào chỉ cảnh báo? |
| Có chủ sở hữu | Ai chịu trách nhiệm sửa rule hoặc xử lý ngoại lệ? |
| Có thông báo hành động được | Người sửa biết file, dependency, lý do và hướng khắc phục không? |

Fitness function không phải tên gọi khác của mọi test. Unit test xác minh hành vi của một đơn vị; architecture fitness function xác minh thuộc tính cấu trúc hoặc ràng buộc chất lượng ở cấp module/hệ thống.

## 3. Chọn các thuộc tính cần bảo vệ

Với một ứng dụng theo Clean Architecture, có thể bắt đầu từ các quy tắc:

| Thuộc tính | Điều kiện mong muốn | Mức xử lý gợi ý |
| --- | --- | --- |
| Dependency direction | Domain không phụ thuộc Application hoặc adapter | Error |
| Application boundary | Application không import adapter/framework cụ thể | Error |
| Acyclic dependencies | Module không tạo vòng phụ thuộc | Error |
| Module ownership | Module chỉ dùng public API của module khác | Error hoặc warning khi chuyển đổi |
| Layering exception | Ngoại lệ legacy được giới hạn và có thời hạn | Warning có chủ sở hữu |

Không nên bắt đầu bằng hàng chục rule mơ hồ. Chọn một vài quy tắc bảo vệ rủi ro lớn nhất, chạy thử trên codebase và xác nhận chúng phản ánh kiến trúc mà nhóm thực sự muốn duy trì.

### 3.1. Sơ đồ dependency mong muốn

~~~mermaid
flowchart TB
  AD["Adapters / Frameworks"]
  AP["Application"]
  D["Domain"]
  AD --> AP
  AP --> D
  AD --> D
~~~

Mũi tên biểu thị chiều phụ thuộc mã nguồn. Domain không biết Application hoặc adapter. Application có thể dùng Domain và abstraction do Application sở hữu. Adapter triển khai các abstraction đó và được phép phụ thuộc vào các lớp bên trong.

## 4. Ví dụ: kiểm tra Dependency Rule bằng dependency-cruiser

Với dự án TypeScript/JavaScript, dependency-cruiser có thể phân tích import/require và phát hiện dependency trái quy tắc. Cài công cụ ở development dependency và commit lockfile để local/CI dùng cùng phiên bản:

~~~bash
npm install --save-dev dependency-cruiser
~~~

Tạo file cấu hình .dependency-cruiser.cjs ở root dự án:

~~~js
module.exports = {
  forbidden: [
    {
      name: "domain-no-outward-dependencies",
      comment:
        "Domain chỉ được phụ thuộc vào Domain và thư viện nền tảng; chuyển abstraction vào trong hoặc mapping ra adapter.",
      severity: "error",
      from: {
        path: "^src/domain(?:/|$)",
      },
      to: {
        path: "^src/(?:application|adapters|infrastructure|presentation)(?:/|$)",
      },
    },
    {
      name: "application-no-adapter-dependencies",
      comment:
        "Application sở hữu port; implementation HTTP, database và framework phải nằm ở adapter.",
      severity: "error",
      from: {
        path: "^src/application(?:/|$)",
      },
      to: {
        path: "^src/(?:adapters|infrastructure|presentation)(?:/|$)",
      },
    },
    {
      name: "no-circular-dependencies",
      comment:
        "Loại bỏ vòng phụ thuộc bằng cách tách contract hoặc chuyển trách nhiệm về module sở hữu abstraction.",
      severity: "error",
      from: {},
      to: {
        circular: true,
      },
    },
  ],
  options: {
    doNotFollow: {
      path: "node_modules",
    },
    tsPreCompilationDeps: true,
  },
};
~~~

Các đường dẫn trong rule phải khớp với cấu trúc thật của repository. Nếu dự án dùng alias trong tsconfig, cấu hình resolver tương ứng để công cụ phân tích được dependency sau khi resolve; nếu không, một số import alias có thể bị báo unresolved hoặc không được kiểm tra như mong đợi.

### 4.1. Đưa lệnh kiểm tra vào package script

~~~json
{
  "scripts": {
    "architecture:check": "depcruise --config .dependency-cruiser.cjs --output-type err-long src"
  }
}
~~~

Chạy local trước khi mở pull request:

~~~bash
npm run architecture:check
~~~

err-long tạo báo cáo dạng văn bản có rule và dependency vi phạm; severity error làm lệnh trả mã thoát khác 0 khi có vi phạm. Có thể đổi output format nếu nhóm muốn lưu báo cáo máy đọc được, nhưng thông tin hiển thị cho người sửa vẫn cần rõ.

## 5. Thông báo vi phạm phải giúp người viết sửa được

Một báo cáo hữu ích cần trả lời bốn câu hỏi:

1. **Rule nào bị vi phạm?** Dùng tên ổn định như domain-no-outward-dependencies.
2. **File nào tạo dependency?** Ví dụ src/domain/enrollment.ts.
3. **Dependency đi tới đâu?** Ví dụ src/adapters/http/enrollment-controller.ts.
4. **Sửa thế nào?** Chuyển HTTP mapping ra adapter; nếu Domain cần hành vi trừu tượng, đặt contract ở vòng trong.

Ví dụ thông báo mong muốn:

~~~text
ERROR domain-no-outward-dependencies
  from: src/domain/enrollment.ts
  to:   src/adapters/http/enrollment-controller.ts
  why:  Domain must not depend on an outer adapter.
  fix:  Move HTTP mapping to the controller/presenter adapter.
~~~

Đây là định dạng minh họa để diễn giải kết quả. Nội dung chính xác do output format và phiên bản công cụ quyết định. Tên rule và comment trong cấu hình nên đủ cụ thể để người đọc hiểu nguyên nhân mà không phải hỏi người viết rule.

### 5.1. Viết rule theo trách nhiệm, không theo tên file tùy tiện

Rule tốt mô tả một ranh giới kiến trúc. Ví dụ application-no-adapter-dependencies có ý nghĩa lâu dài hơn rule cấm một file tên PrismaRepository cụ thể. Khi đổi ORM hoặc framework, nguyên tắc vẫn còn giá trị.

Tránh rule quá rộng kiểu “không được import bất kỳ package bên ngoài nào” nếu Domain vẫn được phép dùng thư viện giá trị thuần, hoặc rule quá hẹp chỉ chặn một đường dẫn nhưng bỏ qua các alias khác.

## 6. Chứng minh fitness function bắt được vi phạm

Một rule luôn báo PASS chưa chắc là rule tốt; có thể nó không quét đúng source root hoặc resolver chưa nhận diện import. Hãy kiểm tra cả trường hợp hợp lệ lẫn cố ý vi phạm.

Giả sử file Domain tạm thời có import sai:

~~~ts
// src/domain/enrollment.ts — ví dụ cố ý vi phạm
import { HttpResponse } from "../adapters/http/http-response";

export class Enrollment {
  // ...
}
~~~

Chạy:

~~~bash
npm run architecture:check
~~~

Kết quả mong đợi: lệnh thất bại và báo rule domain-no-outward-dependencies, file src/domain/enrollment.ts cùng dependency HTTP. Sau khi bỏ import và giữ Domain độc lập với response type, chạy lại phải PASS.

Có thể biến kiểm tra này thành một kiểm thử cấu hình riêng trong CI hoặc script kiểm chứng rule:

| Fixture | Kết quả mong đợi |
| --- | --- |
| Domain import Domain | PASS |
| Application import Domain | PASS |
| Adapter import Application port | PASS |
| Domain import HTTP adapter | FAIL |
| Application import database adapter | FAIL |
| Hai module tạo dependency cycle | FAIL |

Nếu không có fixture tự động, ít nhất hãy xác nhận rule bằng một dependency cố ý sai trong nhánh thử nghiệm rồi loại bỏ trước khi merge. Đừng chỉ dựa vào việc lệnh chạy không lỗi.

## 7. Đưa fitness function vào CI

Fitness function phải chạy trên pull request để vi phạm được phát hiện trước khi merge. Một job GitHub Actions tối thiểu:

~~~yaml
name: Architecture checks

on:
  pull_request:
  push:
    branches: [main]

jobs:
  architecture:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with:
          node-version: 22
          cache: npm
      - run: npm ci
      - name: Check architecture boundaries
        run: npm run architecture:check
~~~

Job dùng lockfile để cài đúng phiên bản công cụ. Khi rule severity là error, dependency vi phạm làm step fail và pull request không thể đạt required check cho đến khi được sửa hoặc ngoại lệ được review.

Đặt job làm required status check ở branch protection nếu nhóm muốn bảo đảm không merge khi fitness function thất bại. Chạy lệnh chỉ trên máy developer mà không có CI gate thì không ngăn được vi phạm mới đi vào nhánh chính.

### 7.1. Vị trí trong pipeline

Một pipeline thường có thể chạy:

1. Install dependency từ lockfile.
2. Format/lint và typecheck.
3. Architecture fitness functions.
4. Unit và integration tests.
5. Build/package.
6. Các kiểm tra E2E hoặc security theo mức cần thiết.

Có thể chạy architecture check sớm vì nó thường nhanh và giúp phản hồi ngay khi có import sai. Nếu cần, chạy song song với lint/typecheck; điều quan trọng là kết quả vẫn là required check.

## 8. Xử lý nợ kiến trúc và ngoại lệ

Codebase cũ có thể đã tồn tại vi phạm trước khi fitness function được thêm. Bật tất cả rule ở mức error ngay có thể làm CI đỏ trên mọi pull request, kể cả thay đổi không tạo thêm nợ. Nhưng bỏ qua toàn bộ vi phạm cũng khiến rule mất tác dụng.

Một lộ trình thực tế:

1. Chạy báo cáo ban đầu và phân nhóm vi phạm theo rule/module.
2. Chọn một số ranh giới quan trọng để chặn vi phạm mới trước.
3. Ghi nhận ngoại lệ cụ thể với lý do, owner và ngày hết hạn.
4. Không dùng wildcard rộng để bỏ qua cả thư mục hoặc cả loại dependency.
5. Xử lý dần nợ cũ; nâng warning thành error khi module đã sạch.
6. Định kỳ xem lại ngoại lệ và xóa ngay khi không còn cần.

Nếu công cụ hỗ trợ baseline, dùng baseline được review và cập nhật có chủ đích. Baseline không được trở thành danh sách miễn trừ vô thời hạn; cần theo dõi số vi phạm cũ và ngăn số vi phạm mới tăng lên.

### 8.1. Khi nào nên dùng warning?

- **Error:** quy tắc cốt lõi mới, có thể sửa ngay và không có ngoại lệ hợp lệ.
- **Warning:** nợ kiến trúc đang được chuyển đổi hoặc rule mới cần hiệu chỉnh.
- **Metric:** xu hướng như số dependency xuyên module hoặc độ phức tạp; dùng để theo dõi thay đổi, không nhất thiết chặn từng pull request.

Không hạ severity chỉ để làm CI xanh. Nếu có ngoại lệ, ghi rõ phạm vi và kế hoạch xử lý.

## 9. Mở rộng fitness function theo nhu cầu

Sau khi dependency direction được bảo vệ, có thể thêm các phép đo khác:

| Thuộc tính | Fitness function có thể dùng |
| --- | --- |
| Module boundary | Chặn import private path của module khác |
| Dependency cycle | Phát hiện chu trình giữa package/module |
| API compatibility | So sánh schema OpenAPI hoặc event contract |
| Migration safety | Kiểm tra migration có thứ tự và có thể chạy trên database test |
| Runtime performance | Đo latency của hành trình trọng yếu trong môi trường kiểm soát |
| Security boundary | Kiểm tra dependency dễ tổn thương hoặc rule cấm secret |

Chỉ thêm rule khi có rủi ro cụ thể và người sở hữu kết quả. Không gom lint, security scan, performance benchmark và dependency rule vào một thông báo chung khiến người sửa không biết cần hành động ở đâu.

## 10. Theo dõi chất lượng của chính fitness function

Fitness function cũng cần được bảo trì:

- Rule có còn phản ánh kiến trúc hiện tại không?
- Có đường import alias hoặc generated code khiến rule bỏ sót không?
- Có false positive làm developer thường xuyên suppress không?
- Thời gian chạy có đủ nhanh để giữ trong pull request không?
- Báo cáo có rule name, source, target và hướng sửa không?
- Có fixture chứng minh rule bắt vi phạm không?
- Ngoại lệ có owner, lý do và ngày xem xét lại không?

Nếu rule báo lỗi sai hoặc không bắt được lỗi thật, cần sửa rule/resolver và fixture. Đừng chỉ sửa source code để làm cho báo cáo biến mất.

## 11. Những sai lầm thường gặp

- **Chỉ chạy architecture check trên máy cá nhân:** CI không bảo vệ nhánh chính.
- **Rule không có thông báo giải thích:** developer phải tự đoán vì sao import bị cấm.
- **Rule quá rộng:** chặn cả dependency hợp lệ và tạo nhiều false positive.
- **Rule quá hẹp:** chỉ chặn một folder/file, bỏ lọt đường phụ thuộc khác.
- **Không kiểm tra rule bằng fixture sai:** lệnh PASS dù cấu hình không quét đúng.
- **Tắt rule khi CI đỏ:** nợ kiến trúc tăng mà không có quyết định rõ.
- **Baseline không có owner/expiry:** ngoại lệ trở thành kiến trúc mặc định.
- **Dùng E2E test để kiểm tra dependency direction:** feedback chậm và không đúng loại bằng chứng.
- **Chỉ nhìn số lượng violation:** không phân biệt vi phạm cốt lõi với metric xu hướng.

## 12. Checklist triển khai

- [ ] Mỗi fitness function mô tả một thuộc tính kiến trúc có thể đo.
- [ ] Rule có tên ổn định, severity và lý do dễ hiểu.
- [ ] Dependency Rule được chuyển thành rule theo layer/module thực tế.
- [ ] Resolver nhận diện đúng alias và source root.
- [ ] Có fixture PASS cho dependency hợp lệ và fixture FAIL cho dependency sai.
- [ ] Local command và CI dùng cùng config/phiên bản công cụ.
- [ ] CI chạy trên pull request và là required check khi phù hợp.
- [ ] Báo cáo chỉ rõ rule, file nguồn, dependency đích và cách sửa.
- [ ] Vi phạm legacy có owner, lý do và thời hạn.
- [ ] Không suppress rule bằng ngoại lệ rộng hoặc vô thời hạn.
- [ ] Có người chịu trách nhiệm duy trì fitness function.

## 13. Bài tập thực hành

Một dự án Clean Architecture có các thư mục domain, application, adapters và infrastructure. Gần đây Domain bắt đầu import một HTTP response type; Application gọi trực tiếp ORM client; hai module application phụ thuộc vòng vào nhau. CI hiện chỉ chạy lint và unit test.

**Yêu cầu:**

1. Viết ba fitness function để chặn các dependency sai nêu trên.
2. Đặt tên rule, severity và comment giải thích cách sửa.
3. Chạy rule với một fixture hợp lệ và các fixture cố ý vi phạm.
4. Tạo package script để developer chạy cùng lệnh tại local.
5. Thêm job CI chạy trên pull request và làm required check.
6. Đề xuất cách xử lý vi phạm legacy mà không miễn trừ toàn bộ module.
7. Định nghĩa format thông báo để developer tìm được file nguồn, dependency đích và hướng sửa.
8. Chọn thêm một fitness function có giá trị cho module, chẳng hạn contract compatibility hoặc module boundary.

**Gợi ý tự đánh giá:** nếu Domain import adapter, CI phải fail với rule cụ thể và hai đường dẫn. Nếu dependency hợp lệ, CI phải pass. Người sửa có thể hiểu cách khắc phục chỉ từ báo cáo và không cần hỏi người viết rule.

## 14. Tổng kết

Fitness function kiến trúc biến các nguyên tắc như Dependency Rule, module boundary và dependency cycle thành kiểm tra tự động có thể chạy lặp lại. Hãy chọn thuộc tính có rủi ro rõ, đặt tên rule và thông báo có thể hành động, rồi chạy cùng cấu hình ở local và CI.

CI chỉ thực sự bảo vệ kiến trúc khi vi phạm quan trọng làm required check thất bại, còn ngoại lệ legacy có phạm vi, owner và thời hạn. Kiểm thử cả trường hợp hợp lệ lẫn cố ý vi phạm để chứng minh fitness function hoạt động. Nhờ vậy, nhóm có phản hồi sớm và giữ cấu trúc Clean Architecture ổn định khi hệ thống phát triển.
