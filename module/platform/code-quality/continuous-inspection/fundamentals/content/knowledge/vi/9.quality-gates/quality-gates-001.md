# Cổng chất lượng là gì và quyết định ở thời điểm nào

Trong quy trình đánh giá chất lượng mã liên tục, **Quality Gate (cổng chất lượng)** là tập hợp các điều kiện được thống nhất để kết luận một phiên bản mã có đáp ứng chính sách chất lượng của dự án hay không. Gate chuyển kết quả phân tích thành một quyết định có thể hành động: cho phép tiếp tục quy trình, yêu cầu sửa đổi hoặc chờ bổ sung bằng chứng.

Gate thường đánh giá các kết quả như issue mới, coverage, duplication, complexity và những điều kiện phân tích khác mà công cụ hỗ trợ. Nó cũng có thể yêu cầu các bước bắt buộc đã hoàn tất và báo cáo cần thiết đã có mặt. Rule xác định vấn đề nào cần phát hiện; quality profile chọn rule và cấu hình áp dụng; quality gate đánh giá kết quả theo các điều kiện đã đặt ra.

Điểm cần hiểu rõ là gate đưa ra quyết định **sau khi có đủ kết quả cần thiết của lần kiểm tra**. Trong CI, thời điểm này thường nằm sau build, test, thu thập báo cáo và phân tích mã. Trạng thái gate sau đó được gửi về commit hoặc PR để nhóm dùng làm điều kiện tích hợp. Một hook trước commit có thể chạy các kiểm tra nhanh, nhưng không nhất thiết là nơi gate chính thức được đánh giá.

## 1. Quality Gate giải quyết vấn đề gì?

Một hệ thống phân tích có thể tạo ra hàng trăm finding và nhiều metric. Nếu chỉ hiển thị danh sách, mỗi reviewer phải tự quyết định mức nào được chấp nhận. Quality Gate giúp nhóm chuyển chính sách chung thành điều kiện rõ ràng, nhất quán và có thể kiểm chứng.

Gate giúp trả lời:

- Thay đổi có tạo thêm issue thuộc mức nghiêm trọng cần xử lý không?
- Coverage của mã mới có đáp ứng yêu cầu đã thống nhất không?
- Duplication mới có vượt giới hạn của dự án không?
- Có hàm hoặc cấu trúc mới vượt ngưỡng complexity mà nhóm muốn kiểm soát không?
- Các kiểm tra bắt buộc đã chạy và dữ liệu đầu vào có đầy đủ không?
- Có vi phạm kiến trúc hoặc chính sách dependency mà PR không được phép đưa vào không?

Gate không tự giải thích mọi vấn đề và cũng không thay thế code review. Nó áp dụng chính sách trên kết quả do các bước trước tạo ra. Khi gate thất bại, lập trình viên vẫn cần mở finding, report và điều kiện cụ thể để biết cần sửa gì.

## 2. Phân biệt Rule, Quality Profile và Quality Gate

Ba thành phần phối hợp nhưng có nhiệm vụ khác nhau:

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| Rule | Phát hiện một điều kiện, mẫu mã hoặc vi phạm cụ thể | Cảnh báo giá trị có thể null, import không dùng, hàm quá phức tạp |
| Quality Profile | Chọn tập rule và tham số áp dụng cho ngôn ngữ hoặc phạm vi phân tích | Profile TypeScript bật rule xử lý lỗi, maintainability và convention |
| Quality Gate | Đánh giá kết quả theo các điều kiện chất lượng đã thống nhất | Không có issue mới ở mức nghiêm trọng; coverage mã mới đạt ngưỡng của dự án |

Ví dụ, một profile bật rule phát hiện hàm có complexity vượt ngưỡng. Scanner chạy trên PR và phát hiện một finding. Gate kiểm tra finding mới thuộc phạm vi PR, áp dụng điều kiện đã cấu hình và trả về trạng thái. Rule đã phát hiện; profile đã chọn rule; gate mới là nơi quyết định kết quả có đáp ứng chính sách hay không.

Không phải nền tảng nào cũng dùng đúng ba tên gọi này. Một số công cụ quản lý policy dependency hoặc architecture test riêng. Dù tên gọi khác nhau, nhóm vẫn cần biết quy tắc nào đang được thực thi, kết quả nào được đưa vào quyết định và chính sách nào có quyền chặn tích hợp.

