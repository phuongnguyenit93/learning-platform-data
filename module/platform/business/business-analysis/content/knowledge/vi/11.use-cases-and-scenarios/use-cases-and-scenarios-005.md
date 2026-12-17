# Phân rã chức năng theo khả năng nghiệp vụ và giá trị sử dụng

Một chức năng có tên “quản lý phiếu chi” thường quá rộng để trao đổi, ước lượng hoặc nghiệm thu. Nhưng nếu phân rã ngay thành “tạo bảng”, “xây API” và “làm màn hình”, nhóm lại dễ mất câu hỏi người sử dụng cần đạt kết quả gì. BA cần chia phạm vi theo **khả năng nghiệp vụ và giá trị sử dụng**, rồi mới liên kết với các công việc thực hiện.

Trong module BUSINESS_ANALYSIS, cách phân rã này giúp nối khảo sát nhu cầu với use case, BPMN, quy tắc DMN, đặc tả, backlog và nghiệm thu. Nó cũng giúp nhận ra dữ liệu và trách nhiệm dùng chung để đối soát SQL, đánh giá giá trị và phân định ranh giới giữa các hệ thống.

Sau bài học, bạn có thể:

- Phân biệt khả năng nghiệp vụ, chức năng, bước quy trình, use case và tác vụ kỹ thuật.
- Chia một phạm vi rộng thành các phần có mục đích, đầu vào, đầu ra và ranh giới rõ.
- Liên kết mỗi phần với người dùng, giá trị và bằng chứng kiểm chứng.
- Nhận diện phụ thuộc, điều kiện tiên quyết và khả năng dùng chung.
- Chọn lát thực hiện có ích mà không bỏ hoặc vi phạm quy tắc xuyên chức năng.

## 1. Phân biệt các góc nhìn trước khi chia nhỏ

| Khái niệm | Câu hỏi trả lời | Ví dụ |
|---|---|---|
| Khả năng nghiệp vụ | Tổ chức cần có khả năng làm gì? | Quản lý tiếp nhận và giao duyệt phiếu đề nghị chi |
| Chức năng | Giải pháp hoặc phần phạm vi thực hiện hành vi gì? | Kiểm tra điều kiện, trả lại hồ sơ, xác định cấp |
| Quy trình | Công việc diễn ra theo thứ tự, vai trò và điều kiện nào? | Kiểm tra tiền → kiểm tra chứng từ → chọn cấp |
| Use case | Tác nhân tương tác để đạt mục tiêu nào? | Người đề nghị gửi phiếu và nhận kết quả tiếp nhận |
| Story | Nhu cầu ngắn theo vai trò, khả năng và giá trị để làm rõ thêm | Người đề nghị biết phần cần bổ sung để làm tiếp đúng |
| Tác vụ kỹ thuật | Người thực hiện xây hoặc cấu hình phần nào? | Tạo nơi lưu sự kiện, triển khai giao tiếp hoặc cập nhật giao diện |

Không phải các khái niệm tương ứng một–một. Một use case có thể cần nhiều chức năng; một chức năng dùng chung có thể hỗ trợ nhiều use case. Một khả năng có thể được đáp ứng bằng con người, quy trình, dữ liệu và nhiều công cụ.

### Không phân rã theo sơ đồ tổ chức một cách máy móc

Một mục tiêu người dùng có thể đi qua nhiều bộ phận. Nếu chia thành “chức năng phòng A” và “chức năng phòng B”, điểm bàn giao hoặc dữ liệu chung có thể bị bỏ trống.

Cũng không chia theo màn hình làm căn cứ duy nhất. Một màn hình có thể phục vụ nhiều khả năng; một khả năng có thể cần nhiều kênh hoặc không có giao diện trực tiếp. Hãy giữ kết quả nghiệp vụ trước, rồi ánh xạ sang thành phần thực hiện theo quyết định thiết kế phù hợp.

## 2. Bắt đầu bằng kết quả và ranh giới

Trước khi lập cây phân rã, xác định:

- Ai nhận giá trị hoặc dùng kết quả?
- Vấn đề hay nhu cầu nào đang được giải quyết?
- Đối tượng nghiệp vụ nào được xử lý?
- Sự kiện bắt đầu và kết quả kết thúc là gì?
- Quy tắc hoặc ràng buộc nào phải giữ ở mọi phần liên quan?
- Phần nào đã chọn thực hiện, phần nào chỉ cần hiểu giao tiếp?
- Bằng chứng nào cho biết kết quả đúng?

