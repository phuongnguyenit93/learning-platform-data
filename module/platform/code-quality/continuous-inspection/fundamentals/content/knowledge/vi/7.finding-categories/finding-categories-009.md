# Không cộng gộp cảnh báo trùng như các lỗi độc lập

Trong kiểm tra chất lượng mã liên tục, cùng một vấn đề có thể xuất hiện trong nhiều lần chạy CI, nhiều báo cáo hoặc nhiều công cụ phân tích. Nếu mỗi lần xuất hiện đều được cộng như một lỗi mới, nhóm sẽ đánh giá sai quy mô nợ chất lượng, ưu tiên xử lý không chính xác và có thể làm quality gate thất bại vì số đếm bị phóng đại. Ngược lại, nếu gộp các phát hiện chỉ vì chúng giống nhau về nội dung, những lỗi độc lập có thể bị che khuất.

Vì vậy, cần phân biệt **cảnh báo lặp lại**, **phát hiện trùng**, **nhiều vị trí có cùng mẫu vấn đề** và **các lỗi độc lập**. Mục tiêu của việc khử trùng lặp (deduplication) là nhận diện đúng cùng một phát hiện qua các lần phân tích, giữ nguyên bằng chứng và vị trí liên quan, đồng thời không làm mất các trường hợp riêng cần sửa. Đây là một phần quan trọng của việc phân loại cảnh báo và theo dõi chất lượng mã mới trong commit, pull request (PR) và CI.

## 1. Vì sao cảnh báo có thể xuất hiện nhiều lần?

Một cảnh báo có thể được ghi nhận lặp lại vì nhiều nguyên nhân khác nhau. Trước khi cộng số lượng hoặc đóng một issue, cần hiểu nó lặp theo cách nào.

### 1.1. Cùng một issue được báo lại ở nhiều lần quét

CI thường chạy phân tích mỗi khi có commit mới hoặc PR được cập nhật. Nếu một vấn đề chưa được sửa, scanner có thể phát hiện lại cùng rule tại cùng vị trí trong nhiều lần chạy. Đây thường là **cùng một issue còn tồn tại**, không phải lỗi mới phát sinh mỗi lần CI chạy.

Ví dụ, một hàm vẫn chứa thao tác truy cập dữ liệu không an toàn. CI phân tích commit thứ nhất, thứ hai và thứ ba đều báo cùng rule tại cùng hàm. Nếu báo cáo tổng hợp lịch sử chứa ba bản ghi mà không nhận diện cùng issue, dashboard có thể hiển thị ba lỗi trong khi thực tế chỉ có một vị trí cần xử lý.

### 1.2. Một lần chạy tạo nhiều bản ghi cho cùng phát hiện

Một lần phân tích có thể tạo dữ liệu từ nhiều bước, plugin hoặc định dạng báo cáo. Nếu cùng kết quả được nhập hai lần, hoặc một integration gửi lại sự kiện sau timeout, hệ thống có thể nhận nhiều bản ghi giống nhau. Đây là vấn đề ở khâu nhập dữ liệu hoặc tích hợp, cần có mã lần chạy và khóa nhận diện để tránh tạo issue lặp.

### 1.3. Nhiều rule phát hiện cùng một nguyên nhân

Hai rule khác nhau có thể cảnh báo cùng một đoạn mã hoặc cùng một hành vi. Ví dụ, một cách xử lý đầu vào vừa vi phạm rule kiểm tra giá trị null, vừa vi phạm rule về điều kiện có thể gây lỗi. Hai cảnh báo có thể liên quan nhưng không nhất thiết là một issue duy nhất: chúng có thể chỉ ra hai khía cạnh khác nhau của cùng đoạn mã.

Nhóm cần xem nội dung rule, vị trí và cách khắc phục. Chỉ gộp nếu chúng thực sự mô tả cùng một vấn đề và việc sửa một nguyên nhân sẽ giải quyết đầy đủ cả hai phát hiện. Nếu hai rule yêu cầu thay đổi khác nhau, nên giữ riêng.

### 1.4. Nhiều vị trí có cùng mẫu mã hoặc cùng loại vấn đề

Một lỗi lập trình có thể được sao chép vào nhiều hàm hoặc nhiều mô-đun. Các vị trí này có thể cùng một kiểu nguyên nhân, nhưng vẫn là nhiều điểm mã riêng biệt cần kiểm tra và có thể cần sửa từng nơi.

