# Đánh đổi khả năng tìm kiếm, thời gian truy cập và mức sử dụng

Giữ nhiều logs chưa chắc giúp điều tra nhanh nếu người dùng không biết dữ liệu nằm ở đâu hoặc phải chờ một quy trình phục hồi chưa được kiểm chứng. Giảm lượng dữ liệu cũng chưa chắc tối ưu nếu những bản ghi bị bỏ là bằng chứng duy nhất của một sự cố quan trọng.

Thiết kế lưu giữ trong Datadog cần cân bằng ba mặt: có thể đặt những câu hỏi nào trên dữ liệu, mất bao lâu để có câu trả lời và tiêu thụ những tài nguyên/dịch vụ nào trong toàn vòng đời. Quyết định nên dựa trên workload điều tra cùng yêu cầu vận hành, không chỉ số ngày retention hoặc số bản ghi.

Bài học đưa ra một khung đánh giá để chọn tập dữ liệu, lớp truy vấn và đường tìm lại có mục đích.

## 1. Ba trục của quyết định

| Trục | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| Khả năng tìm kiếm | Có thể tìm/filter/group/tính điều gì và trên tập nào? | Tìm một request, so route, đọc stack trace, phân tích duration |
| Thời gian truy cập | Từ lúc cần bằng chứng tới lúc dùng được mất bao lâu? | Query trực tiếp hay phải phục hồi rồi mới query |
| Mức sử dụng | Dữ liệu và công việc đi qua những chặng nào? | Ingestion, lưu, query, compute, archive, khôi phục và công vận hành |

Ba trục liên quan nhưng không có một quy tắc đơn giản “giữ nhiều luôn tốt hơn” hoặc “chậm hơn luôn rẻ hơn”. Một thay đổi như bỏ thu trùng hoặc chuẩn hóa schema có thể cải thiện nhiều mặt cùng lúc.

Điều quan trọng là chứng minh phương án đáp ứng nhu cầu thật.

## 2. Khả năng tìm kiếm gồm những lớp nào?

### 2.1. Dữ liệu có tồn tại không?

Nếu log bị loại trước khi vào mọi lớp cần dùng, không có query nào tạo lại nó. Một metric tổng hợp cũng không khôi phục nguyên message hoặc stack trace của từng request.

Bắt đầu bằng danh mục nguồn, đường gửi và các bộ lọc/lấy mẫu.

### 2.2. Dữ liệu có truy cập được không?

Một object archive có thể còn nhưng quyền đọc hoặc cơ chế giải mã không còn phù hợp. Một historical view có thể hết thời gian khả dụng. Một dataset có thể nằm ngoài phạm vi người trực.

“Tồn tại” và “dùng được khi cần” là hai điều kiện khác nhau.

### 2.3. Dữ liệu có thể truy vấn theo cách cần không?

Một tập log có thể đọc raw nhưng thiếu field đã parse để filter/group hiệu quả. Một lớp dữ liệu có thể hỗ trợ một số thao tác mà đối tượng monitor hoặc quy trình khác chưa dùng được theo yêu cầu.

Cần xác nhận các query/tính năng thực tế trên đúng dataset và tài khoản.

### 2.4. Dữ liệu có đủ đại diện và bối cảnh không?

Một tập chỉ giữ lỗi có thể giúp đọc lỗi nhưng thiếu mẫu số traffic. Một tập ưu tiên request chậm có thể không đại diện latency toàn hệ thống.

Một request có thể cần log bắt đầu, retry, kết quả cuối hoặc trace liên quan để được giải thích. Không chỉ hỏi “còn log error không?” mà còn hỏi có đủ bối cảnh cho quyết định không.

## 3. Thời gian truy cập khác thời gian query

Có thể mô tả thời gian để có bằng chứng ban đầu:

```text
Thời gian có bằng chứng ≈
  xác định nơi dữ liệu nằm
  + chờ dữ liệu sẵn sàng hoặc phục hồi
  + chạy và lặp query cần thiết
  + nối ngữ cảnh để hiểu kết quả
```