Ví dụ, “tiếp nhận đến giao cấp duyệt lần đầu” là một phạm vi khác “tiếp nhận đến thanh toán xong”. Từ tên “phiếu chi” không thể tự suy ra phải bao gồm ngân hàng, hạch toán và ngân sách.

Nếu ranh giới chưa rõ, có thể lập bản nháp với câu hỏi. Không coi cây chức năng tự tạo ra quyền mở rộng phạm vi.

## 3. Cách phân rã theo khả năng nghiệp vụ

### 3.1. Đặt tên bằng kết quả hoặc hành vi có nghĩa

Dùng tên như “kiểm tra số tiền”, “xác định đủ chứng từ”, “xác định cấp duyệt” hoặc “cung cấp dữ liệu theo dõi”. Tránh tên “xử lý chung”, “phần còn lại” hoặc một nhãn công nghệ chưa cho thấy hành vi.

Đối với mức khả năng cao, tên có thể ổn định hơn như “quản lý hoàn tiền”. Ở mức chức năng, nêu hành vi cụ thể đủ để nhận biết phạm vi. Không trộn một nhóm rất rộng với một thao tác bấm nút ở cùng cấp mà không giải thích quan hệ.

### 3.2. Tạo cây có độ sâu phù hợp

Một cây minh họa:

```text
Quản lý tiếp nhận và giao duyệt phiếu
├─ Tiếp nhận và phản hồi điều kiện
│  ├─ Tiếp nhận dữ kiện phiếu
│  ├─ Kiểm tra số tiền
│  ├─ Đánh giá chứng từ
│  └─ Cung cấp kết quả chưa đủ điều kiện hoặc cần bổ sung
├─ Xác định và giao đúng thẩm quyền
│  ├─ Xác định cấp theo quy tắc
│  ├─ Xác định người giữ vai trò nếu thuộc phạm vi
│  └─ Giao và ghi kết quả theo giao tiếp được xác nhận
└─ Theo dõi và đối soát vận hành
   ├─ Liên hệ phiếu, lượt và sự kiện
   ├─ Đối chiếu cấp chuẩn với cấp giao đầu
   └─ Cung cấp dữ liệu chờ và phần chưa tính được
```

Cây cho biết các phần chức năng, **không biểu diễn thứ tự thực hiện**. Không được nhìn vị trí các nhánh rồi cho rằng đánh giá chứng từ luôn độc lập với kiểm tra tiền. Thứ tự và điều kiện phải được mô tả bằng quy trình, quy tắc hoặc đặc tả liên quan.

Các nhánh người nhận/giao trong ví dụ chỉ được đưa vào cam kết khi phạm vi và nguồn đã xác nhận. Cây có thể bao phủ khả năng cần tìm hiểu rộng hơn phần triển khai của một đợt.

### 3.3. Mô tả mỗi phần đủ để kiểm tra ranh giới

| Thuộc tính | Nội dung cần nêu |
|---|---|
| Mã và tên | Định danh ổn định, hành vi hoặc kết quả rõ |
| Mục đích/giá trị | Ai dùng kết quả để làm gì? |
| Đầu vào | Đối tượng, dữ kiện, trạng thái hoặc sự kiện cần có |
| Đầu ra | Quyết định, thông tin, trạng thái hoặc sự kiện tạo ra |
| Quy tắc | Điều kiện phải giữ và nguồn hiện hành |
| Ranh giới | Phần thực hiện và phần giao tiếp/chưa cam kết |
| Phụ thuộc | Nguồn, quyết định hoặc phần khác cần sẵn sàng |
| Kiểm chứng | Ví dụ hoặc bằng chứng để xác nhận phần đúng |
| Trạng thái | Đã rõ, còn giả định, chờ xác nhận hoặc ngoài đợt |

Không cần mỗi chức năng thành một tài liệu riêng. Có thể dùng một bảng chung cùng các mô hình liên kết. Tên cây chỉ là điểm bắt đầu, không đủ thay đặc tả.

## 4. Liên kết với giá trị sử dụng

Một phần có giá trị khi giúp người hoặc hệ thống nhận kết quả có ý nghĩa trong bối cảnh. Điều này không đồng nghĩa mọi hàm nhỏ đều phải độc lập tạo giá trị cho người dùng cuối.