Ví dụ, ba endpoint tự ghép câu truy vấn bằng chuỗi đầu vào. Chúng cùng có mẫu rủi ro injection, nhưng mỗi endpoint là một vị trí sử dụng riêng. Không nên gộp chúng thành một issue duy nhất rồi chỉ sửa một endpoint mà bỏ qua hai endpoint còn lại. Có thể nhóm chúng dưới một chủ đề hoặc nguyên nhân chung để điều phối, nhưng vẫn phải giữ từng occurrence (vị trí xuất hiện) và trạng thái khắc phục.

### 1.5. Mã trùng lặp làm xuất hiện các phát hiện tương tự

Khi một đoạn mã được copy sang nhiều nơi, cùng một rule có thể phát hiện ở từng bản sao. Đây có thể là nhiều occurrence có chung nguồn gốc, nhưng số điểm cần sửa phụ thuộc cấu trúc và cách chia sẻ mã. Chỉ số duplication đo mức mã lặp theo cách công cụ xác định; số issue tại các bản sao là một loại dữ liệu khác. Không được coi số clone block và số issue là cùng một đại lượng.

## 2. Phân biệt các khái niệm dễ nhầm

| Khái niệm | Ý nghĩa | Cách đếm phù hợp |
|---|---|---|
| Lần xuất hiện trong báo cáo (finding record) | Một bản ghi được scanner hoặc integration gửi về | Dùng để truy vết nguồn dữ liệu; chưa chắc là issue riêng |
| Issue duy nhất | Một vấn đề được nhận diện theo định danh ổn định trong phạm vi project | Đếm một lần dù xuất hiện lại ở nhiều lần quét |
| Occurrence | Một vị trí mã cụ thể có phát hiện | Giữ từng vị trí nếu chúng cần được sửa riêng |
| Nhóm nguyên nhân (root-cause group) | Tập issue/occurrence có nguyên nhân hoặc hướng khắc phục liên quan | Dùng để phân tích và điều phối; không mặc nhiên thay thế số issue |
| Cảnh báo tương tự | Hai phát hiện có nội dung gần giống nhưng chưa xác nhận cùng vấn đề | Cần review trước khi gộp |
| Code clone | Đoạn mã trùng lặp theo thuật toán của công cụ | Theo dõi bằng chỉ số duplication và vị trí clone |

Một hệ thống có thể hiển thị một issue với nhiều occurrence, hoặc nhiều issue được đặt trong một nhóm. Cách tổ chức cụ thể phụ thuộc sản phẩm. Khi đọc dashboard, hãy xác định con số đang hiển thị là số issue, số occurrence, số nhóm hay số bản ghi thô.

## 3. Ví dụ: một issue lặp lại qua nhiều lần chạy CI

Giả sử rule `R-101` phát hiện một lời gọi API có khả năng sử dụng giá trị chưa được kiểm tra trong `src/payment/DiscountService.java`. Vấn đề chưa được sửa qua ba commit.

| Lần phân tích | Commit | Rule | Vị trí | Nội dung | Cách hiểu |
|---|---|---|---|---|---|
| 1 | `a10f2c1` | `R-101` | `DiscountService.java:42` | Giá trị có thể null | Issue lần đầu được phát hiện |
| 2 | `b21a3d2` | `R-101` | `DiscountService.java:42` | Giá trị có thể null | Cùng issue còn tồn tại |
| 3 | `c32b4e3` | `R-101` | `DiscountService.java:44` | Giá trị có thể null | Có thể là cùng issue sau khi dòng mã dịch chuyển; cần đối chiếu fingerprint/ngữ cảnh |

Nếu định danh ổn định xác nhận ba bản ghi thuộc cùng issue, báo cáo trạng thái hiện tại nên thể hiện một issue đang mở, cùng lịch sử phát hiện qua ba lần phân tích. Không nên báo ba issue mới chỉ vì có ba bản ghi.

Nếu ở commit thứ ba lập trình viên đã sửa vị trí cũ nhưng một lời gọi khác ở dòng 44 nay vi phạm cùng rule, đó có thể là issue mới. Chỉ nhìn rule key và tên file chưa đủ để kết luận; cần đối chiếu biểu thức, symbol, vị trí và ngữ cảnh mã.

## 4. Định danh phát hiện để nhận diện trùng lặp

