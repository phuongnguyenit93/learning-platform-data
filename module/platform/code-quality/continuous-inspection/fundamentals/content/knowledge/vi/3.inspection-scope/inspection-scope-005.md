# Kiểm tra chuẩn mã, mẫu lỗi, phụ thuộc và ranh giới kiến trúc

Đánh giá chất lượng mã liên tục cần xác định rõ **đang kiểm tra điều gì và vì sao**. Một pipeline chỉ chạy linter hoặc chỉ đếm coverage chưa đủ để phát hiện mọi rủi ro. Chất lượng mã còn phụ thuộc vào việc mã có tuân theo quy ước của nhóm hay không, có chứa mẫu triển khai dễ gây lỗi hay không, các thư viện bên ngoài có an toàn và phù hợp hay không, và các module có tôn trọng ranh giới kiến trúc đã thiết kế hay không.

Bốn phạm vi này bổ sung cho nhau. Chuẩn mã giúp mã nhất quán và dễ đọc; kiểm tra mẫu lỗi tìm các cấu trúc có khả năng gây lỗi khi chạy; kiểm tra phụ thuộc đánh giá rủi ro đến từ thư viện và thành phần bên ngoài; kiểm tra ranh giới kiến trúc giữ cho các module phụ thuộc đúng chiều và giao tiếp qua những hợp đồng đã định. Nhóm nên đưa các kiểm tra phù hợp vào commit, pull request (PR) và CI bằng rule, quality profile và quality gate, sau đó theo dõi kết quả trên mã mới để cải tiến dựa trên bằng chứng.

## 1. Bốn phạm vi kiểm tra

| Phạm vi | Câu hỏi chính | Ví dụ vấn đề | Cách kiểm tra thường gặp |
|---|---|---|---|
| Chuẩn mã | Mã có tuân theo quy ước và dễ bảo trì không? | Tên biến khó hiểu, import thừa, định dạng không thống nhất, API dùng sai quy ước | Formatter, linter, rule tĩnh và rule riêng của dự án |
| Mẫu lỗi | Cấu trúc mã có thể gây lỗi khi chạy không? | Giá trị null không được xử lý, đóng tài nguyên thiếu, nuốt exception, điều kiện biên sai | Static analysis, kiểm thử, rule phát hiện lỗi và kiểm tra luồng dữ liệu |
| Phụ thuộc | Thành phần bên ngoài có an toàn, được quản lý và phù hợp không? | Thư viện có lỗ hổng, phiên bản không được hỗ trợ, dependency bắc cầu ngoài dự kiến | Phân tích dependency manifest/lockfile, Software Composition Analysis (SCA), kiểm tra giấy phép theo chính sách |
| Ranh giới kiến trúc | Module có phụ thuộc đúng chiều và đúng hợp đồng không? | Domain gọi trực tiếp database adapter, vòng phụ thuộc, module truy cập nội bộ của module khác | Architecture test, kiểm tra import/package, rule phụ thuộc và phân tích đồ thị module |

Không nên xem bốn phạm vi là bốn công cụ độc lập phải chạy cùng một cách ở mọi dự án. Chọn công cụ theo ngôn ngữ, kiến trúc, mức độ rủi ro và chi phí phản hồi. Một số kiểm tra có thể chạy ngay trong IDE hoặc pre-commit; một số cần toàn bộ repository, lockfile, dữ liệu build hay thông tin lỗ hổng cập nhật nên phù hợp hơn với CI.

## 2. Kiểm tra chuẩn mã

Chuẩn mã là tập quy ước giúp nhiều người có thể đọc, sửa và xem xét cùng một codebase. Phạm vi này thường gồm định dạng, cách đặt tên, tổ chức import, quy tắc sử dụng ngôn ngữ, cách xử lý lỗi và các quy ước thiết kế ở cấp hàm hoặc lớp.

### Những gì nên kiểm tra

