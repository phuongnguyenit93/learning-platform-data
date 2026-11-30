# Phân biệt Live Tail và Log Explorer

Khi vừa nối một nguồn logs vào Datadog, câu hỏi đầu tiên thường là: “Có bản ghi mới đang tới không?” Khi điều tra sự cố, câu hỏi lại là: “Trong khoảng xảy ra lỗi đã có những bản ghi nào và chúng cho biết điều gì?” Live Tail và Log Explorer phục vụ hai nhu cầu có liên quan nhưng khác nhau.

Live Tail giúp quan sát luồng logs mới đến theo khả năng và phạm vi truy cập của tính năng. Log Explorer dùng để tìm, lọc và phân tích dữ liệu có thể truy vấn theo cấu hình dataset, lập chỉ mục, lưu giữ và sản phẩm đang sử dụng.

Một log thấy trong Live Tail chưa tự bảo đảm sẽ tìm lại được trong Explorer sau đó. Một log không thấy ở Live Tail cũng chưa đủ chứng minh nguồn không phát dữ liệu. Hiểu tập dữ liệu cùng thời gian của mỗi góc nhìn giúp chẩn đoán đúng chặng.

## 1. Hai công cụ trả lời hai câu hỏi

| Khía cạnh | Live Tail | Log Explorer |
| --- | --- | --- |
| Mục tiêu chính | Xem logs mới đến, hỗ trợ kiểm tra nguồn và chẩn đoán trực tiếp | Tìm và phân tích tập logs có thể truy vấn trong khoảng đã chọn |
| Cách quan sát | Luồng cập nhật khi có bản ghi mới phù hợp | Query trên dữ liệu và phạm vi thời gian/dataset |
| Thời gian quan tâm | Dữ liệu đang đi vào luồng quan sát | Thời gian chính thức của logs trong cửa sổ truy vấn |
| Tập dữ liệu | Không nên đồng nhất với tập logs được giữ để tìm kiếm theo indexing | Phụ thuộc nguồn dữ liệu, chính sách và quyền thực tế |
| Đếm toàn bộ traffic | Luồng hiển thị có giới hạn/lấy mẫu nên không dùng làm bộ đếm đầy đủ | Phân tích theo tập truy vấn, vẫn phải hiểu nguồn, phạm vi và giới hạn |
| Xem lại sự cố trước đó | Không phải công cụ tự phát lại toàn bộ lịch sử | Phù hợp khi dữ liệu tương ứng còn truy vấn được |

Tên giao diện và các khả năng phân tích chi tiết có thể thay đổi theo tài khoản. Các nguyên tắc về tập dữ liệu và bằng chứng cần giữ rõ.

## 2. Đặt Live Tail và Explorer trên đường dữ liệu

```mermaid
flowchart LR
    S[Ứng dụng và nguồn logs] --> C[Agent/forwarder/collector]
    C --> I[Datadog tiếp nhận và xử lý theo tuyến]
    I --> L[Live Tail: quan sát logs mới]
    I --> D[Chính sách dữ liệu và khả năng truy vấn]
    D --> E[Log Explorer]
```

Sơ đồ mô tả chức năng, không phải toàn bộ chi tiết nội bộ của mọi sản phẩm. Điều quan trọng là Live Tail và Explorer không nên được coi là hai cách hiển thị chắc chắn cùng một tập bản ghi.

### 2.1. Live Tail không đọc trực tiếp file ứng dụng

Nếu Agent chưa đọc file hoặc forwarder chưa gửi được, Live Tail không thể cho thấy bản ghi đó chỉ vì file đã có dữ liệu tại nguồn.

Thấy một log ở Live Tail là bằng chứng rằng bản ghi đã đi đến giai đoạn mà tính năng có thể hiển thị trong phạm vi đó. Nó giúp thu hẹp điều tra về những chặng phía trước.

### 2.2. Live Tail không tự tạo khả năng tìm lại