Deduplication cần một cách nhận diện nhất quán để liên kết cùng issue qua các lần chạy. Nhiều hệ thống dùng fingerprint (dấu vân tay) hoặc định danh issue được tạo từ một số thuộc tính của phát hiện.

### 4.1. Những thuộc tính có thể tham gia fingerprint

Tùy công cụ, fingerprint có thể dựa trên:

- Project hoặc component key.
- Rule key và phiên bản/định danh rule.
- Đường dẫn tệp đã chuẩn hóa.
- Symbol, function, method hoặc cấu trúc mã liên quan.
- Vị trí hoặc vùng mã, kết hợp ngữ cảnh để chịu được thay đổi dòng nhỏ.
- Một phần nội dung đã chuẩn hóa hoặc thông điệp với tham số ổn định.
- Branch/PR context hoặc định danh phạm vi phân tích.

Không phải công cụ nào cũng dùng tất cả trường này. Một số công cụ tạo fingerprint ngay ở scanner; một số công cụ quản lý issue identity ở server. Nhóm nên dùng cơ chế chính thức của sản phẩm thay vì tự tạo ID theo phỏng đoán.

### 4.2. Vì sao không nên chỉ dùng số dòng?

Số dòng dễ thay đổi khi thêm comment, formatter chạy hoặc mã được refactor. Nếu fingerprint chỉ dựa vào `file + line`, một issue có thể bị coi là issue mới sau khi dòng mã dịch chuyển. Ngược lại, hai issue độc lập ở cùng dòng nhưng khác biểu thức có thể bị gộp nhầm.

Vì vậy, định danh tốt thường kết hợp rule, tệp, symbol hoặc ngữ cảnh mã. Khi mã di chuyển hoặc đổi cấu trúc lớn, ngay cả fingerprint tốt cũng có thể không nhận diện được liên tục; lúc đó cần xem lịch sử hoặc xác nhận thủ công.

### 4.3. Phạm vi định danh

Không nên mặc định cùng fingerprint ở mọi nơi có nghĩa là cùng issue. Cần xem project, branch và revision context. Một thư viện dùng trong hai repository có thể có cùng rule và nội dung nhưng hai nhóm sở hữu và hai vòng đời sửa lỗi khác nhau. Tương tự, một cảnh báo trên nhánh release có thể cần theo dõi độc lập với nhánh phát triển nếu hai nhánh đã phân kỳ.

Phạm vi định danh nên phù hợp với cách công cụ quản lý project và branch. Khi tổng hợp ở cấp sản phẩm, có thể tạo liên kết giữa các issue tương ứng, nhưng vẫn giữ bản ghi và trạng thái ở từng project/branch theo chính sách của hệ thống.

## 5. Quy tắc quyết định có gộp hay không

Không nên gộp chỉ vì hai cảnh báo có cùng thông điệp hoặc cùng rule. Hãy xét cả nội dung và khả năng khắc phục.

### 5.1. Có thể xem là cùng một issue khi

- Cùng project và phạm vi quản lý phù hợp.
- Cùng rule hoặc cùng định nghĩa vấn đề.
- Cùng vị trí logic/symbol, hoặc có bằng chứng cho thấy vị trí chỉ dịch chuyển do thay đổi mã.
- Cùng nguyên nhân và cùng hành động sửa có thể giải quyết phát hiện.
- Bản ghi mới chỉ là lần quét lại hoặc lần gửi lại của một phát hiện đã tồn tại.

### 5.2. Nên giữ thành các issue riêng khi

- Chúng nằm ở các vị trí mã khác nhau và mỗi vị trí cần được sửa/kiểm tra độc lập.
- Cùng rule nhưng các đầu vào, luồng dữ liệu hoặc điều kiện kích hoạt khác nhau.
- Hai rule chỉ ra hai vấn đề khác nhau, dù cùng nằm trong một hàm.
- Một phát hiện đã được sửa nhưng một phát hiện mới xuất hiện ở vị trí khác.
- Chúng thuộc các project hoặc nhánh có vòng đời và trách nhiệm quản lý riêng.

### 5.3. Chưa đủ bằng chứng thì giữ trạng thái cần review

Nếu chỉ có nội dung tương tự mà không có fingerprint đáng tin cậy, hãy đánh dấu là ứng viên trùng lặp (duplicate candidate) để người phụ trách xem xét. Không tự động đóng hoặc xóa phát hiện. Một lần review ngắn để kiểm tra nguyên nhân và hướng sửa thường ít tốn kém hơn việc che mất một issue độc lập rồi phát hiện lại sau này.

