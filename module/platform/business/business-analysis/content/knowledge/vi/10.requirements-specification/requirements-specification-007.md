# Khi nào nên dùng BRD, FRD, SRS hoặc backlog?

BRD, FRD, SRS và backlog là những cách tổ chức thông tin để người khác quyết định, thực hiện và kiểm chứng thay đổi. Chúng không phải bốn cấp tài liệu mà mọi dự án phải tạo theo thứ tự. BA cần chọn theo **câu hỏi, người sử dụng, cách bàn giao, mức chưa chắc chắn và điều kiện quản lý của công việc**.

Trong module BUSINESS_ANALYSIS, đặc tả còn liên quan đến khảo sát nhu cầu, BPMN, DMN, dữ liệu, nghiệm thu, đối soát SQL và đánh giá giá trị. Một tài liệu có tên đúng chưa bảo đảm nội dung đủ dùng; một backlog có nhiều mục chưa bảo đảm nhóm hiểu chung. Bài này giúp chọn cấu trúc gọn nhưng giữ được căn cứ, phạm vi và bằng chứng.

Sau bài học, bạn có thể:

- Giải thích mục đích thường gặp của BRD, FRD, SRS và backlog.
- Chọn cách tổ chức yêu cầu theo nhu cầu sử dụng thay vì nhãn phương pháp phát triển.
- Kết hợp các hình thức mà không sao chép nội dung và duy trì nhiều nguồn lệch nhau.
- Nhận diện thông tin còn thiếu dù nhóm đã có mẫu hoặc công cụ quản lý.
- Thiết kế gói đặc tả cùng điều kiện sẵn sàng cho các bối cảnh bàn giao khác nhau.

## 1. Làm rõ cách tổ chức dùng các tên gọi

Trong bài này, các thuật ngữ được dùng theo nghĩa:

| Tên | Nghĩa thường dùng trong bài | Mục đích chính |
|---|---|---|
| **BRD — Business Requirements Document** | Tài liệu yêu cầu kinh doanh | Làm rõ vấn đề/cơ hội, mục tiêu, phạm vi, bên liên quan và nhu cầu cấp kinh doanh |
| **FRD — Functional Requirements Document** | Tài liệu yêu cầu chức năng | Mô tả hành vi, thông tin, điều kiện và quy tắc giải pháp phải thực hiện |
| **SRS — Software Requirements Specification** | Đặc tả yêu cầu phần mềm | Tổ chức yêu cầu phần mềm gồm hành vi, dữ liệu, giao tiếp, phẩm chất và ràng buộc phù hợp phạm vi |
| **Backlog** | Danh sách công việc được quản lý và sắp thứ tự trong một phạm vi | Hỗ trợ lựa chọn việc tiếp theo, làm rõ và theo dõi các mục được thực hiện theo đợt |

Tên và nội dung thực tế có thể khác giữa các tổ chức. Có nơi dùng SRS cho đặc tả yêu cầu hệ thống, hoặc gộp FRD vào một cấu trúc đặc tả rộng hơn. Trước khi dùng, phải thống nhất thuật ngữ và nội dung kỳ vọng với người sẽ đọc hoặc chấp nhận.

Không coi tên viết tắt là một tiêu chuẩn nội dung tự có hiệu lực. Nếu tổ chức có mẫu hoặc yêu cầu bàn giao cụ thể đã được giao, sử dụng nó và làm rõ những phần áp dụng; không tự thay bằng hình thức khác chỉ vì thuận tiện.

## 2. BRD: giúp hiểu vì sao thay đổi và thay đổi đến đâu

BRD thường hữu ích khi nhiều bên cần chung một bức tranh về lý do, mục tiêu và ranh giới trước khi đi sâu vào hành vi giải pháp. Nội dung có thể gồm:

- Vấn đề hoặc cơ hội cùng bằng chứng và phạm vi.
- Kết quả kinh doanh mong muốn, dữ liệu nền và cách đánh giá nếu đã rõ.
- Bên liên quan, nhu cầu quan trọng và quyền quyết định.
- Phạm vi, phần chưa cam kết và giao tiếp với sáng kiến khác.
- Quy tắc hoặc ràng buộc quan trọng đã được xác nhận.
- Phương án, giả định, phụ thuộc và câu hỏi còn mở ở mức ảnh hưởng quyết định.

### Khi nào BRD có ích?

Khi người ra quyết định cần xác định sáng kiến có đáng tiếp tục, phạm vi nào phù hợp hoặc vì sao một nhóm khả năng được ưu tiên. Nó cũng giúp nhóm bàn giao sau hiểu lý do của yêu cầu, thay vì chỉ thấy một danh sách tính năng.

BRD không nhất thiết phải dài hoặc cần một tệp riêng. Một bản mô tả có cấu trúc cùng liên kết có thể đủ nếu đáp ứng điều kiện sử dụng. Nếu có mẫu hoặc thỏa thuận bắt buộc, độ dài và cấu trúc phải theo điều kiện cụ thể, không theo một con số chung.

### Giới hạn

BRD ở mức kinh doanh thường chưa đủ để phát triển hay kiểm thử mọi hành vi. “Giảm giao sai cấp” chưa nói chính xác điều kiện nào dẫn đến cấp nào, dữ liệu sai bị chặn ra sao hoặc phải ghi sự kiện gì.

Ngược lại, không nên nhét mọi tên cột và chi tiết giao diện vào phần mục tiêu chỉ để nói đã đủ. Có thể liên kết sang nội dung chi tiết phù hợp.

## 3. FRD: làm rõ giải pháp thực hiện điều gì

FRD tập trung vào hành vi chức năng. Một cấu trúc có thể gồm:

| Nội dung | Câu hỏi cần trả lời |
|---|---|
| Vai trò và phạm vi | Ai sử dụng khả năng nào, phần nào của giải pháp được mô tả? |
| Sự kiện và điều kiện | Khi nào chức năng bắt đầu, cần dữ kiện gì? |
| Hành vi và kết quả | Giải pháp làm gì, tạo trạng thái/thông tin gì? |
| Quy tắc | Điều kiện, ngưỡng, thứ tự và nguồn nào được áp dụng? |
| Dữ liệu | Thông tin, định danh, đơn vị và nguồn nào cần thiết? |
| Ngoại lệ trong phạm vi | Đầu vào sai, thiếu điều kiện, trạng thái chưa rõ được xử lý ra sao? |
| Kiểm chứng | Ví dụ và tiêu chí nghiệm thu nào chứng minh đáp ứng? |

BPMN, bảng quyết định/DMN, từ điển dữ liệu và use case có thể được dùng trong hoặc liên kết từ FRD. Không phải mỗi tài liệu đều cần mọi loại mô hình.

### Khi nào FRD có ích?

Khi nhóm cần một góc nhìn chức năng thống nhất, có nhiều nhánh hoặc phải bàn giao cho các vai trò khó trao đổi thường xuyên. Nó cũng có thể phù hợp khi thỏa thuận bàn giao cần một gói hành vi rõ và có phiên bản.

### Giới hạn

Chỉ có chức năng chưa đủ cho mọi giải pháp. Phẩm chất, giao tiếp, điều kiện vận hành hoặc chuyển đổi có thể bị thiếu nếu chúng không được quản lý ở nguồn khác. Đừng giả định “có FRD” nghĩa là mọi yêu cầu đã được bao phủ.

FRD cũng không tự là thiết kế nội bộ. Nếu lựa chọn công cụ hoặc cấu trúc đã là ràng buộc xác nhận thì phải giữ; phần chưa quyết định không nên bị khóa tùy ý khi mô tả hành vi.

## 4. SRS: giữ một đặc tả phần mềm đủ phạm vi

Trong nghĩa được dùng ở bài này, SRS tổ chức những yêu cầu phần mềm cần để xây và xác nhận. Nó có thể bao gồm:

- Bối cảnh, ranh giới và vai trò.
- Hành vi chức năng và quy tắc liên quan.
- Dữ liệu, trạng thái và giao tiếp với người dùng/hệ thống khác.
- Phẩm chất hoặc điều kiện đo như hiệu năng, độ tin cậy, khả năng sử dụng khi có nhu cầu.
- Ràng buộc đã được xác nhận.
- Giả định, phụ thuộc và câu hỏi mở.
- Quan hệ truy vết và cách kiểm chứng.

Các mục phải được chọn theo phạm vi thực tế. Không điền các ngưỡng phẩm chất tùy ý để làm tài liệu trông đầy đủ. Nếu chưa có điều kiện hoặc mức chấp nhận, ghi câu hỏi cần xác nhận.

### Khi nào SRS có ích?

Khi cần một gói đặc tả phần mềm được tổ chức chặt, có nhiều giao tiếp, nhiều loại yêu cầu hoặc cần người đọc ở các thời điểm khác nhau vẫn hiểu cùng một nội dung. Một yêu cầu bàn giao cụ thể có thể quy định SRS và cấu trúc của nó.

SRS không chỉ dùng khi mọi yêu cầu đã biết từ đầu. Có thể phát triển qua phiên bản và ghi phần chưa rõ. Tuy nhiên, bản dùng cho một cam kết thực hiện phải có ranh giới và mức sẵn sàng đủ rõ.

### Giới hạn

SRS không tự xác nhận nhu cầu kinh doanh đúng, cũng không thay kế hoạch triển khai hoặc bằng chứng nghiệm thu. Nó có thể tham chiếu mục tiêu và nguồn, nhưng phải có cách đánh giá kết quả thực tế khi mục tiêu đòi hỏi điều đó.

Không mặc định SRS luôn là một tệp văn bản lớn. Cấu trúc và hình thức có thể phù hợp công cụ, miễn người sử dụng tìm được nội dung hiện hành, quan hệ và trạng thái.

## 5. Backlog: tổ chức việc để làm rõ và thực hiện theo thứ tự

Backlog có thể chứa nhu cầu, khả năng, lỗi cần sửa, công việc khám phá hoặc công việc hỗ trợ tùy phạm vi và quy ước nhóm. Một mục có thể là user story hoặc hình thức phù hợp khác; không bắt buộc mọi tác vụ đều giả làm câu “Là người dùng…”.

Một mục cần có đủ thông tin cho giai đoạn hiện tại. Mục ở xa có thể còn khái quát; mục sắp thực hiện cần điều kiện, dữ liệu, quy tắc, tiêu chí và phụ thuộc rõ hơn.

| Thông tin cần quản lý | Vai trò |
|---|---|
| Nhu cầu hoặc kết quả | Biết mục phục vụ ai và vì sao |
| Thứ tự/ưu tiên và căn cứ | Chọn việc tiếp theo theo giá trị, phụ thuộc và điều kiện |
| Mức làm rõ | Phân biệt ý tưởng, cần khảo sát, đủ cho phần thực hiện và phần đã xác nhận |
| Tiêu chí nghiệm thu | Biết hành vi hoặc kết quả đúng |
| Liên kết | Truy về mục tiêu, quy tắc, mô hình, dữ liệu và quyết định |
| Trạng thái và phụ thuộc | Biết phần bị chặn, cần ai hoặc cần nguồn nào |

### Khi nào backlog có ích?

Khi nhóm thực hiện từng phần, thường xuyên làm rõ và thay đổi thứ tự theo hiểu biết. Nó giúp liên kết công việc tiếp theo với kết quả và giới hạn hiện tại.

Backlog cũng có thể cùng tồn tại với BRD, FRD hoặc SRS. Một đặc tả có phiên bản không ngăn việc lập các mục công việc theo đợt; một backlog cập nhật thường xuyên không ngăn việc có nguồn quy tắc chung.

### Giới hạn