## 3. Gate dựa trên những dữ liệu nào?

Gate có thể kiểm tra nhiều loại điều kiện. Cần chọn dữ liệu có định nghĩa rõ, phạm vi xác định và nguồn đáng tin cậy.

### Issue và finding

Gate có thể xét số issue mới theo severity, loại vấn đề hoặc trạng thái. Ví dụ, dự án quy định PR không được tạo thêm finding mới thuộc nhóm critical. Khi dùng điều kiện này, cần biết cách công cụ xác định một issue là mới, cách đối chiếu baseline và rule/profile nào đã chạy.

Không nên chỉ xét tổng số issue của toàn dự án nếu mục tiêu là đánh giá PR. Nợ kỹ thuật cũ có thể khiến một thay đổi nhỏ bị chặn dù nó không tạo ra vấn đề mới. Với rủi ro nghiêm trọng trong mã cũ, nhóm có thể có gate hoặc chính sách riêng để xử lý ở phạm vi toàn hệ thống.

### Coverage

Coverage cho biết phần mã có thể được phủ đã được thực thi trong bộ kiểm thử, theo loại coverage mà công cụ cung cấp. Gate có thể yêu cầu line coverage hoặc branch coverage của mã mới đạt ngưỡng.

Điều kiện cần ghi rõ:

- Line coverage hay branch coverage.
- Phạm vi mã mới hoặc toàn dự án.
- Baseline dùng để xác định mã mới.
- Báo cáo coverage nào được dùng và bộ test nào tạo ra nó.
- Cách xử lý khi report thiếu hoặc không hợp lệ.

Coverage cao không tự chứng minh test có assertion tốt. Gate chỉ đánh giá chỉ số đã cấu hình; reviewer vẫn cần xem test có xác nhận hành vi quan trọng hay không.

### Duplication

Gate có thể kiểm tra tỷ lệ hoặc số dòng/khối trùng lặp, đặc biệt trên mã mới. Cần ghi rõ thuật toán và mẫu số theo công cụ, phạm vi file, generated code và exclusions. Tỷ lệ duplication toàn dự án không thể so trực tiếp với số khối trùng của một PR.

### Complexity

Gate có thể áp dụng rule hoặc ngưỡng complexity trên hàm mới hay hàm được sửa. Cần xác định đang dùng cyclomatic complexity, cognitive complexity hay chỉ số khác. Không gộp các định nghĩa khác nhau thành một metric chung. Complexity cao là tín hiệu để xem xét thiết kế, không tự chứng minh mã có lỗi.

### Kiểm tra bắt buộc và chính sách khác

Tùy hệ thống, gate hoặc trạng thái kiểm tra tổng hợp có thể xét thêm:

- Build và test bắt buộc đã hoàn tất.
- Static analysis đã chạy với profile đúng.
- Dependency scan không phát hiện vi phạm chính sách đã định nghĩa.
- Architecture test không phát hiện phụ thuộc bị cấm.
- Các báo cáo đầu vào như coverage, issue report đã được tạo và tiếp nhận.

Nên phân biệt gate chất lượng mã với trạng thái tổng thể của pipeline. Pipeline có thể thất bại vì build hoặc test trước khi gate chạy; ngược lại, pipeline có thể hoàn tất các job nhưng gate chất lượng không đạt. Dashboard nên hiển thị nguyên nhân riêng để người dùng biết bước nào cần xử lý.

## 4. Gate quyết định ở thời điểm nào?

Quality Gate có thể được đánh giá ở nhiều mốc trong vòng đời phát triển. Mỗi mốc phục vụ một quyết định khác nhau.