| Phần | Bên sử dụng kết quả | Giá trị hoặc đóng góp |
|---|---|---|
| Phản hồi tiền không hợp lệ | Người đề nghị | Biết dữ kiện cần sửa, tránh tiếp tục từ đầu vào sai |
| Phản hồi thiếu chứng từ | Người đề nghị, tiếp nhận | Biết việc cần bổ sung và giữ đúng điều kiện trước duyệt |
| Xác định cấp | Bước giao việc, người nhận liên quan | Có căn cứ phân cấp nhất quán |
| Xác định người nhận | Bước giao việc | Liên hệ cấp nghiệp vụ với cá nhân theo nguồn và hiệu lực |
| Ghi sự kiện | Vận hành, người đối soát | Có dấu vết để kiểm tra kết quả và đo thời gian |
| Tổng hợp chỉ số | Chủ quy trình | Nhận diện nơi cần khảo sát hoặc cải tiến |

“Ghi sự kiện” có thể là khả năng hỗ trợ, chưa tạo một trải nghiệm hoàn chỉnh riêng. Nó vẫn có lý do nếu liên kết rõ tới nghiệm thu, đối soát hoặc phép đo. Không cần viết giá trị vòng tròn như “lưu dữ liệu để có dữ liệu”.

### Tránh đánh đồng đầu ra và hiệu quả kinh doanh

Có chức năng tự chọn cấp chưa chứng minh tỷ lệ sai cấp thực tế đã giảm. Có báo cáo chưa chứng minh người dùng ra quyết định tốt hơn. Cần giữ chuỗi từ nhu cầu → khả năng → sử dụng → kết quả, cùng bằng chứng phù hợp cho mỗi phần.

Nếu chưa có dữ liệu về lợi ích, ghi đây là đóng góp dự kiến cần kiểm chứng. Không tự gán tỷ lệ cải thiện hoặc số tiền tiết kiệm cho từng nhánh.

## 5. Giữ các điều kiện xuyên chức năng

Khi chia nhỏ, điều kiện chung dễ bị mất ở ranh giới. Mỗi phần có thể chạy đúng theo đầu vào giả định nhưng toàn chuỗi vẫn sai nếu không ai bảo đảm đầu vào đó.

### Tình huống phiếu đề nghị chi

Quy tắc giả lập bắt buộc:

1. **Trước tiên kiểm tra số tiền là số nguyên dương.** Giá trị thiếu, 0, âm hoặc có phần thập phân chưa đủ điều kiện.
2. Nếu số tiền hợp lệ nhưng **thiếu chứng từ**, trả lại để bổ sung **trước khi chọn cấp duyệt**.
3. Phiếu hợp lệ, đủ chứng từ và **dưới 20.000.000 đồng** do trưởng bộ phận duyệt.
4. Phiếu hợp lệ, đủ chứng từ và **từ 20.000.000 đồng** do giám đốc duyệt.
5. Cần đo **thời gian chờ** và **tỷ lệ sai cấp**.

Đúng 20 triệu đồng thuộc giám đốc nếu đủ điều kiện. Phiếu 25 triệu thiếu chứng từ chưa được chọn cấp. Không làm tròn ngầm số có phần thập phân để chuyển tiếp.

Bài chưa cung cấp danh mục chứng từ, cách sửa/gửi lại, nguồn người giữ chức danh hoặc ủy quyền. Các phần cần cho đặc tả chi tiết phải được làm rõ, không tự điền như đã được xác nhận.

### Giao tiếp giữa phần kiểm tra và phần phân cấp

Có thể tách “kiểm tra điều kiện” và “xác định cấp”, nhưng phải biết:

- Ai hoặc phần nào xác nhận tiền hợp lệ và chứng từ đủ?
- Kết quả đó liên hệ với đúng phiếu và dữ kiện nào?
- Điều gì bảo đảm không gọi chọn cấp từ phiếu chưa đạt?
- Nếu dữ kiện đổi sau kiểm tra, kết quả trước còn dùng được không?
- Nếu chưa biết chứng từ đủ hay thiếu, ai xử lý và kết quả nào được phép?

Bài chưa chốt mọi cơ chế kỹ thuật. BA cần mô tả nghĩa, trách nhiệm và hành vi cần bảo đảm; nhóm thực hiện chọn thiết kế trong ràng buộc đã thống nhất. Không giả định các phần độc lập tự tạo ra thứ tự đúng.