## 6. Quy trình khử trùng lặp trong luồng phân tích

Một quy trình dedup có thể gồm các bước sau:

```mermaid
flowchart TD
    A[Nhận finding từ scanner] --> B[Chuẩn hóa metadata]
    B --> C[Tạo hoặc đọc fingerprint]
    C --> D{Đã có issue khớp?}
    D -->|Có, cùng định danh| E[Cập nhật issue hiện có]
    D -->|Không| F{Có ứng viên tương tự?}
    F -->|Không| G[Tạo issue mới]
    F -->|Có| H[Review nguyên nhân và vị trí]
    H --> I{Xác nhận cùng vấn đề?}
    I -->|Có| E
    I -->|Không| G
    E --> J[Lưu occurrence và lịch sử lần quét]
    G --> J
    J --> K[Cập nhật measures và quality gate]
```

### 6.1. Thu thập và chuẩn hóa dữ liệu

Trước khi so khớp, cần chuẩn hóa đường dẫn, rule key, tên project, branch và metadata vị trí theo quy ước thống nhất. Ví dụ, cùng một tệp có thể được ghi dưới dạng đường dẫn tuyệt đối trong một runner và đường dẫn tương đối trong runner khác. Nếu không chuẩn hóa, cùng issue có thể bị coi là hai phát hiện khác nhau.

Chuẩn hóa cũng cần tránh làm mất thông tin phân biệt. Không nên bỏ hết đường dẫn, symbol hoặc tham số rule khiến các cảnh báo khác nhau trở thành giống nhau.

### 6.2. So khớp định danh ổn định

Ưu tiên ID hoặc fingerprint do scanner/server chính thức cung cấp. Khi một finding khớp issue hiện có, cập nhật trạng thái quan sát mới nhất, revision, vị trí hiện tại và lịch sử. Không tạo issue mới cho mỗi lần chạy nếu vấn đề vẫn là một.

### 6.3. Đưa trường hợp tương tự vào review

So khớp gần đúng (fuzzy matching) có thể tìm những phát hiện có thông điệp, rule hoặc đoạn mã tương tự. Đây chỉ nên là bước gợi ý. Người review cần xác minh chúng có cùng nguyên nhân và có thể được giải quyết bằng cùng một thay đổi hay không.

### 6.4. Giữ nguyên occurrence và bằng chứng

Khi gộp bản ghi trùng, vẫn cần giữ nguồn phát hiện, lần chạy, commit, vị trí và log liên quan. Dedup không có nghĩa xóa dấu vết. Nếu một issue có nhiều occurrence, hãy lưu từng vị trí để người sửa có thể xử lý đầy đủ.

### 6.5. Cập nhật trạng thái sau khi quét lại

Sau khi mã được sửa, lần phân tích mới sẽ xác nhận issue đã biến mất, còn tồn tại hay tái xuất hiện. Chỉ đóng issue theo kết quả và quy tắc lifecycle của công cụ. Nếu scanner không tìm thấy issue vì file bị loại khỏi phạm vi hoặc phân tích thất bại, không nên tự động kết luận lỗi đã được sửa.

## 7. Vòng đời issue và các trạng thái liên quan

Dedup cần phối hợp với vòng đời issue để không làm sai lịch sử.

| Trạng thái khái niệm | Ý nghĩa | Xử lý khi có lần quét mới |
|---|---|---|
| New/Open | Phát hiện mới hoặc đang cần xử lý | Ghi nhận issue và người chịu trách nhiệm |
| Confirmed | Đã xác minh là vấn đề thực tế | Giữ issue mở cho đến khi khắc phục |
| In progress | Đang xử lý | Cập nhật bằng chứng và revision sửa |
| Resolved/Fixed | Lần phân tích phù hợp xác nhận không còn issue | Lưu lịch sử và revision đã sửa |
| Reopened | Vấn đề xuất hiện lại theo quy tắc của công cụ | Liên kết lịch sử cũ nếu đúng cùng issue |
| False positive | Đã xác minh cảnh báo không áp dụng | Lưu lý do và bằng chứng; tránh tạo lại không cần thiết |
| Accepted risk / Won't fix | Rủi ro được chấp nhận theo quy trình | Theo dõi riêng và xem xét lại khi ngữ cảnh đổi |
| Duplicate | Bản ghi được xác nhận trùng với issue khác | Liên kết tới issue chính; giữ tham chiếu nguồn |