- **Định dạng:** thụt lề, dấu ngoặc, xuống dòng, dấu phẩy và cách trình bày biểu thức. Formatter tự động thường phù hợp hơn việc yêu cầu reviewer tranh luận về từng khoảng trắng.
- **Đặt tên và cấu trúc:** tên biến, hàm, lớp và module cần phản ánh trách nhiệm; tránh viết tắt khó hiểu hoặc tên chung chung như `data`, `manager`, `helper` khi không có ngữ cảnh.
- **Sử dụng ngôn ngữ và API:** phát hiện import không dùng, biến không được đọc, chuyển kiểu đáng ngờ, API lỗi thời hoặc cách dùng thư viện không theo khuyến nghị.
- **Khả năng bảo trì:** hàm quá dài, quá nhiều tham số, logic lồng nhau sâu hoặc trách nhiệm không rõ ràng. Các chỉ số complexity có thể giúp tìm vùng cần xem xét, nhưng không tự quyết định cách tái cấu trúc.
- **Quy ước của dự án:** ví dụ yêu cầu dùng kiểu dữ liệu bất biến ở một số lớp, quy định cách ghi log, hoặc cấm gọi trực tiếp một API nội bộ từ tầng giao diện.

Nên tự động hóa các quy tắc có cách diễn giải rõ ràng và ít phụ thuộc sở thích cá nhân. Formatter xử lý phần trình bày; linter và static analyzer xử lý những quy tắc có thể xác định bằng cú pháp hoặc ngữ nghĩa. Reviewer dành thời gian cho lựa chọn thiết kế, tính đúng của nghiệp vụ và mức độ dễ hiểu mà công cụ khó đánh giá.

Ví dụ, một rule có thể yêu cầu không để lại import chưa dùng:

```typescript
import { calculateTax } from "./tax";
import { formatCurrency } from "./currency";

export function showTotal(total: number): string {
  return formatCurrency(total);
}
```

Nếu `calculateTax` không được sử dụng, linter có thể phát hiện và yêu cầu xóa import. Đây là lỗi đơn giản, có thể phản hồi ngay trên máy lập trình viên. Trong khi đó, quyết định `showTotal` có nên chịu trách nhiệm tính thuế hay chỉ định dạng số tiền cần xem xét theo thiết kế và ngữ cảnh nghiệp vụ.

### Tránh biến chuẩn mã thành danh sách sở thích

Mỗi rule nên có mục tiêu cụ thể: giảm lỗi, tăng tính nhất quán hoặc giảm chi phí bảo trì. Trước khi bật rule, nhóm cần trả lời rule phát hiện điều gì, áp dụng cho ngôn ngữ và thư mục nào, mức độ ảnh hưởng ra sao, có trường hợp hợp lệ nào bị báo nhầm và cách sửa được đề xuất là gì. Những quy ước thuần thẩm mỹ nên được xử lý bằng formatter nếu có thể, tránh tạo nhiều cảnh báo gây nhiễu trong PR.

## 3. Kiểm tra các mẫu lỗi

Mẫu lỗi là cấu trúc mã hoặc cách sử dụng API thường dẫn đến hành vi sai trong một số điều kiện. Static analysis có thể phát hiện nhiều trường hợp mà không cần chạy chương trình; kiểm thử vẫn cần thiết để xác nhận hành vi với dữ liệu và môi trường thực tế.

Một số nhóm mẫu lỗi phổ biến:

1. **Giá trị rỗng và điều kiện biên:** dereference giá trị null/undefined, truy cập phần tử ngoài phạm vi, giả định chuỗi hoặc collection luôn có dữ liệu, xử lý sai số 0 hoặc giá trị âm.
2. **Tài nguyên và vòng đời:** mở file, socket, stream, transaction hoặc lock nhưng không giải phóng ở mọi nhánh; giữ tài nguyên lâu hơn cần thiết.
3. **Ngoại lệ và kết quả lỗi:** bắt exception quá rộng rồi bỏ qua, trả về giá trị mặc định khiến lỗi bị che khuất, hoặc ghi log mà không truyền lỗi đến nơi có thể xử lý.
4. **Đồng thời và trạng thái chia sẻ:** cập nhật dữ liệu dùng chung mà không đồng bộ phù hợp, tạo race condition, giữ lock quá lâu hoặc dùng trạng thái có thể thay đổi ở nhiều luồng.
5. **Truy vấn và xử lý dữ liệu:** nối chuỗi đầu vào trực tiếp vào câu truy vấn, xử lý sai encoding, bỏ qua kiểm tra dữ liệu hoặc không giới hạn kích thước đầu vào.
6. **Luồng điều khiển:** nhánh điều kiện không thể đạt tới, điều kiện bị đảo, thiếu nhánh xử lý hoặc logic lặp lại nhưng không tiến tới điều kiện dừng.

Ví dụ về việc giải phóng tài nguyên trong mọi trường hợp:

```typescript
async function loadConfig(path: string): Promise<string> {
  const file = await openFile(path);
  try {
    return await file.readText();
  } finally {
    await file.close();
  }
}
```

Khối `finally` bảo đảm thao tác đóng file vẫn được gọi khi đọc thành công hoặc phát sinh lỗi. Rule tĩnh có thể phát hiện một số đường đi thiếu thao tác giải phóng; kiểm thử và xem xét luồng thực thi giúp xác nhận cách xử lý phù hợp với API cụ thể.

Không phải mọi cảnh báo đều là lỗi thực tế. Một rule có thể không hiểu điều kiện bảo đảm từ framework hoặc từ kiểm tra trước đó. Khi gặp cảnh báo, hãy đọc vị trí mã, luồng dữ liệu, điều kiện thực thi và hợp đồng API. Nếu đó là false positive, ghi nhận lý do và giới hạn suppression vào đúng dòng hoặc vùng mã cần thiết. Không tắt cả rule chỉ vì một trường hợp đặc biệt.

## 4. Kiểm tra phụ thuộc

Ứng dụng thường dựa vào thư viện, framework, plugin và công cụ do bên thứ ba phát hành. Mỗi dependency đưa thêm mã và một chuỗi phụ thuộc vào hệ thống. Vì vậy, đánh giá chất lượng mã cần xem cả thành phần bên ngoài mà ứng dụng sử dụng.

### Các khía cạnh cần xem xét

- **Lỗ hổng đã công bố:** đối chiếu tên và phiên bản dependency với nguồn dữ liệu lỗ hổng mà công cụ SCA sử dụng. Đánh giá mức độ nghiêm trọng, phiên bản bị ảnh hưởng và điều kiện ứng dụng thực sự gọi đến phần mã có rủi ro.
- **Phiên bản và khả năng hỗ trợ:** nhận diện thư viện quá cũ, đã hết hỗ trợ hoặc có bản vá quan trọng. Phiên bản mới nhất không phải lúc nào cũng là lựa chọn phù hợp; cần cân nhắc tương thích và thay đổi phá vỡ API.
- **Dependency bắc cầu:** kiểm tra các thư viện được kéo vào gián tiếp. Một dependency trực tiếp có thể bổ sung nhiều thành phần bắc cầu mà lập trình viên không khai báo rõ.
- **Nguồn và tính tái lập:** dùng registry đáng tin cậy, khóa phiên bản phù hợp và lưu lockfile khi hệ sinh thái hỗ trợ. Build từ cùng commit cần giải quyết được cùng đồ thị phụ thuộc theo chính sách của dự án.
- **Giấy phép và chính sách sử dụng:** nếu tổ chức có yêu cầu về giấy phép, kiểm tra loại giấy phép và nghĩa vụ phân phối trước khi đưa dependency vào sản phẩm.
- **Mức độ cần thiết:** xem dependency có thực sự được dùng không, có thể thay bằng chức năng sẵn có hay không, và chi phí bảo trì của nó có tương xứng với lợi ích không.