Một tập thẻ rời có thể che hành vi xuyên suốt. Nếu mỗi mục lặp ngưỡng tiền khác nhau hoặc bỏ điều kiện tiên quyết, từng thẻ có thể được hoàn thành mà quy trình tổng thể vẫn sai.

Đánh dấu một mục “xong” chưa tự chứng minh mục tiêu kinh doanh đã đạt. Cũng cần quản lý yêu cầu dùng chung, giao tiếp, phẩm chất, chuyển đổi và phép đo nếu liên quan. Không để chúng biến mất chỉ vì không nằm gọn trong một user story.

## 6. So sánh để chọn, không chia thành hai phe

| Cần giải quyết | Hình thức thường có ích | Điều phải giữ dù chọn gì |
|---|---|---|
| Quyết định lý do, mục tiêu và ranh giới | BRD hoặc bản mô tả kinh doanh tương đương | Nguồn, kết quả mong muốn, phạm vi và phần chưa biết |
| Hiểu hành vi, quy tắc, dữ liệu của nhóm khả năng | FRD hoặc phần chức năng trong đặc tả chung | Điều kiện, kết quả, ngoại lệ và kiểm chứng |
| Bàn giao yêu cầu phần mềm trên nhiều góc | SRS hoặc kho đặc tả có cấu trúc tương đương | Chức năng, phẩm chất, dữ liệu, giao tiếp, ràng buộc và truy vết theo phạm vi |
| Chọn và thực hiện công việc theo đợt | Backlog có nội dung đủ mức cần thiết | Thứ tự, phụ thuộc, tiêu chí và nguồn quy tắc hiện hành |
| Vừa có bàn giao chính thức vừa thực hiện từng phần | Kết hợp nguồn đặc tả có phiên bản với backlog tham chiếu | Không sao chép thành các nguồn mâu thuẫn; quản lý thay đổi có căn cứ |

Không suy ra chỉ từ nhãn “linh hoạt” hoặc “theo giai đoạn” rằng phải có/không được có một loại tài liệu. Cách làm phải phù hợp nhu cầu sử dụng và điều kiện đã được giao.

### Bảy câu hỏi lựa chọn

1. Ai cần dùng kết quả và để quyết định/làm gì?
2. Quy mô, nhánh và giao tiếp phức tạp đến đâu?
3. Mức chưa chắc chắn cần giải quyết trước cam kết nào?
4. Các vai trò có thể trao đổi trực tiếp đến đâu, hay cần đọc lại độc lập?
5. Có mẫu, thỏa thuận hoặc yêu cầu bàn giao cụ thể không?
6. Ai giữ nội dung hiện hành, kiểm soát phiên bản và xác nhận thay đổi?
7. Cần liên kết bằng chứng nghiệm thu và đánh giá giá trị ra sao?

Nếu chưa rõ câu trả lời, có thể đề xuất một cấu trúc gọn để rà soát. Không cần tạo đủ bốn hình thức rồi mới chọn thứ sẽ dùng.

## 7. Ví dụ chung: đặc tả phiếu đề nghị chi

### 7.1. Dữ kiện nghiệp vụ bắt buộc

Dùng các quy tắc giả lập:

1. **Trước tiên kiểm tra số tiền phải là số nguyên dương.** Giá trị thiếu, 0, âm hoặc có phần thập phân chưa đủ điều kiện.
2. Nếu số tiền hợp lệ nhưng **thiếu chứng từ**, trả lại để bổ sung **trước khi chọn cấp duyệt**.
3. Phiếu hợp lệ, đủ chứng từ và **dưới 20.000.000 đồng** do trưởng bộ phận duyệt.
4. Phiếu hợp lệ, đủ chứng từ và **từ 20.000.000 đồng** do giám đốc duyệt.
5. Cần đo **thời gian chờ** và **tỷ lệ sai cấp**.

Đúng 20 triệu đồng thuộc giám đốc nếu đủ điều kiện. Phiếu 25 triệu đồng thiếu chứng từ phải trả lại, chưa chọn cấp. Không làm tròn ngầm số có phần thập phân.