Đây là mô hình vận hành, không phải cam kết thời gian của Datadog.

### 3.1. Dữ liệu query trực tiếp

Người dùng vẫn cần chọn đúng dataset, filter và cửa sổ. Query đơn giản nhanh không có nghĩa cả cuộc điều tra nhanh nếu schema không rõ hoặc tên service đã đổi.

### 3.2. Dữ liệu phải phục hồi

Có thể cần chọn archive, quyền, phạm vi và công việc rehydration/historical view theo khả năng hỗ trợ. Thời gian chờ này khác thời gian query sau khi view sẵn sàng.

Đừng chỉ đo lượt query cuối rồi gọi đó là toàn thời gian truy cập archive.

### 3.3. Lúc sự cố có thể có nhiều người cùng đọc

Một workload bình thường truy vấn thưa có thể tạo đợt query đồng thời khi có sự cố. Kiểm tra điều kiện đó nếu đây là cách dữ liệu được dùng để phản ứng.

### 3.4. Dữ liệu đến muộn là một chặng khác

Buffer hoặc forwarder chậm có thể làm log chưa xuất hiện dù lớp lưu đã sẵn sàng. Retention/query không sửa được nguồn chưa gửi.

Giữ rõ event time, intake time và thời điểm dữ liệu có thể sử dụng để không đặt sai kỳ vọng.

## 4. Mức sử dụng cần nhìn trên toàn tuyến

```mermaid
flowchart LR
    S[Nguồn phát logs] --> C[Thu thập và chuyển tiếp]
    C --> I[Tiếp nhận và xử lý]
    I --> Q[Lớp lưu/query được chọn]
    I --> A[Archive nếu được cấu hình]
    Q --> U[Hoạt động truy vấn và phân tích]
    A --> R[Đọc/phục hồi khi cần]
    R --> U
```

Những đại lượng có thể cần theo dõi:

| Chặng | Ví dụ đại lượng |
| --- | --- |
| Nguồn/collector | CPU, RAM, I/O, lượng log, buffer và retry |
| Mạng/chuyển tiếp | Lượng dữ liệu, function/job/stream liên quan |
| Intake/xử lý | Bản ghi hoặc byte theo định nghĩa sản phẩm |
| Lưu/query | Tập được giữ, retention và khả năng truy vấn |
| Query/compute | Tần suất, cửa sổ, đồng thời và công việc tính |
| Archive | Dung lượng, lifecycle, truy cập và công việc phục hồi |
| Vận hành | Cấu hình, quyền, kiểm tra, xử lý lỗi và duy trì tài liệu |

Các mục có thể được ghi nhận theo những cách khác nhau trong dịch vụ. Không dùng bảng này như một công thức hóa đơn cố định.

## 5. Chọn chính sách theo tình huống điều tra

### 5.1. Phản ứng nhanh với lỗi production

Cần logs mới có thể dùng trong thời gian phù hợp, đủ ngữ cảnh để đọc kết quả/retry và liên hệ với metrics/traces khi dữ liệu đó có sẵn.

Một phương án phải được kiểm tra với những đối tượng cảnh báo hoặc dashboard đang dùng, không chỉ việc tìm một message.

### 5.2. Tìm một request cũ theo yêu cầu

Có thể chấp nhận quy trình truy cập khác nếu thời gian và dữ liệu đáp ứng yêu cầu. Cần ID/metadata để thu hẹp, quyền đọc lịch sử và đường tìm lại đã thử.

### 5.3. Công việc nền có chu kỳ dài

Một lỗi có thể chỉ được phát hiện sau một chu kỳ xử lý hoặc báo cáo. Nếu giữ dữ liệu ngắn hơn thời gian phát hiện thông thường, bằng chứng có thể biến mất trước khi ai biết cần tìm.

Retention cần liên hệ với thời gian phát hiện, không chỉ thời gian diễn ra tác vụ.

### 5.4. Debug phát triển