Ví dụ, một thư viện trực tiếp có thể phụ thuộc vào một gói xử lý nén ở phiên bản cũ. Khi công cụ SCA báo lỗ hổng ở gói bắc cầu, nhóm cần xác định dependency nào đưa gói đó vào, phiên bản đã được vá, khả năng nâng cấp và ảnh hưởng đến build/test. Chỉ xóa thư viện trực tiếp khi thấy tên nó trong cảnh báo có thể không giải quyết được vấn đề nếu gói bắc cầu còn được dependency khác sử dụng.

### Phân loại và xử lý cảnh báo phụ thuộc

Không nên xử lý mọi cảnh báo chỉ dựa trên một điểm số. Hãy kết hợp mức độ nghiêm trọng từ nguồn dữ liệu, khả năng khai thác trong cách ứng dụng sử dụng thư viện, mức độ phơi lộ, phiên bản vá và khả năng triển khai bản cập nhật. Một lỗ hổng nghiêm trọng trong thành phần có thể truy cập từ luồng đầu vào bên ngoài thường cần ưu tiên cao hơn một cảnh báo không liên quan đến cấu hình sử dụng thực tế; tuy nhiên, kết luận phải dựa trên bằng chứng và quy trình chấp nhận rủi ro của tổ chức.

Nếu chưa thể nâng cấp ngay, ghi rõ dependency bị ảnh hưởng, lý do trì hoãn, biện pháp giảm thiểu, người chịu trách nhiệm và thời điểm xem xét lại. Không tạo ngoại lệ chung cho toàn bộ dependency hoặc bỏ qua báo cáo chỉ để pipeline chuyển sang xanh.

## 5. Kiểm tra ranh giới kiến trúc

Ranh giới kiến trúc xác định module nào được phép phụ thuộc vào module nào, nơi đặt logic nghiệp vụ, và cách các thành phần giao tiếp. Một codebase có thể tuân thủ formatter và không có cảnh báo null nhưng vẫn khó bảo trì nếu các tầng gọi chéo tùy tiện hoặc module nào cũng truy cập trực tiếp vào cơ sở dữ liệu.

### Những vi phạm thường gặp

- **Sai chiều phụ thuộc:** tầng nghiệp vụ phụ thuộc trực tiếp vào framework web hoặc adapter cơ sở dữ liệu, khiến logic cốt lõi khó kiểm thử và khó thay thế hạ tầng.
- **Vòng phụ thuộc:** module A cần B trong khi B lại cần A; thay đổi ở một module có thể lan sang module kia và làm thứ tự khởi tạo phức tạp.
- **Xâm phạm nội bộ:** một module truy cập lớp hoặc package được xem là chi tiết triển khai riêng của module khác thay vì dùng API công khai.
- **Gắn kết sai trách nhiệm:** module chứa nhiều chức năng không liên quan, hoặc một thay đổi nghiệp vụ buộc phải sửa nhiều tầng không cần thiết.
- **Bỏ qua hợp đồng:** thành phần gọi không tuân theo giao diện, schema hoặc quy tắc tương thích mà module cung cấp.

Ví dụ với kiến trúc phân lớp, có thể quy định luồng phụ thuộc như sau:

```mermaid
flowchart TD
    UI[Tầng giao diện] --> APP[Tầng ứng dụng]
    APP --> DOMAIN[Tầng nghiệp vụ]
    INFRA[Tầng hạ tầng] --> APPPORT[Cổng / giao diện được khai báo]
    APP --> APPPORT
    DOMAIN -. Không phụ thuộc trực tiếp .-> INFRA
```

Sơ đồ chỉ minh họa một cách tổ chức. Ở mỗi dự án, nhóm phải xác định rõ module nào sở hữu interface và chiều phụ thuộc thực tế. Điểm quan trọng là logic nghiệp vụ không bị buộc vào chi tiết triển khai như framework hoặc driver cơ sở dữ liệu; adapter hạ tầng thực hiện các interface mà tầng trong định nghĩa.