Danh mục chứng từ, cách sửa/gửi lại, nguồn người giữ vai trò và ủy quyền chưa được cho. Bất kỳ hình thức nào cũng phải thể hiện phần chưa biết, không tự bổ sung để đủ mục tài liệu.

### 7.2. Cùng nội dung, cách tổ chức khác nhau

| Nội dung cần giữ | Nếu dùng tài liệu tổng hợp | Nếu dùng backlog |
|---|---|---|
| Nhu cầu/mục tiêu | Phần kinh doanh và nguồn | Mục tiêu sáng kiến liên kết các mục |
| Ranh giới và luồng | Sơ đồ bối cảnh, BPMN/diễn giải phù hợp | Nguồn phạm vi/luồng chung liên kết từ các mục |
| Quy tắc | Bộ quy tắc, bảng quyết định/DMN khi cần | Nguồn quy tắc chung; các mục tham chiếu, không viết lại lệch |
| Hành vi | Yêu cầu mã hóa theo phần | Story hoặc mục hành vi có điều kiện/kết quả |
| Dữ liệu và giao tiếp | Phần dữ liệu, nguồn, sự kiện | Liên kết đặc tả dữ liệu/giao tiếp chung, cùng công việc làm rõ |
| Nghiệm thu | Tiêu chí và ca kiểm tra truy vết | Tiêu chí ở mục và bộ ca xuyên luồng khi cần |
| Câu hỏi mở | Danh sách có tác động và người xử lý | Mục hoặc liên kết câu hỏi, trạng thái chặn phần liên quan |

Không bắt buộc tạo một tệp riêng cho mỗi hàng. Cần một đường đi rõ từ mục tiêu tới quy tắc, hành vi và bằng chứng, cùng trạng thái sử dụng hiện tại.

### 7.3. Ca nghiệm thu không được đổi theo hình thức

| Đầu vào | Kết quả theo quy tắc |
|---|---|
| 0 đồng | Chưa chuyển duyệt vì không phải số nguyên dương |
| 19.999.999 đồng, đủ chứng từ | Trưởng bộ phận |
| 20.000.000 đồng, đủ chứng từ | Giám đốc |
| 25.000.000 đồng, thiếu chứng từ | Trả lại bổ sung trước chọn cấp |
| 20.000.000,5 đồng, đủ chứng từ | Không hợp lệ vì không nguyên; chưa chuyển duyệt |

Dấu phẩy ở dòng cuối là dấu thập phân. Ca biên và điều kiện chặn phải xuất hiện trong bằng chứng dù nhóm dùng SRS, FRD hay thẻ công việc. Một yêu cầu được phân nhỏ không cho phép tạm giao sai phiếu chưa hỗ trợ.

### 7.4. Phép đo cũng cần một nguồn định nghĩa

Định nghĩa làm việc của bài:

- **Thời gian chờ lượt giao đầu tiên:** từ thời điểm giao đến lúc người được giao bắt đầu xử lý lượt đó, theo thời gian trôi qua. Lượt chưa bắt đầu báo riêng tuổi chờ tại thời điểm quan sát.
- **Tỷ lệ sai cấp khi giao lần đầu:** số phiếu hợp lệ, đủ chứng từ có cấp giao đầu tiên khác cấp chuẩn, chia tổng số phiếu hợp lệ, đủ chứng từ đã giao lần đầu trong cùng tập đo, nhân 100%.

Phiếu sai số tiền hoặc thiếu chứng từ chưa giao không thuộc mẫu số sai cấp. Mẫu số bằng 0 thì báo chưa có dữ liệu để tính. Mỗi phiếu tính một lần; bản ghi trùng hoặc giao lại không tự tạo phiếu mới.

Cần nguồn mã phiếu, điều kiện, cấp giao đầu và mốc thời gian phù hợp. Nếu dữ liệu chưa đủ, ghi giới hạn và việc bổ sung. Không đặt một mức mục tiêu tùy ý hoặc coi thời gian từ nộp đến hoàn tất là cùng chỉ số.