Luồng logs mới có thể bao gồm dữ liệu không được giữ trong tập tìm kiếm thông thường theo các chính sách indexing/exclusion liên quan. Cần kiểm tra chính sách dữ liệu trước khi kỳ vọng tìm lại.

Đóng hoặc dừng xem Live Tail không tự dừng ingestion của Agent/forwarder. Luồng thu dữ liệu và phiên quan sát giao diện là hai việc riêng.

## 3. Dùng Live Tail để kiểm tra điều gì?

### 3.1. Nguồn mới có đang gửi?

Mở Live Tail với phạm vi đủ rõ, tạo một bản ghi tổng hợp mới rồi kiểm tra nó có xuất hiện. Đây là cách kiểm tra đầu cuối tốt hơn nhìn tiến trình Agent đang chạy.

Nếu xuất hiện, tiếp tục kiểm tra service, source, env và nội dung đã được nhận diện. Dữ liệu đến nhưng mang service sai vẫn là lỗi chất lượng cần sửa.

### 3.2. Một thay đổi có tác động đến log mới không?

Sau khi đổi schema hoặc pipeline, tạo một sự kiện mới để xem kết quả. Tránh dùng một log cũ đã được xử lý theo cấu hình trước rồi kết luận thay đổi chưa có tác dụng.

Cần biết những bước xử lý nào nằm trước góc nhìn đang quan sát. Không coi Live Tail là ảnh của mọi trạng thái thô trước mọi pipeline.

### 3.3. Lỗi có đang lặp trong một tình huống trực tiếp?

Live Tail có thể giúp đọc ngữ cảnh khi thực hiện một thao tác thử hoặc theo dõi một khoảng ngắn. Dùng bộ lọc service/env và định danh chi tiết phù hợp để giảm nhiễu.

Với logs nhiều, một luồng cuộn nhanh có thể làm người xem bỏ sót. Chuyển sang query và phân tích phù hợp khi cần đánh giá quy mô hoặc lịch sử.

## 4. Giới hạn khi đọc Live Tail

### 4.1. Giới hạn hiển thị và sampling

Ở lưu lượng cao hoặc theo cơ chế của tính năng, luồng hiển thị có thể bị giới hạn hoặc lấy mẫu. Không đếm số dòng nhìn thấy bằng mắt để gọi là tổng logs hay tổng request.

Một log không xuất hiện trong phiên xem có thể liên quan đến giới hạn đó, bộ lọc, thời điểm mở luồng, quyền hoặc đường dữ liệu. Cần kết hợp bằng chứng khác.

### 4.2. Mở sau khi sự kiện xảy ra

Live Tail phục vụ luồng mới. Không nên kỳ vọng nó tự lấy lại mọi log đã tới trước khi người dùng bắt đầu xem hoặc sau một lần đóng phiên.

Các khả năng pause/buffer giao diện nếu có cũng không thay cho kho lịch sử. Để tìm lại, dùng dữ liệu có thể truy vấn theo cấu hình thực tế.

### 4.3. Không phải phép đo tốc độ lỗi đầy đủ

Số dòng error trong Live Tail có thể không đại diện toàn bộ vì:

- Có sampling hoặc giới hạn hiển thị.
- Một request tạo nhiều dòng.
- Bộ lọc chỉ giữ một phần service/nguồn.
- Lỗi được ghi ở các mức độ khác nhau.
- Dữ liệu có thể đến theo batch.

Dùng metric hoặc phân tích trên tập dữ liệu có hợp đồng phù hợp để đánh giá tỷ lệ. Live Tail bổ sung ngữ cảnh trực tiếp, không tự tạo mẫu số đáng tin cho mọi công thức.

## 5. Dùng Log Explorer để kiểm tra điều gì?

### 5.1. Tìm sự kiện trong một khoảng cụ thể

Chọn thời gian, dataset/index hoặc phạm vi được cung cấp, rồi lọc service, môi trường và thuộc tính liên quan.

Ví dụ với ngữ cảnh đã nhận diện:

```text
service:checkout-api env:prod
```

Với một thuộc tính tùy chỉnh đã parse:

```text
service:checkout-api env:prod @event_name:request_completed
```

Cú pháp dựa vào kiểu field thực tế. Không có kết quả có thể do field chưa parse hoặc tên khác, không chỉ do không có log.

### 5.2. Phân tích và so sánh

Theo khả năng tài khoản, Explorer có thể cung cấp các góc nhìn tìm kiếm, phân nhóm, thống kê hoặc liên hệ dữ liệu. Khi dùng, cần biết tập dữ liệu nào đang được phân tích và những giới hạn nào áp dụng.

Một danh sách chỉ hiển thị một số dòng không tự bằng tổng số bản ghi của query. Nếu cần count hoặc xu hướng, dùng phép phân tích được hỗ trợ và hiểu kết quả, thay vì đếm dòng đang tải trên màn hình.

### 5.3. Điều tra lịch sử

Explorer phù hợp để dựng lại tình huống đã xảy ra khi dữ liệu còn khả dụng. Giữ cửa sổ, timezone, filter và phạm vi dữ liệu trong ghi chép để người khác có thể tái hiện.

Nếu dữ liệu không còn trong tập truy vấn hiện tại nhưng đã được lưu ở cơ chế archive/khôi phục hỗ trợ, dùng quy trình tương ứng. Live Tail không tự gọi lại lịch sử đó.

## 6. Logs thấy trong Live Tail nhưng không thấy trong Explorer

Đây là một triệu chứng cần phân loại, không phải mâu thuẫn tự động.

| Khả năng | Cần kiểm tra |
| --- | --- |
| Chính sách dữ liệu khác | Log có thuộc tập được lập chỉ mục/lưu giữ/tìm kiếm đang chọn không? |
| Cửa sổ thời gian sai | Timestamp chính thức của log nằm ở đâu? |
| Filter khác | Service/env/source và query có tương đương không? |
| Phạm vi dataset/index khác | Explorer đang truy vấn phần dữ liệu nào? |
| Quyền khác hoặc giới hạn truy cập | Danh tính hiện tại có thấy tập dữ liệu đó không? |
| Dữ liệu chưa sẵn sàng cho query | Có độ trễ ở chặng sau khi quan sát luồng không? |
| Trường thay đổi sau xử lý hoặc khác dạng | Đang tìm thuộc tính hay message/tag nào? |

### 6.1. Không vội sửa Agent

Nếu chính bản ghi đã xuất hiện trong Live Tail, đường trước đó có bằng chứng đã chuyển được nó tới nền tảng theo góc nhìn này. Tập trung kiểm tra thời gian, phạm vi truy vấn và chính sách phía sau trước khi cài lại Agent.

Điều đó không có nghĩa mọi bản ghi của nguồn đều đã được gửi đầy đủ. Một sự kiện thành công chỉ chứng minh đường cho trường hợp đã quan sát.

### 6.2. Không dùng việc xuất hiện để kết luận đã có lưu giữ lịch sử

Một live stream hữu ích cho chẩn đoán không tự cam kết dữ liệu sẽ được tìm lại trong mọi cửa sổ. Yêu cầu điều tra lịch sử cần chính sách dữ liệu riêng.

## 7. Logs thấy trong Explorer nhưng không thấy trong Live Tail

Các khả năng gồm:

- Log đã đến trước khi mở phiên Live Tail.
- Bộ lọc hai nơi không giống nhau.
- Luồng đang có giới hạn/lấy mẫu hiển thị.
- Người dùng chưa chọn đúng phạm vi hoặc quyền của tính năng.
- Bản ghi lịch sử không phải log mới đang đi vào luồng.

Nếu Explorer có dữ liệu mới đúng nguồn, điều đó giúp chứng minh đường dữ liệu hoạt động tới khả năng query. Không nên coi Live Tail không thấy là bằng chứng chắc chắn ingestion đang hỏng.

Muốn kiểm tra lại, tạo một bản ghi tổng hợp mới trong lúc Live Tail đã sẵn sàng và ghi rõ thời gian.