| Thời điểm | Việc thường chạy | Vai trò của gate hoặc kết quả kiểm tra |
|---|---|---|
| Trong IDE / trước commit | Formatter, lint, kiểm thử mục tiêu, một số rule nhanh | Phản hồi sớm để lập trình viên sửa ngay; thường là kiểm tra cục bộ chứ chưa phải quyết định gate chính thức của repository |
| Khi push commit | CI build, test và phân tích theo cấu hình nhánh | Tạo kết quả gắn với commit; có thể đánh giá gate cho nhánh hoặc commit theo chính sách dự án |
| Khi mở hoặc cập nhật PR | Phân tích diff, mã mới, test, dependency và kiến trúc | Thời điểm phổ biến để gate quyết định PR có đáp ứng điều kiện chất lượng trước merge không |
| Sau khi merge vào nhánh chính | Phân tích toàn dự án hoặc phạm vi rộng hơn | Theo dõi chất lượng tích lũy, phát hiện vấn đề mới sau tích hợp và xác nhận trạng thái nhánh chính |
| Trước phát hành | Kiểm tra phiên bản/tag, test rộng, phân tích và policy phát hành | Xác nhận ứng viên phát hành đáp ứng yêu cầu chất lượng và rủi ro đã thống nhất |
| Theo lịch định kỳ | Quét toàn repository, dependency và xu hướng metric | Phát hiện lỗ hổng mới được công bố, nợ kỹ thuật tăng và thay đổi chất lượng không gắn với PR hiện tại |

Không phải dự án nào cũng cần gate ở tất cả các mốc. Hãy chọn điểm quyết định theo chi phí kiểm tra, độ trễ phản hồi và hậu quả nếu vấn đề lọt qua. Gate PR thường tập trung vào mã mới để phản hồi nhanh và gắn trách nhiệm với thay đổi. Gate nhánh chính hoặc release có thể kiểm tra phạm vi rộng hơn.

## 5. Vòng đời của một quyết định gate trong CI

Một pipeline PR điển hình có thể diễn ra như sau:

```mermaid
flowchart TD
    A[Push commit / Mở hoặc cập nhật PR] --> B[CI lấy đúng commit và baseline]
    B --> C[Build và chạy test bắt buộc]
    C --> D[Thu thập coverage và artifact]
    D --> E[Scanner phân tích theo Quality Profile]
    E --> F[Tiếp nhận và xử lý kết quả]
    F --> G[Quality Gate đánh giá điều kiện]
    G --> H{Gate đạt?}
    H -- Có --> I[Đăng trạng thái đạt lên PR]
    H -- Không --> J[Đăng điều kiện thất bại và finding]
    H -- Chưa đủ dữ liệu --> K[Đánh dấu pending / không đánh giá được]
    I --> L[Branch protection kiểm tra các điều kiện bắt buộc]
    J --> M[Sửa mã hoặc xử lý ngoại lệ theo chính sách]
    K --> N[Bổ sung dữ liệu hoặc sửa pipeline]
    M --> A
    N --> A
    L --> O[Đủ điều kiện merge theo chính sách]
```

Các bước cụ thể tùy công cụ. Một số scanner gửi kết quả lên máy chủ để xử lý bất đồng bộ; CI có thể cần chờ tác vụ phân tích hoàn tất hoặc nhận callback trước khi cập nhật trạng thái. Điều quan trọng là gate chỉ đánh giá sau khi các metric và finding cần thiết đã sẵn sàng, đồng thời kết quả phải gắn đúng commit và baseline.

### Tại sao không nên đánh giá quá sớm?

Nếu gate chạy trước khi test tạo coverage report, nó có thể không có dữ liệu coverage. Nếu parser chưa tiếp nhận xong báo cáo scanner, danh sách finding có thể chưa đầy đủ. Nếu PR cập nhật commit trong lúc một lần phân tích cũ vẫn đang chạy, kết quả cũ có thể bị gắn nhầm vào trạng thái mới.

Vì vậy, hệ thống cần liên kết kết quả với commit SHA, inspection run ID và baseline; đồng thời có trạng thái rõ ràng cho `queued`, `running`, `completed`, `failed`, `partial` hoặc `not_evaluated` tùy thiết kế. Không coi trạng thái chưa có kết quả là pass.

## 6. Pass, fail và chưa thể đánh giá

Một gate tốt phải phân biệt kết quả đạt, không đạt và chưa đủ dữ liệu. Chỉ hai trạng thái pass/fail có thể chưa đủ để mô tả mọi tình huống vận hành.