## 8. Kết hợp hình thức mà không duy trì nhiều sự thật

Có thể chọn một nơi giữ nội dung nghiệp vụ chính, một nơi quản lý công việc và các liên kết giữa chúng. Ví dụ:

```text
Mục tiêu và phạm vi
  → Quy trình, quy tắc, dữ liệu, giao tiếp hiện hành
      → Yêu cầu/mục backlog thực hiện
          → Tiêu chí và bằng chứng nghiệm thu
              → Chỉ số đánh giá sau thay đổi
```

Nếu cần một bản SRS bàn giao có phiên bản, phải biết nó tương ứng với những mục backlog nào và thay đổi sau mốc đó được xử lý ra sao. Không tự gọi cả bản bàn giao và thẻ mới sửa là nguồn hiện hành cho cùng một quy tắc khi nội dung đã khác.

### Thông tin cần quản lý chung

- Mã và phạm vi nội dung.
- Trạng thái xác nhận/sẵn sàng cùng nguồn quyết định.
- Phiên bản hoặc mốc bàn giao.
- Quan hệ truy vết và phụ thuộc.
- Câu hỏi còn mở và tác động.
- Cách đề nghị, đánh giá và xác nhận thay đổi theo phân quyền.

Không phải mọi sửa lỗi gõ đều cần một quy trình nặng. Những thay đổi làm đổi hành vi, thẩm quyền, dữ liệu hoặc cam kết phải được ghi nhận phù hợp với tác động.

## 9. Thực hành: chọn gói đặc tả cho ba bối cảnh

### Đề bài

Dùng toàn bộ dữ kiện phiếu chi ở phần 7. Ba bối cảnh dưới đây là **các lựa chọn tổ chức độc lập để luyện tập**, không phải ba nhà cung cấp và không dùng bộ dữ liệu Fit-Gap CRM.

| Bối cảnh | Nhu cầu sử dụng |
|---|---|
| A | Nhóm mới xác định vấn đề, cần người bảo trợ quyết định phạm vi và có nên phân tích tiếp. Chưa chọn giải pháp; danh mục chứng từ và dữ liệu nền chưa rõ |
| B | Nhóm nội bộ thực hiện từng phần, có thể trao đổi thường xuyên. Cần chọn việc tiếp theo, nghiệm thu theo phần nhưng vẫn giữ quy tắc và luồng chung |
| C | Có yêu cầu bàn giao SRS theo thỏa thuận đã được giao. Nhóm tiếp nhận sẽ đọc ở thời điểm khác, cần hành vi, dữ liệu, giao tiếp, phẩm chất và căn cứ kiểm chứng rõ. Nhóm thực hiện vẫn muốn quản lý công việc bằng backlog |

Hãy thực hiện:

1. Với mỗi bối cảnh, đề xuất hình thức chính và nội dung tối thiểu cần có.
2. Giải thích điều chưa cần tạo hoặc chưa thể hoàn thiện, dựa trên quyết định sử dụng.
3. Với B, nêu cách giữ quy tắc chung và ca xuyên luồng khi chia mục.
4. Với C, giải thích cách tuân theo bàn giao SRS đồng thời dùng backlog mà không tạo mâu thuẫn.
5. Nêu câu hỏi mở về chứng từ, người giữ vai trò và phép đo phải giữ dù chọn hình thức nào.
6. Chỉ ra vì sao các nhận định “đã có BRD nên đủ để xây”, “dùng backlog thì không cần tài liệu” và “SRS phải cố định từ đầu” chưa phù hợp.

### Tự đối chiếu: lựa chọn theo bối cảnh