## 8. Thời gian sự kiện khác thời gian đến

Giả sử:

```text
10:00  Ứng dụng phát sinh sự kiện
10:04  Forwarder gửi sau thời gian chờ
10:04  Người vận hành thấy trong luồng mới
```

Nếu timestamp chính thức phản ánh sự kiện lúc 10:00, Explorer cần cửa sổ chứa 10:00. Không nhất thiết tìm ở một cửa sổ quá hẹp quanh 10:04 sẽ thấy.

### 8.1. Date Remapper và pipeline ảnh hưởng tìm kiếm

Nguồn có thể có nhiều timestamp. Nếu pipeline chọn sai hoặc nhầm giây/mili giây, log có thể nằm ngoài khoảng kỳ vọng.

Kiểm tra thời gian chính thức, không chỉ field nguồn đẹp trong JSON. Múi giờ giao diện cũng cần được phân biệt với một thời điểm thực sự bị diễn giải sai.

### 8.2. Batch đến cùng lúc không có nghĩa sự kiện đồng thời

Nhiều logs có thể được chuyển thành một batch sau backlog. Luồng nhìn dồn dập phản ánh nhịp nhận, không tự phản ánh nhịp xảy ra tại ứng dụng.

Dùng timestamp và ngữ cảnh nguồn để dựng lại trình tự, đồng thời hiểu đồng hồ có thể lệch và thứ tự chuyển không luôn được giữ toàn cục.

## 9. Một lượt thử đầu cuối bằng dữ liệu tổng hợp

Giả sử có service lab đã được thu logs. Phát ba sự kiện mới với schema như:

```json
{
  "timestamp": "<THOI_DIEM_HIEN_TAI_CO_TIMEZONE>",
  "service": "learning-checkout-api",
  "env": "lab",
  "event_name": "live_tail_test",
  "sequence": 1,
  "message": "Synthetic log visibility test"
}
```

Timestamp là placeholder cần được nguồn tạo hợp lệ, không gửi nguyên chuỗi. Dùng sequence 1, 2, 3 trong các bản ghi riêng. Không cần dữ liệu thật hoặc khóa ứng dụng.

### Bước 1: xác nhận nguồn

Đọc stdout/file/cloud stream tương ứng để biết bản ghi đã được tạo. Ghi mốc thời gian và số lượng kỳ vọng.

### Bước 2: mở Live Tail trước khi phát lượt thử

Chọn đúng organization và phạm vi service/env. Có thể bắt đầu bằng filter đơn giản rồi thêm sự kiện khi biết field đã parse.

```text
service:learning-checkout-api env:lab
```

Sau đó tạo các bản ghi mới. Quan sát ngữ cảnh và nội dung, không suy số dòng toàn hệ thống từ lượt xem này.

### Bước 3: kiểm tra một bản ghi cụ thể

Xác nhận service, source, env, timestamp, sequence và mức độ nếu có. Nếu nội dung JSON vẫn nằm trong message, ghi vấn đề parse riêng với việc dữ liệu đã đến.

### Bước 4: tìm trong Explorer

Chọn khoảng thời gian chứa event time của lượt thử, đúng dataset/phạm vi tìm kiếm, rồi dùng:

```text
service:learning-checkout-api env:lab @event_name:live_tail_test
```

Điều kiện thuộc tính chỉ có ý nghĩa khi field đã được nhận diện. Nếu chưa có, dùng cách tìm phù hợp với dữ liệu thực và kiểm tra pipeline.

### Bước 5: giải thích sự khác biệt nếu có

Nếu chỉ Live Tail thấy, kiểm tra indexing/lưu giữ, query, timestamp và quyền. Nếu chỉ Explorer thấy, kiểm tra thời điểm mở luồng, filter và giới hạn hiển thị.

Đừng thay nhiều cài đặt cùng lúc. Tìm ranh giới cuối cùng có bằng chứng rồi kiểm tra chặng tiếp theo.

### Bước 6: kiểm tra tính độc lập của phiên xem