| Trạng thái | Ý nghĩa | Ví dụ | Hành động |
|---|---|---|---|
| Passed | Tất cả điều kiện bắt buộc được đánh giá và đạt | Coverage mã mới đạt ngưỡng; không có issue mới thuộc mức bị cấm | Cho phép bước tiếp theo nếu các điều kiện CI khác cũng đạt |
| Failed | Ít nhất một điều kiện bắt buộc không đạt | Có issue critical mới hoặc duplication vượt ngưỡng | Xem điều kiện thất bại, sửa và chạy lại |
| Pending / Running | Phân tích hoặc xử lý kết quả chưa hoàn tất | Scanner đang xử lý báo cáo | Chờ kết quả đúng run; không kết luận sớm |
| Not evaluated / Unknown | Thiếu dữ liệu hoặc điều kiện không thể tính | Coverage report không tồn tại hoặc baseline không xác định | Bổ sung dữ liệu hoặc sửa pipeline; áp dụng chính sách fail-closed nếu cần |
| Error | Công cụ hoặc hạ tầng không thực hiện được phép kiểm tra | Scanner lỗi kết nối, parser hỏng | Điều tra job/hạ tầng và chạy lại sau khi khắc phục |

Chính sách cho trạng thái thiếu dữ liệu cần được định nghĩa rõ. Với điều kiện bắt buộc, dự án có thể chọn fail-closed: không cho merge khi chưa có bằng chứng. Với một metric chỉ mang tính thông tin, có thể cho phép tiếp tục nhưng phải hiển thị rõ trạng thái unknown. Không tự chuyển unknown thành passed.

## 7. Thiết kế điều kiện gate có thể giải thích

Một điều kiện gate nên chỉ rõ metric hoặc finding nào được đánh giá, phạm vi, baseline, toán tử, ngưỡng và cách xử lý dữ liệu thiếu.

Ví dụ cấu hình khái niệm:

```yaml
quality_gate:
  id: pull-request-gate
  scope: new_code
  conditions:
    - metric: new_critical_issues
      operator: "="
      threshold: 0
      on_missing: fail
    - metric: new_line_coverage
      operator: ">="
      threshold: 80
      unit: percent
      on_missing: fail
    - metric: new_duplication
      operator: "<="
      threshold: 3
      unit: percent
      on_missing: fail
```

Các giá trị trong ví dụ chỉ minh họa cấu trúc, không phải tiêu chuẩn mặc định. Ngưỡng thực tế phải được nhóm lựa chọn theo baseline, loại ứng dụng, năng lực kiểm thử và rủi ro nghiệp vụ. Tên metric và cách tính cũng phụ thuộc công cụ.

Khi thiết kế gate, hãy cân nhắc:

1. **Có thể hành động:** điều kiện thất bại phải chỉ ra điều gì cần sửa hoặc kiểm tra.
2. **Có thể kiểm chứng:** metric có định nghĩa, nguồn và phạm vi rõ ràng.
3. **Tập trung vào thay đổi:** dùng new-code conditions để tránh nợ cũ chi phối mọi PR, trừ chính sách toàn cục có lý do cụ thể.
4. **Có ngưỡng phù hợp:** không sao chép ngưỡng từ dự án khác mà không xem baseline và bối cảnh.
5. **Có trạng thái thiếu dữ liệu:** quy định rõ điều gì xảy ra khi report không có hoặc phân tích lỗi.
6. **Ổn định và có phiên bản:** lưu version của profile, gate, scanner và baseline để giải thích lịch sử.
7. **Ít gây nhiễu:** tránh điều kiện trùng lặp, metric khó diễn giải hoặc ngưỡng thay đổi liên tục khiến nhóm mất niềm tin.

## 8. Quality Gate và chính sách merge

Gate đưa ra kết luận chất lượng. Hệ thống quản lý mã nguồn thường có một cơ chế riêng để xác định những trạng thái kiểm tra nào là bắt buộc trước khi merge, ví dụ required status checks hoặc branch protection.

Để gate thực sự bảo vệ nhánh:

- CI cần công bố kết quả gate như một trạng thái kiểm tra gắn với đúng commit hoặc PR.
- Repository cần cấu hình trạng thái đó là điều kiện bắt buộc nếu chính sách yêu cầu.
- Quy trình phải xử lý trường hợp job bị bỏ qua, bị hủy hoặc không gửi kết quả.
- Chỉ người có thẩm quyền mới được thay đổi điều kiện bắt buộc hoặc cho phép ngoại lệ theo quy trình.
- Khi PR có commit mới, trạng thái của commit cũ không được xem là kết quả cho commit mới.