Có thể cần chi tiết cao trong một phạm vi và thời gian ngắn. Sau khi mục đích kết thúc, xem lại việc tiếp tục thu/giữ thay vì để cấu hình chi tiết tăng dữ liệu mãi.

### 5.5. Dữ liệu nền tảng dùng chung

Một thay đổi ở node, mạng hoặc dịch vụ chung có thể cần đối chiếu nhiều service. Chỉ giữ logs từng ứng dụng riêng có thể thiếu mốc vận hành quan trọng.

Chọn lớp cùng thời gian giữ cho bối cảnh đó theo yêu cầu điều tra, không gán mọi nguồn cùng một chính sách chỉ vì dễ cấu hình.

## 6. Ghi yêu cầu trước khi chọn lớp dữ liệu

Một bảng yêu cầu có thể gồm:

| Tình huống | Dữ liệu cần | Thời gian có bằng chứng chấp nhận được | Query/tính năng bắt buộc |
| --- | --- | --- | --- |
| Sự cố checkout mới | Lỗi và bối cảnh request gần hiện tại | Do quy trình trực xác định | Query chi tiết, liên kết và cảnh báo tương ứng |
| Truy vết request cũ | Bản ghi cùng ngữ cảnh lịch sử | Theo yêu cầu công việc | Tìm ID và đọc đúng thời gian/source |
| Phân tích xu hướng lỗi | Tập có định nghĩa và tính đại diện rõ | Theo lịch phân tích | Group/count/measure phù hợp |
| Debug một phiên thử | Dữ liệu tổng hợp hoặc được phép | Trong lượt thử | Nhìn dữ liệu mới và kiểm tra schema |

Không dùng một số thời gian giả định của sản phẩm thay cho yêu cầu. Sau khi có yêu cầu, đo các phương án thật.

### Điều kiện bắt buộc và mục tiêu tối ưu

Điều kiện bắt buộc gồm dữ liệu còn, quyền đúng và tính năng cần dùng được hỗ trợ. Mục tiêu tối ưu có thể là giảm sử dụng hoặc công vận hành khi các điều kiện đó đã đạt.

Một phương án không đáp ứng khả năng cảnh báo bắt buộc chưa thể được coi là đạt chỉ vì lưu được lâu hơn.

## 7. Mô hình khối lượng minh họa

Giả sử một nguồn tạo 100 GB/ngày theo một đơn vị đo đã chọn. Nếu giữ toàn bộ trong một lớp bảy ngày, quy mô đơn giản trước các yếu tố khác là:

```text
100 × 7 = 700 GB dữ liệu được giữ ở trạng thái ổn định theo mô hình
```

Có thể hiểu gần đúng là 700 GB dữ liệu theo cùng cơ sở đo cho bảy ngày đều tải. Đây chưa phải dung lượng vật lý hay số tiền thực tế vì có xử lý, nén, cấu trúc lưu và định nghĩa sử dụng.

Nếu chỉ một tập 10% cần lớp truy cập thường xuyên theo thiết kế, phần đó có quy mô mô hình:

```text
100 × 10% × 7 = 70 GB theo cùng cơ sở đo
```

Phần còn lại không tự biến mất khỏi tổng sử dụng nếu vẫn được intake, giữ ở lớp khác hoặc archive. Còn phải tính những chặng và hoạt động liên quan.

### Những điều mô hình chưa nói

- Dữ liệu 10% có đủ cho phản ứng sự cố không?
- Truy cập phần còn lại mất bao lâu?
- Query/compute hoặc phục hồi dùng bao nhiêu?
- Filter có chọn đúng và ổn định không?
- Hai phần có bị gửi trùng không?
- Tỷ lệ khối lượng có đúng trong ngày sự cố không?

Mô hình giúp đặt câu hỏi, không tự chọn phương án tối ưu.

## 8. Các lựa chọn có tác động khác nhau