Đóng Live Tail, tạo một lượt log thử mới rồi tìm trong Explorer khi dữ liệu phù hợp chính sách. Phép thử giúp phân biệt quan sát giao diện với việc nguồn tiếp tục gửi.

Không cần thay chính sách tài khoản để hoàn thành bước này nếu môi trường đã có dữ liệu lab có thể truy vấn.

## 10. Lựa chọn theo tình huống

| Tình huống | Góc nhìn phù hợp để bắt đầu | Bằng chứng bổ sung |
| --- | --- | --- |
| Vừa bật một nguồn logs | Live Tail hoặc góc kiểm tra mới đến | Nguồn tại chỗ, trạng thái collector và Explorer |
| Xem sự cố hôm qua | Explorer với đúng thời gian/dataset | Metrics, traces và mốc thay đổi |
| Kiểm tra parser mới | Mẫu thử và log mới qua tuyến | So các field trước/sau theo khả năng công cụ |
| Kiểm tra log có được giữ để điều tra | Explorer và chính sách dữ liệu | Live Tail chỉ giúp xác nhận một chặng nhận |
| Ước lượng tỷ lệ lỗi | Metric/phân tích trên tập có hợp đồng | Lưu lượng, sampling và đơn vị quan sát |
| Đọc ngữ cảnh của thao tác thử đang chạy | Live Tail có phạm vi rõ | Request/trace ID phù hợp nếu được truyền |
| Tìm lại logs hết khả dụng trong dataset hiện tại | Quy trình lịch sử/khôi phục được hỗ trợ nếu có | Chính sách lưu giữ nguồn và quyền |

## 11. Query giống nhau chưa bảo đảm tập giống nhau

Một chuỗi `service:checkout-api env:prod` có thể được dùng ở nhiều giao diện, nhưng tập dữ liệu nền, thời gian và khả năng phân tích có thể khác.

Cần ghi lại:

- Organization/site.
- Danh tính và phạm vi truy cập.
- Query cùng các bộ lọc bổ sung.
- Cửa sổ thời gian hoặc thời điểm theo dõi luồng.
- Dataset/index hoặc nguồn đang chọn nếu có.
- Thông tin sampling/giới hạn hiển thị khi được cung cấp.
- Chính sách dữ liệu liên quan.

Không mặc định mọi toán tử hoặc phép phân tích đều có ở cả hai nơi theo cùng cách. Dùng những điều kiện cơ bản đã kiểm chứng khi so sánh đầu tiên, rồi mở rộng theo khả năng giao diện.

## 12. Liên hệ với metrics và monitor từ logs

Một metric tạo từ logs có thể dùng tập đầu vào ở giai đoạn khác với dữ liệu Explorer đang tìm. Việc một log không được giữ trong tập tìm kiếm không tự chứng minh nó chưa từng đóng góp vào metric.

Ngược lại, dữ liệu bị loại trước intake không thể được Live Tail hoặc quy tắc phía sau khôi phục. Cần lập bản đồ sampling/filter theo vị trí.

Monitor có query, cửa sổ, ngưỡng và chính sách dữ liệu riêng. Thấy một dòng error trong Live Tail chưa đủ để kết luận monitor phải cảnh báo; không thấy dòng đó trong phiên xem cũng chưa đủ để kết luận cảnh báo sai.

Khi đối chiếu, kiểm tra đơn vị: một request có thể có nhiều log, và một phép count logs không tự là count request.

## 13. Quyền và chia sẻ kết quả

Cả hai góc nhìn có thể hiển thị nội dung ứng dụng hoặc metadata không dành cho mọi người. Dùng quyền thực tế của tài khoản để xác nhận phạm vi, không xem một filter đã chọn là hàng rào truy cập.

Khi chia sẻ một điều tra, lưu query, thời gian và những field cần chứng minh. Không xuất toàn bộ luồng rộng chứa nguồn ngoài phạm vi bài thử chỉ vì chúng đang cuộn trên màn hình.