Có thể tự động hóa ranh giới bằng architecture test, rule import/package hoặc kiểm tra đồ thị phụ thuộc. Ví dụ, một kiểm tra kiến trúc có thể thất bại khi package `domain` import package `infrastructure`, hoặc khi xuất hiện chu trình giữa các module. Các kiểm tra này nên nằm trong CI vì thường cần nhìn toàn bộ cấu trúc project. Một số rule import đơn giản vẫn có thể chạy cục bộ khi lập trình viên lưu file.

### Viết ranh giới thành quy tắc kiểm chứng được

Một quy tắc kiến trúc tốt nêu rõ:

- Module hoặc package nguồn và đích được áp dụng.
- Kiểu phụ thuộc được phép, bị cấm hoặc chỉ được phép qua interface.
- Ngoại lệ có căn cứ, phạm vi hẹp và người chịu trách nhiệm.
- Cách kiểm tra tự động và cách đọc lỗi khi quy tắc bị vi phạm.

Ví dụ ở mức mô tả, không gắn với cú pháp của một công cụ cụ thể:

```yaml
architecture_rules:
  - from: domain
    may_depend_on:
      - domain
      - application_ports
    must_not_depend_on:
      - web_framework
      - database_adapters
  - from: feature_a
    must_not_depend_on:
      - feature_b_internal
```

Khi kiến trúc thay đổi có chủ đích, cập nhật quy tắc và kiểm thử cùng PR để phản ánh thiết kế mới. Nếu chỉ thêm ngoại lệ để làm CI đạt mà không giải thích, quy tắc sẽ dần mất giá trị.

## 6. Chọn phạm vi theo rủi ro và thời điểm phản hồi

Không phải mọi rule đều cần chạy ở mọi thời điểm. Hãy cân nhắc độ nhanh, độ tin cậy của kết quả, phạm vi dữ liệu cần thiết và hậu quả nếu bỏ sót.

| Thời điểm | Phạm vi phù hợp | Mục tiêu |
|---|---|---|
| Trong IDE hoặc trước commit | Formatter, lint, rule chuẩn mã, một số mẫu lỗi dễ phát hiện, kiểm thử mục tiêu | Sửa vấn đề ngay khi lập trình viên còn hiểu rõ thay đổi |
| Khi mở/cập nhật PR | Phân tích tĩnh trên mã thay đổi, kiểm tra mẫu lỗi quan trọng, dependency scan, architecture test, test và báo cáo coverage | Đánh giá thay đổi theo chính sách chung trước khi merge |
| Trên nhánh chính hoặc theo lịch | Phân tích toàn repository, dependency inventory, kiểm tra xu hướng, kiểm thử rộng và rà soát cấu hình | Phát hiện vấn đề tích lũy và rủi ro không thể đánh giá đầy đủ trong từng PR |

Với kiểm tra phụ thuộc, có thể chạy nhanh khi manifest hoặc lockfile thay đổi và vẫn quét định kỳ để phát hiện lỗ hổng mới được công bố sau khi dependency đã được đưa vào. Với kiến trúc, kiểm tra toàn bộ đồ thị module khi PR thay đổi cấu trúc hoặc package; không nhất thiết chạy lại phân tích tốn kém cho mọi thay đổi tài liệu. Tuy vậy, các kiểm tra bắt buộc của dự án cần có quy tắc kích hoạt rõ ràng để tránh bỏ sót do cấu hình lọc file quá rộng.

Một luồng tổng quát có thể tổ chức như sau:

```mermaid
flowchart TD
    A[Thay đổi mã hoặc dependency] --> B[Kiểm tra nhanh: chuẩn mã và mẫu lỗi]
    B --> C{Kiểm tra cục bộ đạt?}
    C -- Không --> D[Sửa và chạy lại]
    D --> B
    C -- Có --> E[Commit và tạo/cập nhật PR]
    E --> F[CI: phân tích mã và kiểm thử]
    E --> G[CI: quét dependency]
    E --> H[CI: kiểm tra ranh giới kiến trúc]
    F --> I[Tổng hợp issue và metric]
    G --> I
    H --> I
    I --> J[Đánh giá quality gate]
    J --> K{Đạt chính sách?}
    K -- Không --> L[Phân loại, sửa hoặc đề xuất ngoại lệ có căn cứ]
    L --> E
    K -- Có --> M[Đủ điều kiện theo chính sách để merge]
```