| Quyết định | Lợi ích có thể có | Điều có thể mất hoặc cần kiểm tra |
| --- | --- | --- |
| Giảm log lặp từ nguồn | Giảm overhead, nhiễu và lượng dữ liệu | Cần giữ bằng chứng của các tình huống quan trọng |
| Chỉ giữ một số trường | Nhỏ và dễ đọc hơn | Có thể thiếu định danh hoặc bối cảnh cần về sau |
| Lọc trước intake | Giảm dữ liệu từ chặng đó trở đi | Không có dữ liệu cho xử lý downstream qua tuyến đó |
| Giảm tập tìm kiếm thường xuyên | Giảm phạm vi lưu/query tương ứng | Phải biết tìm dữ liệu còn lại ở đâu |
| Dùng lớp query khác như Flex khi phù hợp | Mô hình lưu/query khác theo workload | Tính năng, hiệu năng và sử dụng query cần kiểm chứng |
| Archive và phục hồi theo nhu cầu | Có đường dữ liệu lịch sử theo thiết kế | Quyền, lifecycle và thời gian phục hồi |
| Metric hóa một số thông tin | Dễ theo dõi xu hướng/cảnh báo phù hợp | Không giữ nguyên logs chi tiết của từng sự kiện |

Các lựa chọn có thể kết hợp, nhưng mỗi lớp phải có mục đích và chủ sở hữu.

## 9. Error-only và sampling: giảm lượng không đồng nghĩa giữ cùng khả năng

### 9.1. Error-only

Giữ mọi log error có thể hữu ích nhưng còn phụ thuộc việc phân loại mức độ đúng. Một kết quả retry thành công hoặc sự kiện cấu hình có thể nằm ở INFO.

Nếu cuộc điều tra cần bối cảnh trước/sau, error-only có thể chưa đủ. Thiết kế thêm những loại sự kiện cần giữ hoặc một phương pháp lấy bối cảnh khác được hỗ trợ.

### 9.2. Sampling

Một tập mẫu có thể giúp đọc trường hợp đại diện nếu cách chọn phù hợp. Nó không tự bảo đảm giữ một lỗi hiếm hoặc đủ chính xác để tính mọi tỷ lệ.

Nếu ưu tiên giữ lỗi/chậm, tập chi tiết còn lại có thể bị lệch khi mô tả toàn traffic. Metrics từ nguồn phù hợp có thể giúp đo quy mô, nhưng cần hiểu điểm tạo và tập đầu vào của chúng.

### 9.3. Không đảo ngược mất thông tin

Nếu một field đã bị bỏ hoặc một bản ghi không được giữ ở mọi nguồn, query sau đó không tự khôi phục. Một p95 không tạo lại stack trace; một error count không tạo lại request cụ thể.

Nêu rõ câu hỏi nào được giữ khả năng trả lời và câu hỏi nào chấp nhận không có bằng chứng chi tiết.

## 10. Kiểm tra thời gian truy cập bằng tình huống thật

Một phép thử cần đo từ lúc người điều tra bắt đầu, không chỉ thời gian chạy query cuối.

### Kịch bản A: lỗi mới

Tạo dữ liệu tổng hợp, xác nhận log tới, query đúng phạm vi và đọc được bối cảnh cần thiết. Nếu quy trình có monitor/thông báo, kiểm tra các phần đó theo cách được phép.

### Kịch bản B: request lịch sử

Chọn một fixture đã được giữ theo thiết kế. Người dùng có quyền phù hợp phải tìm được nơi lưu, chọn thời gian và lấy được bản ghi trong mức đáp ứng yêu cầu.

### Kịch bản C: chưa biết request ID

Bắt đầu từ service và một mốc sự cố, dùng group/measure hoặc message để thu hẹp. Query rộng kiểu này khác tìm chính xác một ID đã biết.

### Kịch bản D: nhiều người cùng điều tra

Thử hoặc đánh giá công suất theo mức đồng thời đại diện. Ghi lỗi, thời gian chờ và cấu hình tài nguyên liên quan, không chỉ thời gian trung bình của một lượt dễ.