Nếu gate thất bại nhưng trạng thái kiểm tra không được cấu hình là bắt buộc, hệ thống quản lý mã nguồn có thể vẫn cho phép merge tùy thiết lập. Ngược lại, một required check có thể thất bại vì CI không chạy hoặc không báo trạng thái, dù chưa có bằng chứng rằng chất lượng mã không đạt. Cần phân biệt lỗi kiểm tra với lỗi chất lượng.

## 9. Gate ở các giai đoạn khác nhau

### Trước commit: phản hồi cục bộ

Lập trình viên có thể chạy formatter, lint, unit test mục tiêu và một số rule nhanh trước khi commit. Mục tiêu là phát hiện lỗi đơn giản ngay tại nơi viết mã. Các bước này thường có thể chạy bằng IDE, lệnh local hoặc pre-commit hook. Chúng hỗ trợ quy trình nhưng không nhất thiết tạo quyết định gate chính thức của repository vì môi trường và phạm vi có thể khác CI.

### Pull request: quyết định trước merge

Đây thường là mốc quan trọng nhất để gate kiểm tra mã mới. CI lấy đúng commit và baseline, chạy build/test, thu thập báo cáo, phân tích theo profile và đánh giá các điều kiện gate. Kết quả được hiển thị trên PR để lập trình viên sửa trước khi hợp nhất.

Gate PR nên ưu tiên điều kiện có thể quy cho thay đổi hiện tại: issue mới nghiêm trọng, coverage mã mới, duplication mới, complexity của hàm mới hoặc vi phạm kiến trúc bắt buộc. Những metric toàn dự án vẫn có thể hiển thị để cung cấp bối cảnh.

### Sau merge: theo dõi nhánh chính

Sau khi hợp nhất, hệ thống có thể chạy phân tích toàn dự án trên nhánh chính. Kết quả giúp xác nhận trạng thái codebase sau tích hợp và theo dõi xu hướng. Nếu gate nhánh chính thất bại, nhóm cần quy định cách phản ứng: tạo cảnh báo, ưu tiên sửa, khóa phát hành hoặc kích hoạt quy trình sự cố tùy mức độ.

### Trước phát hành: quyết định theo phiên bản

Trước khi phát hành, có thể chạy lại các kiểm tra rộng hơn trên tag hoặc commit phát hành, bao gồm test tích hợp, phân tích toàn phạm vi và kiểm tra policy. Gate phát hành có thể có điều kiện riêng vì nó quyết định mức sẵn sàng của một phiên bản, không chỉ một PR.

## 10. Ví dụ: gate quyết định trên một PR

Một PR bổ sung chức năng tính phí giao hàng. CI chạy build và test thành công, tạo coverage report, sau đó scanner phân tích mã theo profile backend. Gate PR kiểm tra ba điều kiện:

| Điều kiện | Kết quả đo được | Ngưỡng minh họa | Kết quả |
|---|---:|---:|---|
| Issue critical mới | 0 | = 0 | Passed |
| Coverage mã mới | 76% | >= 80% | Failed |
| Duplication mã mới | 1,2% | <= 3% | Passed |

Gate trả về Failed vì coverage mã mới chưa đạt ngưỡng. Reviewer mở coverage report và thấy nhánh miễn phí giao hàng chưa được kiểm thử. Lập trình viên bổ sung test cho nhánh đó, push commit mới và CI chạy lại. Run mới được liên kết với commit mới, tạo report và gate decision mới. Khi coverage đạt điều kiện và các điều kiện khác vẫn đạt, gate trả Passed.

Sau khi merge, phân tích toàn dự án vẫn có thể cho thấy coverage tổng thể thấp do các module cũ. Điều đó được theo dõi trên dashboard và backlog cải tiến; nó không làm thay đổi lịch sử quyết định của PR đã hoàn tất.

## 11. Khi nào cần xem lại hoặc thay đổi Quality Gate?