Tên trạng thái thực tế phụ thuộc nền tảng. `Duplicate`, `False positive` và `Accepted risk` không có cùng ý nghĩa: duplicate là quan hệ giữa các bản ghi; false positive là kết luận về tính đúng đắn của cảnh báo; accepted risk là quyết định chấp nhận một rủi ro có thật hoặc chưa thể xử lý.

Không nên dùng trạng thái duplicate để thay thế việc phân loại false positive. Một cảnh báo sai không phải là bản sao của một issue khác. Cũng không nên đóng issue chỉ vì nó được gộp vào một nhóm nguyên nhân; cần chắc chắn issue chính bao phủ mọi vị trí và hành động sửa cần thiết.

## 8. Ảnh hưởng của dedup đến số liệu và quality gate

Dedup thay đổi cách đếm, vì vậy phải xác định rõ metric nào dùng số issue duy nhất và metric nào đếm occurrence.

### 8.1. Số issue duy nhất và số occurrence

Giả sử một rule phát hiện cùng một lỗi tại bốn vị trí trong ba lần chạy CI:

- Có thể có 12 finding records trong dữ liệu thô (4 vị trí × 3 lần quét).
- Có 4 occurrence hiện tại nếu cả bốn vị trí vẫn tồn tại.
- Có thể có 1 nhóm nguyên nhân nếu bốn vị trí có chung nguyên nhân.
- Số issue duy nhất phụ thuộc mô hình của công cụ; có thể là 4 issue được liên kết trong một nhóm.

Không nên chọn một con số duy nhất rồi gọi chung là “số lỗi”. Báo cáo cần nói rõ đang hiển thị bản ghi thô, issue, occurrence hay nhóm nguyên nhân.

### 8.2. Tác động đến issue density

Khi tính mật độ phát hiện, tử số cần dùng một quy tắc đếm ổn định. Nếu một issue bị đếm lại ở mỗi lần chạy, issue density sẽ tăng theo số lần CI chạy thay vì phản ánh số vấn đề đang tồn tại. Thông thường, báo cáo snapshot nên đếm issue duy nhất đang hoạt động trong phạm vi và revision; báo cáo occurrence hoặc lịch sử cần có tên riêng.

Nếu một issue có nhiều vị trí độc lập cần sửa, có thể báo cáo số occurrence riêng bên cạnh số issue/nhóm. Tử số và mẫu số LOC phải cùng phạm vi, và quy tắc đếm phải được áp dụng nhất quán giữa các lần phân tích.

### 8.3. Quality gate và mã mới

Quality gate có thể đặt điều kiện trên số issue mới, mức độ nghiêm trọng, coverage hoặc các measures khác. Nếu cùng issue được gửi lại ở mỗi lần chạy PR, hệ thống cần liên kết với issue hiện có để không tính nhầm thành issue mới. Tuy nhiên, một issue mới ở vị trí khác không được bỏ qua chỉ vì rule key giống một issue cũ.

Nhóm cần kiểm tra cách nền tảng xác định issue mới, branch baseline, fingerprint và duplicate status. Khi thay đổi quy tắc dedup, hãy đánh giá tác động đến lịch sử và gate trước khi áp dụng rộng.

### 8.4. Theo dõi cả số tuyệt đối và lịch sử

Một dashboard hữu ích có thể hiển thị:

- Issue duy nhất đang mở theo severity và loại.
- Issue mới phát sinh trong revision hoặc kỳ báo cáo.
- Occurrence hiện tại theo file/module.
- Số finding records lặp đã được liên kết hoặc loại khỏi đếm chính.
- Số nhóm nguyên nhân và số vị trí còn phải sửa.
- Issue đã sửa, tái mở, false positive và accepted risk.

Nhờ đó, dedup giảm nhiễu nhưng không làm mất thông tin về độ rộng ảnh hưởng.

## 9. Ví dụ xử lý các trường hợp dễ nhầm