Dùng fixture tổng hợp giúp kiểm tra dữ liệu mà không đưa thông tin thật vào ảnh chụp hay báo cáo. Các bí mật như API key không cần xuất hiện trong log để kiểm tra đường kết nối.

## 14. Bảng chẩn đoán nhanh

| Triệu chứng | Hướng kiểm tra |
| --- | --- |
| Nguồn có log, cả hai nơi đều chưa thấy | Collector/forwarder, mạng, site/organization, thời gian, filter và quyền |
| Live Tail thấy, Explorer không thấy | Dataset/indexing/lưu giữ, cửa sổ event time, query, quyền và độ trễ |
| Explorer thấy, Live Tail không thấy | Thời điểm mở phiên, filter, giới hạn/sampling hiển thị |
| Log đến dồn trong Live Tail | Batch, retry hoặc backlog; xem event time |
| Service/env khác mong muốn | Cấu hình nguồn, metadata và pipeline |
| Log có chữ sự kiện nhưng filter thuộc tính rỗng | Trường chưa parse hoặc khác tên/cú pháp |
| Đếm Live Tail khác count query | Tập nền, sampling, thời gian và giới hạn hiển thị khác |
| Đóng Live Tail rồi lo nguồn dừng gửi | Kiểm tra collector độc lập; phiên giao diện không phải nguồn thu |
| Dữ liệu lịch sử không còn | Phạm vi lưu giữ/query và khả năng khôi phục nếu được cấu hình |

## 15. Những cách đọc sai thường gặp

### Coi mọi log đã đến đều sẽ tìm được mãi

Khả năng tìm lại phụ thuộc chính sách dữ liệu và quyền. Cần thiết kế yêu cầu điều tra lịch sử riêng.

### Coi không thấy trong một phiên Live Tail là mất dữ liệu chắc chắn

Luồng có thể có filter, giới hạn, sampling hoặc được mở sau sự kiện. Dùng bản ghi thử mới và bằng chứng từng chặng.

### Coi số dòng đang nhìn thấy là tổng traffic

Một request có thể tạo nhiều log, luồng có thể được chọn mẫu và danh sách có giới hạn. Chọn phép đo cùng tập dữ liệu phù hợp nếu cần quy mô.

### Bỏ qua event time

Một log mới đến có thể mô tả sự kiện cũ. Cửa sổ quanh giờ nhận không luôn là cửa sổ đúng để tìm.

### Sửa pipeline trước khi kiểm tra query

Sai service/env, thời gian hoặc dataset có thể giải thích kết quả rỗng. Kiểm tra phạm vi bằng dữ liệu thực trước khi đổi cấu hình.

## 16. Bài thực hành phân biệt hai góc nhìn

Trong môi trường được phép:

1. Chọn một service lab và xác định nơi log phát sinh.
2. Mở Live Tail với filter service/env đúng.
3. Tạo ba bản ghi tổng hợp mới và ghi thời điểm.
4. Xác nhận những bản ghi quan sát được cùng ngữ cảnh đã parse.
5. Tìm cùng sự kiện trong Explorer với event time phù hợp.
6. Ghi dataset/chính sách/quyền liên quan khi kết quả khác.
7. Giải thích vì sao luồng hiển thị không tự là bộ đếm đầy đủ.
8. Nêu một tình huống log đến muộn làm hai góc nhìn có thời gian quan sát khác.
9. Đóng phiên Live Tail và kiểm tra một bản ghi thử mới qua Explorer.
10. Lập báo cáo gồm nguồn, query, cửa sổ, bằng chứng và giới hạn.

Bài học đạt yêu cầu khi người học biết chọn Live Tail để quan sát dữ liệu mới đến và Explorer để tìm/phân tích dữ liệu có thể truy vấn, đồng thời giải thích được những khác biệt giữa hai tập. Khi thời gian, phạm vi và chính sách dữ liệu được hiểu rõ, cả hai công cụ cùng giúp kiểm tra đường thu và điều tra sự cố bằng bằng chứng trong Datadog.