Trong thực tế, pipeline có thể chạy song song các nhóm kiểm tra. Cần bảo đảm kết quả được gắn với đúng commit và trạng thái tổng hợp không đánh đồng bước bị bỏ qua hoặc thiếu báo cáo với bước đã đạt.

## 7. Kết nối phạm vi kiểm tra với rule, quality profile và quality gate

**Rule** mô tả một điều kiện cần phát hiện trong mã hoặc cấu hình. Rule có thể thuộc linter, static analyzer, SCA hoặc công cụ kiểm tra kiến trúc. **Quality profile** tập hợp các rule được chọn cho một ngôn ngữ, module hoặc loại phân tích, kèm mức độ ưu tiên và tham số. **Quality gate** đánh giá kết quả theo các điều kiện chất lượng đã thống nhất.

Không phải mọi công cụ đều dùng đúng ba tên gọi này. Một số hệ thống quản lý rule và policy dependency riêng; một số kiểm tra kiến trúc chạy như test trong build. Dù cách triển khai khác nhau, nhóm vẫn cần thống nhất quy tắc nào đang bật, phạm vi áp dụng, mức độ nghiêm trọng và điều kiện khiến PR bị chặn.

Khi thiết kế profile, nên phân nhóm rule theo mục đích:

- Chuẩn mã: rule về cú pháp, cách dùng ngôn ngữ, khả năng đọc và maintainability.
- Mẫu lỗi: rule có khả năng chỉ ra hành vi sai, lỗi tài nguyên, điều kiện biên hoặc luồng điều khiển đáng ngờ.
- Phụ thuộc: policy về lỗ hổng, phiên bản, nguồn, giấy phép và thành phần không được phép.
- Kiến trúc: policy về hướng phụ thuộc, module được phép truy cập và hợp đồng giữa các thành phần.

Mức độ cảnh báo nên phản ánh hậu quả và độ chắc chắn. Lỗi có thể gây sai dữ liệu hoặc làm lộ thông tin thường cần mức ưu tiên cao hơn vi phạm định dạng. Một cảnh báo kiến trúc có thể mang tính ngăn ngừa dài hạn; cần giải thích vì sao ranh giới đó quan trọng để nhóm hiểu và duy trì quy tắc.

Quality gate nên tập trung vào những điều kiện có thể hành động, đặc biệt với mã mới: không tạo issue nghiêm trọng thuộc nhóm bắt buộc xử lý, không thêm dependency vi phạm chính sách, không phá vỡ ranh giới kiến trúc, và đáp ứng các ngưỡng metric phù hợp như coverage hoặc duplication. Complexity có thể dùng làm tín hiệu xem xét thay đổi ở hàm hoặc module. Ngưỡng cụ thể phải do dự án quyết định dựa trên baseline và rủi ro; không có một bộ số áp dụng đúng cho mọi codebase.

## 8. Theo dõi mã mới và xử lý cảnh báo bằng bằng chứng

Với repository đã tồn tại lâu, bật đồng thời hàng trăm rule trên toàn bộ mã có thể tạo ra nhiều cảnh báo cũ và làm PR khó sử dụng. Nhóm có thể thiết lập baseline cho mã hiện tại, sau đó yêu cầu thay đổi mới không làm phát sinh thêm vấn đề thuộc chính sách. Cách này giúp cải thiện dần mà vẫn giữ được khả năng phát triển sản phẩm.

Khi đọc kết quả, phân biệt các trường hợp:

1. **Vấn đề mới do PR tạo ra:** xác nhận vị trí, rule, đường đi thực thi hoặc dependency bị tác động; sửa và chạy lại bước kiểm tra tương ứng.
2. **Vấn đề cũ nằm ngoài phần thay đổi:** ghi nhận và ưu tiên theo rủi ro, tần suất thay đổi và mức độ ảnh hưởng; không quy trách nhiệm cho PR hiện tại nếu không có quan hệ nhân quả.
3. **Vấn đề cũ trong vùng đang sửa:** cân nhắc xử lý cùng thay đổi nếu phạm vi hợp lý, vì nhóm đã có ngữ cảnh và đang tác động đến vùng mã đó.
4. **False positive:** cung cấp bằng chứng về điều kiện bảo đảm, hợp đồng API hoặc ngữ cảnh khiến rule không áp dụng; suppression phải có phạm vi hẹp và lý do dễ xem lại.
5. **Ngoại lệ được chấp nhận:** nêu người chịu trách nhiệm, lý do, tác động, biện pháp giảm thiểu và thời hạn xem xét. Ngoại lệ cần được lưu vết và rà soát khi điều kiện thay đổi.
6. **Thiếu dữ liệu hoặc bước chưa chạy:** sửa cấu hình, quyền truy cập, báo cáo hoặc điều kiện kích hoạt. Trạng thái không có kết quả không phải bằng chứng đạt.

Các chỉ số coverage, duplication và complexity giúp theo dõi những khía cạnh khác nhau của mã. Coverage phản ánh phần mã được thực thi trong kiểm thử; duplication chỉ ra đoạn lặp theo cách công cụ nhận diện; complexity giúp tìm logic có nhiều đường đi hoặc khó theo dõi. Chúng không thay thế việc kiểm tra dependency hay kiến trúc. Ngược lại, việc không có cảnh báo từ SCA hoặc architecture test cũng không chứng minh kiểm thử nghiệp vụ đầy đủ. Hãy đọc từng loại bằng chứng đúng với câu hỏi mà nó trả lời.

## 9. Ví dụ: thay đổi một chức năng thanh toán

Giả sử một PR bổ sung phương thức thanh toán mới. Trong lúc phát triển, lập trình viên chạy formatter và linter; công cụ phát hiện import thừa và một nhánh điều kiện chưa xử lý trường hợp số tiền bằng không. Họ sửa mã và bổ sung unit test cho các giá trị biên.

Khi PR được tạo, CI chạy static analysis và báo một mẫu lỗi liên quan đến việc bỏ qua kết quả lỗi từ dịch vụ thanh toán. Dependency scan đồng thời phát hiện thư viện HTTP đang dùng có phiên bản nằm trong dải bị ảnh hưởng bởi một lỗ hổng đã công bố. Architecture test phát hiện module nghiệp vụ mới import trực tiếp adapter của nhà cung cấp thanh toán, trái với quy tắc chỉ được gọi qua payment port.

Nhóm xử lý từng kết quả theo bằng chứng: truyền lỗi về tầng có thể xử lý và bổ sung kiểm thử; nâng cấp thư viện lên phiên bản đã vá sau khi xác nhận tương thích; chuyển phụ thuộc sang interface mà tầng nghiệp vụ sở hữu và để adapter triển khai interface đó. CI chạy lại trên commit cập nhật, quét dependency và kiểm tra đồ thị module lần nữa. Khi các kiểm tra bắt buộc đạt và báo cáo được gắn đúng commit, PR đáp ứng quality gate của nhóm.

Qua ví dụ này, mỗi phạm vi phát hiện một loại rủi ro khác nhau. Chuẩn mã giữ thay đổi dễ đọc; rule mẫu lỗi tìm hành vi có thể sai; kiểm tra dependency phát hiện rủi ro từ thư viện bên ngoài; kiểm tra kiến trúc bảo vệ cách các thành phần phụ thuộc. Kết hợp chúng trong vòng phản hồi liên tục giúp nhóm phát hiện vấn đề gần thời điểm phát sinh và ưu tiên sửa dựa trên tác động thực tế.