## 6. Phân rã khác với chia đợt thực hiện

Cây chức năng giúp hiểu cấu trúc. Một đợt thực hiện cần chọn phần có thể sử dụng hoặc kiểm chứng có ý nghĩa trong điều kiện đã thống nhất. Hai cách chia có thể khác nhau.

### 6.1. Lát theo tầng kỹ thuật

“Làm toàn bộ dữ liệu → làm toàn bộ dịch vụ → làm toàn bộ giao diện” có thể là cách tổ chức tác vụ kỹ thuật, nhưng mỗi tầng chưa tạo kết quả người dùng hoàn chỉnh. Nếu chỉ nghiệm thu từng tầng mà không kiểm tra xuyên luồng, có thể bỏ lỗi điều kiện và giao tiếp.

Các tác vụ này vẫn cần thiết. Phải liên kết chúng với khả năng và ca kiểm chứng, không gọi mỗi tầng là một giá trị sử dụng đã hoàn tất nếu chưa có căn cứ.

### 6.2. Lát theo kết quả sử dụng

Một phần nhỏ có thể là “tiếp nhận tiền không hợp lệ và phản hồi để sửa” hoặc “phiếu đủ điều kiện được xác định cấp đúng với dữ liệu chứng từ đã được xác nhận”. Cần làm rõ đầu vào, giới hạn, phần dùng được và phần chưa hỗ trợ.

Không được đưa một lát thiếu điều kiện bắt buộc vào vận hành như thể đã đáp ứng toàn quy trình. Ví dụ, chỉ hỗ trợ số tiền dưới 20 triệu không cho phép tự gửi mọi phiếu từ ngưỡng về trưởng bộ phận. Cần quyết định phạm vi sử dụng và cách xử lý nhóm chưa hỗ trợ, không tự đặt hành vi sai.

### 6.3. Phân biệt mục khám phá và mục thực hiện

“Xác nhận danh mục chứng từ” là công việc khám phá hoặc quyết định cần có, không phải cùng loại với “thực hiện kiểm tra chứng từ”. Có thể đưa vào kế hoạch/backlog với trạng thái phù hợp, giữ quan hệ chặn phần phụ thuộc.

Không coi một chức năng đã sẵn sàng chỉ vì cây có tên và nhóm đã ước lượng sơ bộ. Các điều kiện cốt lõi còn thiếu phải được nêu rõ.

## 7. Lập ma trận phụ thuộc và trách nhiệm

| Phần | Cần nhận | Cung cấp | Khoảng thiếu có thể chặn |
|---|---|---|---|
| Kiểm tra tiền | Giá trị tiền và đơn vị theo giao tiếp | Kết quả hợp lệ/không hợp lệ theo quy tắc | Định dạng, dữ liệu thiếu và phản hồi chi tiết nếu chưa xác nhận |
| Đánh giá chứng từ | Phiếu có tiền hợp lệ; danh mục và dữ kiện hồ sơ | Kết quả đủ/thiếu theo phạm vi | Chưa có danh mục hoặc người xác nhận |
| Chọn cấp | Tiền hợp lệ, hồ sơ đủ và quy tắc | Cấp trưởng bộ phận/giám đốc | Dữ kiện không liên hệ đúng thời điểm/phiếu |
| Giao người nhận | Cấp, bộ phận/hiệu lực nếu cần, nguồn vai trò | Kết quả giao và dấu thời gian | Không có/nhiều người nhận, nguồn không phản hồi chưa có hành vi |
| Đo và đối soát | Dữ kiện, cấp thực tế, sự kiện và khóa | Chỉ số cùng phần dữ liệu chưa tính được | Thiếu lịch sử giao đầu hoặc mốc bắt đầu |

Các vai trò sở hữu phải được xác nhận theo tổ chức thật. Không ghi “nhóm khác lo” thay cho đầu ra, người nhận và điều kiện chấp nhận. Một phụ thuộc rõ giúp tìm khoảng trống ở giữa hai phần, nơi không bên nào tự tạo đủ kết quả.

### Khả năng dùng chung cần nguồn chính

Quy tắc số tiền, danh mục chứng từ hoặc nguồn vai trò có thể dùng ở nhiều chức năng. Cần nơi giữ nội dung hiện hành và cách tham chiếu. Không chép mỗi nhánh một ngưỡng khác nhau hoặc định nghĩa “đủ” riêng rồi kỳ vọng toàn hệ thống nhất quán.