Gate không nên bất biến mãi mãi, nhưng thay đổi phải có lý do và được quản lý phiên bản. Nhóm nên xem lại gate khi:

- Dự án bổ sung ngôn ngữ, module hoặc loại ứng dụng mới.
- Baseline thay đổi đáng kể hoặc nợ kỹ thuật cũ đã được giảm đủ để nâng tiêu chuẩn.
- Rule mới được thêm, severity được điều chỉnh hoặc scanner thay đổi cách tính metric.
- Điều kiện hiện tại tạo nhiều false positive hoặc chặn PR vì dữ liệu không phù hợp.
- Có sự cố cho thấy gate chưa kiểm soát đúng rủi ro.
- Quy trình phát hành hoặc yêu cầu nghiệp vụ thay đổi.

Khi thay đổi, lưu người phê duyệt, lý do, phiên bản, thời điểm có hiệu lực và tác động dự kiến. Không sửa snapshot của các lần chạy đã hoàn tất; kết quả lịch sử phải tiếp tục phản ánh gate đã được dùng tại thời điểm đó.

Nếu nới ngưỡng, giải thích rủi ro được chấp nhận và thời hạn xem lại. Nếu siết ngưỡng, kiểm tra tác động lên pipeline và chuẩn bị hướng dẫn để nhóm có thể đáp ứng. Một gate đáng tin cậy cần đủ nghiêm để bảo vệ chất lượng và đủ ổn định để nhóm hiểu cách làm cho thay đổi đạt yêu cầu.

## 12. Các lỗi thường gặp khi triển khai gate

1. **Coi gate là một rule:** rule phát hiện một vấn đề; gate tổng hợp nhiều điều kiện để đưa ra quyết định.
2. **Đánh giá trước khi dữ liệu sẵn sàng:** coverage report hoặc kết quả scanner chưa được tiếp nhận nên gate kết luận thiếu căn cứ.
3. **Dùng metric toàn dự án để chặn mọi PR:** nợ cũ ở vùng không liên quan có thể chặn thay đổi nhỏ; cần cân nhắc gate mã mới.
4. **Không phân biệt gate fail với CI error:** scanner không kết nối được là lỗi thực thi; không phải bằng chứng rằng mã vi phạm điều kiện chất lượng.
5. **Coi thiếu report là pass:** không có dữ liệu không đồng nghĩa với đạt yêu cầu.
6. **Không gắn kết quả với commit:** trạng thái từ lần chạy cũ có thể bị hiểu nhầm là kết quả của commit mới.
7. **Không cấu hình required check:** gate có thể báo fail nhưng repository vẫn cho phép merge tùy thiết lập.
8. **Thay ngưỡng không có lịch sử:** nhóm không thể giải thích vì sao cùng một commit có kết quả khác nhau.
9. **Đặt quá nhiều điều kiện không hành động được:** cảnh báo nhiễu làm nhóm tìm cách bỏ qua gate thay vì cải thiện mã.

## 13. Nguyên tắc thực hành

- Xác định gate là chính sách quyết định dựa trên kết quả phân tích, không phải một phép kiểm tra đơn lẻ.
- Chọn thời điểm đánh giá sau khi các report và metric bắt buộc đã sẵn sàng.
- Dùng gate PR để kiểm soát mã mới; dùng phân tích nhánh chính và release để theo dõi phạm vi rộng hơn.
- Lưu commit SHA, baseline, scanner version, profile version, gate version và từng điều kiện đã đánh giá.
- Hiển thị rõ Passed, Failed, Pending, Not evaluated và Error; quy định cách xử lý dữ liệu thiếu.
- Kết nối trạng thái gate với required checks hoặc branch protection nếu cần chặn merge.
- Đưa ra thông báo thất bại có thể hành động, kèm metric, ngưỡng, giá trị thực tế và finding liên quan.
- Quản lý thay đổi gate có phiên bản, người phê duyệt và lý do.

Quality Gate có giá trị khi nó đưa ra quyết định đúng thời điểm, trên đúng commit, với dữ liệu đầy đủ và chính sách mà nhóm hiểu rõ. Khi được tích hợp như vậy, gate giúp kiểm soát chất lượng của từng PR, bảo vệ nhánh chính và cung cấp căn cứ nhất quán cho quyết định phát hành.