| Bối cảnh | Đề xuất có thể phù hợp | Giới hạn |
|---|---|---|
| A | Bản mô tả kinh doanh ngắn theo mục đích BRD: vấn đề, nguồn, mục tiêu dự kiến, phạm vi, lựa chọn và câu hỏi ưu tiên | Chưa cần mô tả chi tiết mọi màn hình hoặc đóng một SRS như đã chốt giải pháp; không bịa dữ liệu nền |
| B | Backlog liên kết nguồn phạm vi, luồng, quy tắc, dữ liệu và tiêu chí; làm rõ dần theo thứ tự thực hiện | Trao đổi thường xuyên không thay việc lưu quyết định và điều kiện quan trọng |
| C | SRS theo thỏa thuận và mức nội dung cần bàn giao, kết hợp backlog tham chiếu cùng mã/phần | Không tự bỏ SRS; cần mốc phiên bản, truy vết và cách quản lý thay đổi giữa hai nguồn |

Có thể có cách tổ chức khác phù hợp nếu vẫn đáp ứng điều kiện đã giao và nhu cầu sử dụng. Chọn theo nội dung, không theo mong muốn có ít hoặc nhiều tài liệu nhất.

### Tự đối chiếu: B và C

Với B, các mục có thể tách điều kiện số tiền, phản hồi chứng từ, xác định cấp và dữ liệu theo dõi. Nguồn chung giữ thứ tự và ngưỡng; ca số tiền sai, thiếu hồ sơ và đúng 20 triệu kiểm tra xuyên các phần. Phải có hành vi rõ cho phần chưa hỗ trợ trước khi đưa vào dùng, không coi mỗi thẻ hoàn tất là toàn quy trình đúng.

Với C, SRS thể hiện bản bàn giao và căn cứ chấp nhận theo thỏa thuận. Backlog chia việc thực hiện và liên kết tới đúng yêu cầu/phiên bản. Khi có thay đổi hành vi, đánh giá tác động và cập nhật phần đặc tả liên quan theo thẩm quyền, không chỉ sửa thẻ rồi để bản bàn giao giữ nội dung trái ngược.

### Tự đối chiếu: câu hỏi và nhận định sai

Các câu hỏi quan trọng gồm: ai sở hữu danh mục và xác nhận đủ chứng từ; nguồn người giữ vai trò áp dụng theo bộ phận/thời điểm thế nào; nguồn nào ghi giao đầu và bắt đầu xử lý; đơn vị dòng, trạng thái, mốc chốt và dữ liệu thiếu được xử lý ra sao. Các hình thức khác nhau vẫn phải giữ câu hỏi và ảnh hưởng của chúng.

BRD có thể đủ cho quyết định phạm vi mà chưa đủ để xây. Backlog vẫn cần nội dung dùng được, nguồn quy tắc và bằng chứng; không có tài liệu dài không có nghĩa không có đặc tả. SRS có thể được phát triển và quản lý qua phiên bản; bản dùng cho cam kết cần ranh giới và mức xác nhận rõ, không giả vờ phần chưa biết đã cố định.

## 10. Kiểm tra lựa chọn trước khi áp dụng

- Có biết ai dùng kết quả và để quyết định/làm gì không?
- Nội dung đáp ứng câu hỏi, ranh giới và điều kiện bàn giao đã được giao chưa?
- Hành vi, quy tắc, dữ liệu, giao tiếp, phẩm chất và chuyển đổi liên quan được giữ ở đâu?
- Các mục có trạng thái, nguồn, câu hỏi mở và điều kiện kiểm chứng rõ không?
- Nếu kết hợp tài liệu và backlog, có nguồn hiện hành và quan hệ phiên bản rõ không?
- Việc chia nhỏ có giữ điều kiện tiên quyết và ca xuyên luồng không?
- Mọi hình thức có dùng cùng định nghĩa đo và dữ kiện nghiệp vụ không?
- Có nội dung nào được tạo chỉ vì tên mẫu, hoặc bị bỏ chỉ vì nhãn phương pháp phát triển không?

Cách tổ chức yêu cầu phù hợp giúp người đọc tìm được điều cần biết, thực hiện đúng và kiểm chứng được kết quả. BRD, FRD, SRS và backlog có ích khi phục vụ các mục đích đó, với nội dung và quan hệ rõ ràng.