Việc một khả năng dùng chung không tự quyết định kiến trúc phải tập trung hay phân tán. Đó là lựa chọn thiết kế cần căn cứ; phân tích BA trước hết làm rõ cùng nghĩa và kết quả phải giữ.

## 8. Thiết kế kiểm chứng cho từng phần và xuyên chuỗi

Hai mức đều cần:

| Mức | Mục đích | Ví dụ |
|---|---|---|
| Từng phần | Xác nhận chức năng tạo đúng kết quả với đầu vào đã xác định | Bộ chọn cấp trả giám đốc với 20 triệu, đủ điều kiện |
| Xuyên chuỗi | Xác nhận các phần liên kết giữ điều kiện và kết quả | Phiếu 25 triệu thiếu chứng từ không đi vào bộ chọn cấp |

Nếu chỉ kiểm tra bộ chọn cấp với đầu vào luôn hợp lệ, chưa chứng minh phần tiếp nhận chặn đúng. Nếu chỉ kiểm tra giao diện báo lỗi, chưa chứng minh phía sau chưa tạo kết quả chọn/giao cấp.

### Bộ ca trọng yếu

| Ca | Đầu vào | Kết quả đúng |
|---|---|---|
| T1 | Số tiền 0, đủ chứng từ | Chặn tại kiểm tra tiền, chưa chuyển duyệt |
| T2 | 19.999.999 đồng, đủ chứng từ | Trưởng bộ phận |
| T3 | 20.000.000 đồng, đủ chứng từ | Giám đốc |
| T4 | 25.000.000 đồng, thiếu chứng từ | Trả lại bổ sung trước chọn cấp |
| T5 | 20.000.000,5 đồng, đủ chứng từ | Không nguyên, chưa chuyển duyệt, không làm tròn ngầm |

Dấu phẩy ở T5 là dấu thập phân. Cần bổ sung ca thiếu tiền, số âm, gửi lại hoặc nguồn vai trò theo phạm vi thực tế. Bài chưa cung cấp hành vi chi tiết cho mọi ngoại lệ, nên phải xác nhận trước khi tạo kết quả nghiệm thu tương ứng.

## 9. Phân rã phải giữ đủ dữ liệu đo giá trị

Định nghĩa làm việc của bài:

- **Thời gian chờ lượt giao đầu tiên:** thời điểm người được giao bắt đầu xử lý trừ thời điểm giao lượt đó, theo thời gian trôi qua. Lượt chưa bắt đầu báo riêng tuổi chờ tại thời điểm quan sát.
- **Tỷ lệ sai cấp khi giao lần đầu:** số phiếu hợp lệ, đủ chứng từ có cấp giao đầu tiên khác cấp chuẩn, chia tổng số phiếu hợp lệ, đủ chứng từ đã giao lần đầu trong cùng tập đo, nhân 100%.

Phiếu sai tiền hoặc thiếu chứng từ chưa giao không thuộc mẫu số sai cấp. Mẫu số bằng 0 thì báo chưa có dữ liệu để tính. Mỗi phiếu tính một lần cho chỉ số giao đầu; giao lại hoặc bản ghi trùng không tự tạo phiếu mới.

Nếu phần phân cấp chỉ xuất tên cấp, phần đo chưa tự có lịch sử giao thực tế và mốc bắt đầu. Cần chỉ ra nguồn nào ghi từng sự kiện, khóa nối và trách nhiệm. Chưa có nguồn mốc bắt đầu thì chưa tính được chờ theo định nghĩa, không thay mốc hoàn tất hoặc cập nhật cuối rồi giữ cùng tên.

SQL có thể kiểm tra trên dữ liệu khi đơn vị phiếu/lượt, nguồn, mốc và phạm vi rõ. Chạy truy vấn không thay quyết định phân chia trách nhiệm ghi nhận giữa các chức năng.

## 10. Ví dụ độc lập: không phân rã nhầm theo số bản tin

Đơn hàng giả lập 900.000 đồng có hai yêu cầu hoàn 300.000 và 200.000 đồng; yêu cầu thứ hai gửi trùng cùng định danh/nội dung. Trong tình huống này, khả năng cần phân tích có thể gồm nhận diện yêu cầu, thực hiện/xác nhận giao dịch, phản hồi trạng thái và đối soát.