| Tình huống | Quyết định phù hợp | Lý do |
|---|---|---|
| Cùng rule, cùng symbol, cùng vị trí logic xuất hiện ở 5 lần quét | Liên kết thành một issue, lưu 5 lần quan sát | Cùng vấn đề chưa được sửa |
| Cùng rule xuất hiện ở 3 hàm độc lập | Giữ 3 occurrence/issue; có thể nhóm theo nguyên nhân | Mỗi hàm cần được kiểm tra và sửa |
| Hai rule báo cùng một biểu thức nhưng yêu cầu khắc phục khác nhau | Giữ riêng hoặc liên kết quan hệ | Cùng vị trí không đồng nghĩa cùng vấn đề |
| Hai báo cáo giống hệt được gửi hai lần trong một build | Dedup theo run/fingerprint và kiểm tra idempotency | Một lần phân tích không nên tạo issue lặp |
| Một cảnh báo chuyển từ dòng 40 sang dòng 45 sau khi thêm comment | Đối chiếu fingerprint và symbol trước khi quyết định | Số dòng thay đổi không nhất thiết là issue mới |
| Hai file có cùng đoạn mã nguy hiểm do copy/paste | Giữ từng vị trí, có thể nhóm theo mẫu/nguyên nhân | Mỗi bản sao có thể cần sửa |
| Một issue cũ biến mất vì thư mục bị exclusion | Không tự đánh dấu Fixed | Không còn dữ liệu phân tích không chứng minh mã đã được sửa |
| Một issue được đánh dấu false positive | Giữ lý do false positive, không coi là duplicate | Đây là đánh giá tính đúng của cảnh báo |

## 10. Ví dụ quy trình triage trong PR

Giả sử PR thay đổi một hàm xác thực dữ liệu và CI trả về tám finding records. Nhóm xác định:

- Ba bản ghi là cùng một cảnh báo đã xuất hiện ở các lần chạy trước.
- Hai cảnh báo ở hai endpoint khác nhau nhưng cùng rule.
- Hai rule khác nhau cảnh báo cùng một biểu thức; cần xem chúng có cùng hành động sửa không.
- Một cảnh báo là false positive đã được xác minh ở lần review trước.

Quy trình xử lý:

1. Đối chiếu project, PR, commit SHA, rule key và fingerprint của từng bản ghi.
2. Liên kết ba bản ghi lặp với issue hiện có; cập nhật lần quan sát mới nhất.
3. Giữ hai endpoint thành hai occurrence riêng để kiểm tra cả hai đường gọi.
4. Review hai rule trên cùng biểu thức, chỉ gộp nếu cùng nguyên nhân và cùng cách sửa.
5. Giữ trạng thái false positive cùng bằng chứng và phạm vi áp dụng; xác nhận cấu hình không tạo lại cảnh báo vô hạn.
6. Tính số issue mới theo quy tắc của công cụ, rồi xem severity và quality gate.
7. Sau khi sửa, chạy CI trên commit mới và xác nhận từng occurrence đã biến mất khỏi đúng phạm vi.

Ví dụ này cho thấy số finding records không thể được dùng trực tiếp như số lỗi mới. Cần xử lý danh tính, vị trí, lịch sử và trạng thái trước khi tổng hợp.

## 11. Các lỗi thường gặp khi dedup

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Chỉ so sánh thông điệp cảnh báo | Gộp nhầm các lỗi khác nhau | Dùng rule key, fingerprint, symbol, path và ngữ cảnh |
| Chỉ dùng số dòng làm ID | Issue bị tạo mới khi mã dịch chuyển | Dùng định danh ổn định hơn và hỗ trợ đối chiếu lịch sử |
| Gộp mọi cảnh báo cùng rule | Che mất nhiều vị trí độc lập | Xét từng occurrence và nguyên nhân |
| Đếm mỗi lần scan là issue mới | Phóng đại số issue và issue density | Tách finding event khỏi issue snapshot |
| Xóa bản ghi trùng khỏi dữ liệu thô | Mất khả năng audit và truy vết | Giữ lịch sử, liên kết duplicate với issue chính |
| Gộp issue qua mọi project/branch | Sai chủ sở hữu và vòng đời | Xét phạm vi project, branch và release |
| Đóng issue khi không còn xuất hiện trong report | Che giấu lỗi do thiếu report hoặc exclusion | Kiểm tra scan thành công và phạm vi trước khi resolve |
| Coi false positive là duplicate | Sai phân loại và làm méo số liệu | Dùng trạng thái phù hợp với ý nghĩa của phát hiện |
| Không xem lại quy tắc khi nâng cấp scanner | Fingerprint hoặc rule behavior có thể thay đổi | Ghi phiên bản và kiểm tra migration/release notes |

## 12. Nguyên tắc triển khai và quản trị dedup

Để quy trình ổn định, nhóm nên thống nhất:

1. **Nguồn định danh:** dùng issue ID/fingerprint do công cụ hỗ trợ; ghi rõ cách liên kết qua lần chạy.
2. **Phạm vi dedup:** xác định dedup trong cùng project, branch, PR hay giữa các project; không gộp vượt phạm vi trách nhiệm nếu chưa có mô hình quản lý.
3. **Độ tin cậy:** tự động gộp các bản ghi khớp định danh mạnh; chỉ gợi ý review với trường hợp gần giống.
4. **Lưu bằng chứng:** giữ run ID, commit, source path, vị trí, rule, severity và lịch sử trạng thái.
5. **Xử lý nhiều occurrence:** giữ từng vị trí và theo dõi trạng thái sửa riêng khi cần.
6. **Báo cáo minh bạch:** phân biệt issue, occurrence, duplicate record và root-cause group.
7. **Kiểm tra chất lượng dữ liệu:** phát hiện sự kiện upload lặp, report stale, đường dẫn không ổn định và thay đổi fingerprint.
8. **Review ngoại lệ:** yêu cầu lý do cho duplicate, false positive và accepted risk; lưu người xác nhận và thời điểm.
9. **Kiểm chứng sau sửa:** chạy lại trên đúng revision và xác nhận mọi vị trí thuộc issue đã được xử lý.
10. **Đánh giá ảnh hưởng metric:** khi thay đổi dedup, xem lại issue count, new issue, density và quality gate để tránh thay đổi số liệu ngoài dự kiến.

## 13. Checklist trước khi cộng gộp và báo cáo

- [ ] Đã xác định bản ghi đang xem là finding record, issue, occurrence hay nhóm nguyên nhân.
- [ ] Đã kiểm tra project, branch, PR, commit và lần chạy nguồn.
- [ ] Đã dùng rule key và fingerprint/issue ID ổn định khi có sẵn.
- [ ] Không dựa riêng vào message hoặc số dòng để kết luận trùng.
- [ ] Đã xác minh cùng nguyên nhân và cùng hành động sửa trước khi gộp.
- [ ] Các vị trí mã độc lập vẫn được giữ thành occurrence riêng.
- [ ] Bản ghi lặp qua nhiều lần scan được liên kết với issue hiện có.
- [ ] Lịch sử và nguồn bằng chứng được giữ lại để audit.
- [ ] Duplicate, false positive và accepted risk được phân biệt đúng.
- [ ] Issue chỉ được resolve khi lần phân tích hợp lệ xác nhận không còn vấn đề.
- [ ] Metric issue count và issue density không đếm lặp theo số lần CI chạy.
- [ ] Quality gate đánh giá đúng issue mới và đúng revision.
- [ ] Dashboard hiển thị rõ số issue duy nhất và số occurrence khi cần.

## 14. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| Finding record | Bản ghi phát hiện được gửi từ scanner hoặc integration |
| Issue | Vấn đề được quản lý theo một định danh và vòng đời |
| Occurrence | Vị trí cụ thể nơi vấn đề xuất hiện |
| Deduplication | Quá trình nhận diện và liên kết các bản ghi trùng |
| Fingerprint | Dấu vân tay dùng để nhận diện cùng phát hiện qua các lần chạy |
| Duplicate candidate | Phát hiện có vẻ trùng nhưng cần xác minh |
| Root cause | Nguyên nhân gốc tạo ra một hoặc nhiều biểu hiện lỗi |
| Root-cause group | Nhóm các issue/occurrence có nguyên nhân liên quan |
| Code clone | Đoạn mã trùng lặp theo tiêu chí của công cụ |
| False positive | Cảnh báo được xác minh là không áp dụng hoặc không đúng |
| Accepted risk | Rủi ro được xem xét và chấp nhận theo quy trình |
| Reopened issue | Issue đã đóng nhưng xuất hiện lại theo quy tắc quản lý |

Không cộng gộp cảnh báo trùng như các lỗi độc lập giúp số liệu phản ánh đúng vấn đề cần xử lý. Để tránh che mất lỗi thật, việc gộp phải dựa trên định danh và bằng chứng về cùng nguyên nhân; các vị trí độc lập, rule khác nhau và vòng đời khác nhau cần được giữ rõ. Khi phân biệt được issue, occurrence, finding record và nhóm nguyên nhân, nhóm có thể triage chính xác hơn, tính issue density đáng tin cậy và dùng quality gate để kiểm soát chất lượng mã mới trong CI.