### Kịch bản E: quyền hoặc archive lỗi

Trong phạm vi lab/design được phép, xác định cách phát hiện và người xử lý. Một đường phục hồi chỉ dùng được bởi một tài khoản đặc biệt không sẵn có trong ca trực có thể chưa đáp ứng quy trình.

## 11. So sánh các phương án bằng bằng chứng

Có thể lập bảng:

| Tiêu chí | Yêu cầu | Bằng chứng đo được | Kết quả |
| --- | --- | --- | --- |
| Dữ liệu đúng phạm vi | Theo hợp đồng service/env/sự kiện | Fixture và tập query | Đạt/chưa đạt/chưa biết |
| Tìm chi tiết mới | Theo quy trình trực | Query cùng thời gian và quyền | Đạt/chưa đạt/chưa biết |
| Tìm lịch sử | Theo tình huống định nghĩa | Đọc trực tiếp hoặc thử phục hồi | Đạt/chưa đạt/chưa biết |
| Tính năng bắt buộc | Monitor/dashboard/phân tích cụ thể | Kiểm tra trên đúng dataset | Đạt/chưa đạt/chưa biết |
| Độ trễ | Mức chấp nhận của tổ chức | Từ lúc cần tới lúc có bằng chứng | Đạt/chưa đạt/chưa biết |
| Mức sử dụng | Theo giả định và dữ liệu tài khoản | Khối lượng, query, lưu và vận hành | Ghi số đo cùng đơn vị |

Đánh dấu “chưa biết” khi chưa thử tốt hơn việc coi một cấu hình tồn tại là bằng chứng khả năng.

## 12. Metadata và schema giúp giảm thời gian điều tra

Giữ dữ liệu có cấu trúc đúng có thể làm việc tìm kiếm hiệu quả hơn mà không nhất thiết giữ mọi message chi tiết.

Các phần thường có giá trị:

- Service/env/version khi đúng nguồn.
- Timestamp có timezone/đơn vị rõ.
- Event name và outcome theo hợp đồng.
- Route chuẩn hóa, nhóm lỗi và dependency.
- Định danh tương quan được phép dùng.
- Host/container/resource đúng vòng đời khi phù hợp.

Một trường có giá trị cao nên được chọn có chủ đích. Không chuyển mọi ID thành metric tag hoặc mọi nội dung tự do thành một chiều phân nhóm chỉ vì muốn “dễ tìm”.

Dữ liệu nhạy cảm không cần thiết cần được giảm tại ranh giới phù hợp. Giữ lâu hơn không tự làm mục đích thu thập rõ hơn.

## 13. Retention phải bao phủ thời gian phát hiện

Một lỗi được phát hiện sau khi chạy tác vụ tuần có thể cần dữ liệu cũ hơn một cuộc điều tra theo phút. Chọn retention dựa trên:

- Khi sự kiện xảy ra.
- Khi có thể phát hiện vấn đề.
- Khi nhóm có thể bắt đầu điều tra.
- Thời gian cần để đối chiếu hoặc tái hiện.
- Khoảng dữ liệu ở các tín hiệu khác còn khả dụng.

Nếu trace đã hết nhưng logs còn, kết luận phải dựa trên bằng chứng còn có. Nếu chỉ metrics dài hạn còn ở mức tổng hợp, không nên kỳ vọng chúng giữ chi tiết từng request.

Archive có thể bổ sung đường lịch sử, nhưng cần thử đọc lại và tính thời gian truy cập vào yêu cầu.

## 14. Quản lý chuyển đổi chính sách

Khi thay tập index, lớp query hoặc archive:

1. Ghi chính sách nguồn và các đối tượng phụ thuộc.
2. Xác định phần dữ liệu mới được đổi từ thời điểm nào.
3. Kiểm tra lịch sử cũ còn ở đâu.
4. Thử một phạm vi nhỏ với fixture đại diện.
5. Đối chiếu dữ liệu, query/tính năng và thời gian truy cập.
6. Theo dõi khối lượng và sử dụng thực tế.
7. Cập nhật hướng dẫn cho người trực.
8. Giữ kế hoạch khôi phục theo khả năng sản phẩm.