Không phân rã thành “hoàn lần một, hoàn lần hai, hoàn lần ba” chỉ vì nhật ký có ba lần nhận. Một yêu cầu có thể được nhận nhiều lần; giao dịch là đối tượng khác cần trạng thái kết quả.

Nếu sổ đã đối soát đầy đủ xác nhận đúng hai giao dịch thành công 300.000 và 200.000 đồng, không có khoản hoặc điều chỉnh khác, tổng hoàn là 500.000 đồng; phần giá trị đơn chưa hoàn theo phép trừ là 400.000 đồng. Nếu chỉ có nhật ký nhận, chưa đủ căn cứ xác nhận tiền đã chuyển.

Ví dụ này độc lập với phiếu chi. Nó cho thấy phân rã cần dựa vào khái niệm và khả năng nghiệp vụ, giữ định danh xuyên các phần để gửi lại không tự bị hiểu thành một ý định hoàn mới. Cách phản hồi, ngoại lệ chờ hoặc xử lý gần đồng thời cần được xác nhận khi đặc tả giải pháp thật.

## 11. Thực hành: sửa cây chức năng thiếu giá trị và phụ thuộc

### Đề bài

Dùng các quy tắc phiếu chi ở phần 5. Mục tiêu phạm vi đang xem xét là tiếp nhận, trả lại khi chưa đủ điều kiện, xác định/giao cấp lần đầu và dữ liệu theo dõi. Phần giao người cụ thể còn cần nguồn vai trò; danh mục chứng từ và mốc bắt đầu chưa được xác nhận. Thanh toán và hạch toán chưa thuộc cam kết.

Cây nháp:

```text
Quản lý phiếu
├─ Tạo bảng dữ liệu
├─ Làm màn hình
├─ Viết API
├─ Dưới 20 triệu gửi trưởng bộ phận
├─ Các phiếu còn lại gửi giám đốc
├─ Phiếu gấp gửi ngay, chứng từ bổ sung sau
├─ Báo cáo lấy số dòng giao chia tổng phiếu nhận
└─ Thanh toán ngân hàng luôn trong đợt đầu
```

Nhóm nói: “Mỗi nhánh là một chức năng độc lập, cứ hoàn thành từng nhánh là có thể đưa vào dùng.”

Hãy thực hiện:

1. Chỉ ra các vấn đề về mức phân rã, giá trị, quy tắc, phạm vi và đo lường.
2. Đề xuất cây theo khả năng/chức năng có tên rõ; đánh dấu phần chưa được xác nhận.
3. Với ít nhất bốn phần, ghi người dùng kết quả, đầu vào, đầu ra, giá trị và phụ thuộc.
4. Nêu hai ca kiểm tra từng phần và ba ca xuyên chuỗi.
5. Đề xuất một lát thực hiện nhỏ có ích hoặc một mục khám phá cần làm trước; nêu giới hạn sử dụng.
6. Viết điều kiện để gọi một phần đủ rõ cho phát triển/kiểm thử, tránh coi cây chức năng là đặc tả hoàn chỉnh.

### Tự đối chiếu: phát hiện

Cây trộn tầng kỹ thuật với hành vi nghiệp vụ, chưa chỉ ra người nhận giá trị. Hai nhánh tiền thiếu điều kiện số nguyên dương và đủ chứng từ; “còn lại” quá rộng. Nhánh gấp trái quy tắc. Báo cáo trộn đơn vị dòng giao với tổng phiếu nhận và chưa xác định giao đầu. Thanh toán bị tự đưa vào đợt không có quyết định.

Các phần còn phụ thuộc vào nhau và nguồn chung. Hoàn thành riêng API hoặc màn hình chưa chứng minh luồng giữ điều kiện; hoàn thành bộ chọn cấp không đủ nếu phiếu thiếu hồ sơ vẫn đến bộ chọn.

### Tự đối chiếu: một phương án cấu trúc

Có thể dùng ba nhóm: tiếp nhận/phản hồi điều kiện; xác định/giao thẩm quyền; theo dõi/đối soát. Bên trong tách các phần ở cây phần 3, nhưng đánh dấu danh mục, nguồn vai trò, mốc bắt đầu và ngoại lệ chưa có quyết định. Phần thanh toán được ghi nhận như đề nghị hoặc giao tiếp cần đánh giá riêng theo phạm vi.

Với bốn phần, một bảng chấp nhận được là:

| Phần | Bên dùng và giá trị | Đầu vào → đầu ra | Phụ thuộc |
|---|---|---|---|
| Kiểm tra tiền | Người đề nghị biết điều kiện chưa đạt | Dữ kiện tiền → hợp lệ/không hợp lệ, chưa chuyển khi sai | Giao tiếp và phản hồi cần làm rõ |
| Phản hồi thiếu chứng từ | Người đề nghị biết việc cần bổ sung | Tiền hợp lệ, dữ kiện hồ sơ → trả lại trước chọn cấp | Danh mục và vai trò kiểm tra |
| Xác định cấp | Bước giao có cấp chuẩn | Tiền hợp lệ, hồ sơ đủ → trưởng bộ phận hoặc giám đốc | Kết quả kiểm tra liên hệ đúng phiếu/dữ kiện |
| Theo dõi | Chủ quy trình kiểm tra chờ/sai cấp | Mã, điều kiện, cấp thực tế và sự kiện → chỉ số cùng giới hạn | Nguồn giao đầu/bắt đầu, công thức và chất lượng dữ liệu |

Nếu thêm giao người cụ thể, phải có mô tả riêng về nguồn và hiệu lực. Không dùng “cấp đã biết” để che câu hỏi ai nhận việc.

### Tự đối chiếu: kiểm chứng và lát thực hiện

Kiểm tra từng phần có thể là tiền 20.000.000,5 không vượt điều kiện; bộ phân cấp nhận 20.000.000 đồng đã xác nhận đủ điều kiện thì trả giám đốc. Kiểm tra xuyên chuỗi có thể là 0 đồng không được đến chọn cấp; 25 triệu thiếu hồ sơ bị trả lại; 19.999.999 đồng đủ hồ sơ được chọn trưởng bộ phận. Mỗi ca cần nguồn bằng chứng phù hợp, không chỉ chữ trên màn hình.

Một mục khám phá ưu tiên có thể là thống nhất danh mục và cách xác nhận đủ chứng từ, vì phần phản hồi và điều kiện chọn cấp phụ thuộc vào đó. Kết quả là nguồn chính, vai trò có quyền và các ví dụ được xác nhận; chưa tự là chức năng triển khai đã xong.

Một lát thực hiện nhỏ có thể tập trung kiểm tra số tiền và phản hồi theo giao tiếp được xác nhận. Trước khi đưa vào dùng phải xác định rõ phần sử dụng, cách nối phần tiếp theo và giới hạn; không quảng bá như đã hoàn thiện toàn bộ giao duyệt. Chọn lát khác cũng hợp lý nếu giữ quy tắc và nêu ranh giới có thẩm quyền.

Một phần đủ rõ cho phát triển/kiểm thử khi có mục đích, hành vi, đầu vào/đầu ra, quy tắc, phụ thuộc và ca trọng yếu ở mức không buộc người thực hiện tự chọn kết quả nghiệp vụ. Phần còn mở có tác động, người xử lý và quyết định mức được làm tiếp. Tên trong cây và ước lượng công sức chưa tự đáp ứng điều kiện đó.

## 12. Kiểm tra trước khi sử dụng cây phân rã

- Các phần có cùng mức ý nghĩa, hay trộn khả năng, thao tác và tác vụ kỹ thuật?
- Mỗi phần có người dùng kết quả hoặc đóng góp hỗ trợ rõ không?
- Ranh giới đầu vào/đầu ra và quan hệ với mục tiêu có đủ cụ thể không?
- Quy tắc chung, thứ tự và điều kiện tiên quyết có được giữ giữa các phần không?
- Nguồn dùng chung, phụ thuộc và trách nhiệm giao tiếp có rõ không?
- Việc chia đợt có tạo hành vi tạm trái quy tắc hoặc che nhóm chưa hỗ trợ không?
- Có kiểm tra cả từng phần và xuyên chuỗi không?
- Dữ liệu nghiệm thu/đo giá trị có bị rơi vào khoảng trống giữa hai nhóm không?
- Đề nghị mới và phần chưa biết có được đánh dấu thay vì trở thành cam kết ngầm không?

Phân rã chức năng dùng được giúp nhóm hiểu từng khả năng đóng góp vào kết quả nào và phải phối hợp với phần nào. Khi cấu trúc, giá trị và điều kiện được giữ cùng nhau, BA có thể viết kịch bản, đặc tả và chia công việc mà vẫn bảo toàn hành vi nghiệp vụ của toàn chuỗi.