Thay routing/retention không nên được mặc định là tự viết lại hoặc di chuyển mọi logs lịch sử. Việc đó nếu được hỗ trợ cần quy trình riêng.

Nếu chạy chồng tuyến để so sánh, tránh coi bản sao là traffic mới và có tiêu chí kết thúc rõ.

## 15. Xem lại sau sự cố và thay đổi workload

Các câu hỏi có giá trị sau một cuộc điều tra:

- Dữ liệu nào thực sự giúp ra quyết định?
- Mất bao lâu để tìm đúng nơi và đúng phạm vi?
- Bản ghi/field nào thiếu làm chậm kết luận?
- Tập dữ liệu nào được giữ nhưng không dùng?
- Query nào trở nên thường xuyên hơn dự kiến?
- Có quyền hoặc đường khôi phục nào chỉ tồn tại trên giấy?
- Chi phí/khối lượng tăng do traffic, schema hay thu trùng?

Dùng câu trả lời để sửa chính sách. Không giữ nguyên mãi một lựa chọn được thiết kế cho giai đoạn hệ thống nhỏ hơn.

## 16. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Chỉ so số ngày lưu | Bỏ qua tính năng và thời gian dùng được | Lập tình huống điều tra cùng điều kiện đáp ứng |
| Chỉ so giá lưu | Thiếu query/compute/phục hồi/vận hành | Nhìn toàn vòng đời với đơn vị đúng |
| Có object archive được coi là dùng được ngay | Thiếu quyền hoặc quy trình đọc | Thử đường phục hồi nhỏ |
| Error-only được coi là đủ mọi bối cảnh | Không hiểu retry/kết quả cuối | Thiết kế tập sự kiện có mục đích |
| Sampling được coi là vẫn giữ mọi lỗi hiếm | Mất bằng chứng quan trọng | Hiểu cơ chế chọn và yêu cầu phát hiện |
| Giảm index được coi là giảm mọi ingestion | Kỳ vọng mức sử dụng sai | Xác định điểm tác động của rule |
| Metric tổng hợp được coi là bản thay thế logs raw | Không thể dựng lại tình huống | Giữ đúng vai trò từng loại tín hiệu |
| Query nhanh được coi là điều tra nhanh | Bỏ qua tìm nguồn, quyền và chờ phục hồi | Đo từ nhu cầu tới bằng chứng |
| Chuyển lớp mà không ghi lịch sử | Người dùng nghĩ dữ liệu mất | Bản đồ thời gian/dataset rõ |

## 17. Bài thực hành thiết kế đánh đổi

Chọn hai nhóm logs có cách sử dụng khác nhau:

1. Viết các câu hỏi điều tra cùng thời gian phản ứng cần thiết.
2. Xác định dữ liệu/field nào bắt buộc và dữ liệu nào chưa có người dùng.
3. Vẽ toàn đường thu, query và lịch sử/khôi phục nếu có.
4. Ghi tập đầu vào, filter, sampling cùng mức bao phủ.
5. Ước lượng khối lượng bằng đơn vị rõ, không gọi đó là hóa đơn.
6. Chọn các phương án lớp dữ liệu có trong tài khoản.
7. Kiểm tra tính năng, quyền và thời gian có bằng chứng bằng fixture.
8. Đối chiếu sử dụng thực tế với giả định.
9. Ghi những câu hỏi phương án không còn trả lời được.
10. Chọn chính sách có bằng chứng đạt yêu cầu và đặt điều kiện xem lại.

Bài học hoàn tất khi người học giải thích được mình giữ khả năng nào, chấp nhận chờ ở đâu và tiêu thụ những tài nguyên nào để có bằng chứng. Thiết kế lưu giữ logs trong Datadog có giá trị khi phục vụ đúng quyết định vận hành, với giới hạn tìm kiếm và truy cập được hiểu rõ.