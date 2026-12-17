# Xác định MVP, thí điểm và các đợt mở rộng

## 1. Mục tiêu và quyết định cần hỗ trợ

Sau bài này, bạn có thể:

- xác định một phạm vi tối thiểu có khả năng tạo giá trị hoặc kiểm chứng giả thuyết quan trọng;
- phân biệt phạm vi MVP, cách tổ chức thí điểm và quy mô của một đợt mở rộng;
- chia giải pháp theo hành trình có kết quả thay vì giao từng lớp kỹ thuật chưa dùng được;
- thiết kế thí điểm có đối tượng, dữ liệu, câu hỏi, hỗ trợ và tiêu chí rõ;
- chọn bằng chứng để tiếp tục, điều chỉnh, chưa mở rộng hoặc dừng một hướng;
- lập lộ trình có phụ thuộc, điều kiện và trách nhiệm đối với hồ sơ đang xử lý;
- đo thời gian chờ và sai cấp mà không suy quá mức từ một nhóm nhỏ.

Ba câu hỏi khác nhau cần được giữ rõ:

> “Cần làm tối thiểu điều gì để học được hoặc tạo được một kết quả có ích?”
>
> “Cho ai dùng, trong bối cảnh nào, để kiểm tra kết quả đó?”
>
> “Khi nào và với điều kiện nào có thể tăng phạm vi tiếp theo?”

Tất cả đơn vị, nhóm người, số liệu pilot, mốc và tiêu chí trong bài là **giả lập hoặc đề xuất học tập**. Bài không ghi nhận thử nghiệm hay triển khai thực tế. Khi dùng tại tổ chức, cần thay bằng dữ kiện được xác minh, người giữ vai trò và quyền quyết định tương ứng.

## 2. MVP, thí điểm và đợt mở rộng không phải ba tên cho một phiên bản

### 2.1. Ba chiều của kế hoạch

| Khái niệm | Trọng tâm | Câu hỏi phải trả lời |
|---|---|---|
| MVP — Minimum Viable Product | phạm vi tối thiểu phục vụ một mục tiêu học hoặc kết quả cụ thể | giả thuyết nào cần kiểm chứng, điều gì phải có để quan sát hành vi/kết quả? |
| Thí điểm — pilot | cách đưa giải pháp vào sử dụng có giới hạn | ai dùng, hồ sơ nào, nguồn dữ liệu nào, hỗ trợ và bằng chứng gì? |
| Đợt mở rộng | tăng phạm vi sử dụng hoặc năng lực theo điều kiện | thêm ai/cái gì, khác đợt trước ở đâu, đã đủ khả năng tiếp nhận chưa? |

Một MVP có thể được thử trong nhiều đợt thí điểm. Một pilot cũng có thể dùng một phần của giải pháp đã trưởng thành để kiểm tra bối cảnh mới. Một đợt mở rộng có thể giữ nguyên tính năng nhưng thêm đơn vị, người dùng hoặc nguồn tích hợp.

MVP không đơn thuần là “bản đầu tiên” hay “ít màn hình nhất”. Agile Alliance mô tả MVP từ góc nhìn học có căn cứ với công sức phù hợp, dựa trên hành vi thực của người dùng thay vì chỉ hỏi họ sẽ làm gì. Xem [Agile Alliance — Minimum Viable Product](https://agilealliance.org/glossary/mvp/).

Trong dịch vụ nội bộ, không phải mọi giả thuyết đều là khách hàng có trả tiền mua hay không. Có thể cần học người dùng có hoàn thành hành trình, dữ liệu có đủ nghĩa và cách vận hành có khả thi không. Hãy công bố cách dùng thuật ngữ: bài này gọi MVP là lát giải pháp tối thiểu đủ cho các câu hỏi và kết quả đã xác định, chưa hàm ý được phép bỏ chất lượng hoặc quy tắc.

### 2.2. Phân biệt với prototype và POC

| Hình thức | Có thể giúp học điều gì? | Không tự chứng minh |
|---|---|---|
| Prototype | người dùng hiểu và thực hiện nhiệm vụ với thiết kế mô phỏng ra sao | logic, nguồn và hành động phía sau đã hoạt động thật |
| POC | cơ chế hoặc tích hợp có thực hiện được trong điều kiện thử không | giải pháp đã vận hành bền vững, người dùng đã nhận giá trị |
| MVP dùng để học | giả thuyết cần kiểm chứng có bằng chứng hành vi/kết quả nào | mọi nhu cầu tương lai đã được giải hoặc toàn tổ chức đã sẵn sàng |
| Pilot vận hành | phạm vi thực được dùng và hỗ trợ ra sao | mọi đơn vị, kênh hoặc tải khác sẽ có cùng kết quả |

Tên gọi có thể khác giữa các nhóm. Cách tránh tranh luận từ ngữ là ghi phần nào thật, phần nào mô phỏng, phạm vi nào có người sử dụng và quyết định nào được hỗ trợ. Một bản demo không tự thành pilot vì được đặt tên “MVP”.

### 2.3. “Tối thiểu” vẫn phải đủ điều kiện của phạm vi sử dụng

Có thể thu hẹp số đơn vị, loại hồ sơ, bộ chứng từ hoặc kênh nhận. Không giảm độ đúng của một quy tắc bắt buộc đối với những hồ sơ được nhận trong phạm vi đó.

Một MVP nội bộ có thể dùng người xác minh chứng từ bằng quy trình có kiểm soát thay vì tự động đọc tệp. Nó vẫn cần người được phân công, ý nghĩa trạng thái rõ, cách bàn giao, ghi vết và công suất thực hiện. Công việc thủ công là một thành phần có chi phí và giới hạn, không phải chỗ trống tạm thời không ai chịu trách nhiệm.

Nếu MVP được dùng cho công việc thật, các yêu cầu về quyền, dữ liệu, hỗ trợ và chất lượng cần phù hợp với mức sử dụng đó. Không lấy chữ MVP làm căn cứ cho phép xử lý sai hoặc để người dùng tự đoán trạng thái.

## 3. Xác định kết quả học tập và giá trị trước khi chọn tính năng

### 3.1. Từ nhu cầu tới giả thuyết

Một chuỗi đề xuất:

```text
Nhu cầu và khoảng trống có căn cứ
→ kết quả mong muốn và điều kiện bắt buộc
→ giả thuyết còn chưa rõ
→ phạm vi tối thiểu để quan sát được
→ bằng chứng và quyết định sau kết quả
```

Ví dụ nhu cầu: người tiếp nhận và người xử lý phân biệt đúng phiếu chưa hợp lệ, cần bổ sung và đủ điều kiện; chỉ định tuyến phiếu đủ điều kiện tới đúng cấp; có dữ liệu tìm nơi chờ và sai cấp lần đầu.

Các câu hỏi có thể dẫn tới MVP khác nhau:

- người nộp hiểu thông báo bổ sung và gửi lại đúng cách không;
- nguồn trạng thái chứng từ có đủ nghĩa để chọn cấp không;
- cùng điều kiện có được áp dụng qua mọi kênh thuộc phạm vi không;
- người vận hành có giữ được cấp lần đầu, mốc chờ và xử lý hồ sơ còn mở không;
- phần thủ công còn lại có đáp ứng lượng công việc của đơn vị không.

Không cố trả lời tất cả bất định trong một MVP quá lớn. Nhưng nếu một câu hỏi là điều kiện để toàn hành trình hoạt động đúng, cần giải quyết trước sử dụng hoặc có thành phần thay thế rõ ràng; không chỉ ghi “giai đoạn sau”.

### 3.2. Thẻ giả thuyết và quyết định

```text
hypothesisId:
người dùng/nhóm chịu tác động:
điều được kỳ vọng thay đổi:
cơ chế tạo thay đổi:
phạm vi, dữ liệu và các điều kiện giữ nguyên:
bằng chứng cần thu:
điều kiện tiếp tục / điều chỉnh / chưa đủ kết luận / dừng:
người xác nhận chuyên môn:
người có quyền quyết định bước sau:
```

Nếu thử chỉ nhằm biết thông báo có dễ hiểu không, prototype có thể phù hợp hơn xây một luồng triển khai. Nếu điều chưa biết là API có chặn cùng điều kiện không, cần bằng chứng tích hợp, không chỉ ý kiến về giao diện.

### 3.3. Đầu ra triển khai không tự là kết quả có ích

| Đầu ra | Câu hỏi về kết quả cần kiểm tra thêm |
|---|---|
| Có biểu mẫu | người dùng gửi đúng dữ liệu, hiểu trạng thái và hoàn thành được nhiệm vụ không? |
| Có bảng ngưỡng | nó có được gọi sau bước tiền/chứng từ và áp dụng đúng không? |
| Có hàng đợi | đúng người/cấp có nhận được việc và biết phải làm gì không? |
| Có log | mốc có đúng nghĩa nghiệp vụ và dữ liệu đủ để đối soát không? |
| Đã cấp tài khoản | người dùng thực sự sử dụng cho công việc nào, mức bao phủ bao nhiêu? |

MVP phải gắn một kết quả hoặc phép học có thể kiểm tra. Danh sách task đã hoàn thành chưa đủ cho quyết định mở rộng.

## 4. Thiết kế MVP cho tình huống phiếu

### 4.1. Quy tắc phải bảo toàn

Dữ kiện giả lập bắt buộc:

1. Kiểm tra số tiền là số nguyên dương theo đơn vị đồng trước tiên.
2. Tiền hợp lệ nhưng thiếu chứng từ thì trả lại bổ sung trước khi chọn cấp duyệt.
3. Chỉ với phiếu hợp lệ và đủ chứng từ: trưởng bộ phận duyệt dưới `20000000` đồng; giám đốc duyệt từ `20000000` đồng.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Đúng `20000000` thuộc giám đốc. Không làm tròn tiền lẻ để đi tiếp. Chọn cấp chưa đồng nghĩa đã phê duyệt cuối cùng, chỉ định cá nhân hoặc thanh toán.

Bài đề xuất chứng từ chưa biết thì cần xác minh và chưa chọn cấp. `FULL` nghĩa đã xác minh đủ, không chỉ có tệp được tải lên. Cách xử lý dữ liệu chưa biết cần người đúng phạm vi xác nhận khi dùng thực tế.

### 4.2. Phạm vi MVP-1 đề xuất

Giả lập một đơn vị A, một loại phiếu và một danh mục chứng từ đã được xác nhận. Kênh MVP-1 là biểu mẫu nội bộ có điểm tiếp nhận thống nhất. Những hồ sơ thuộc phạm vi có thể nằm cả dưới và từ 20 triệu; vẫn cần xử lý đúng dữ liệu không hợp lệ hoặc thiếu chứng từ, không chỉ nhận các ca thuận lợi.

| Thành phần phải có | Cách thực hiện tối thiểu đề xuất | Vì sao không thể bỏ? |
|---|---|---|
| Kiểm tra tiền | kiểm tra kiểu/đơn vị/nguyên dương theo hợp đồng | ngăn dữ liệu sai trước các bước sau |
| Chứng từ | người được giao xác minh theo danh mục, ghi đủ/thiếu/chưa rõ | tệp tải lên chưa tự là đủ |
| Trả bổ sung/gửi lại | trạng thái, hướng dẫn, khóa phiếu và dấu vết cập nhật | bổ sung không được tạo hai phiếu xử lý trùng ngoài ý muốn |
| Chọn cấp | chỉ sau tiếp nhận đạt, đúng biên 20 triệu | giữ quy tắc thực tế của cả hai cấp |
| Người nhận việc | ánh xạ vai trò sang người được phân công trong đơn vị | cấp đúng chưa tự có người xử lý |
| Xử lý lỗi/ngoại lệ | trạng thái rõ, đầu mối hỗ trợ và cách giữ phiếu chưa đủ dữ liệu | không tạo cấp mặc định khi nguồn hoặc đánh giá lỗi |
| Dữ liệu tối thiểu để đo | kết quả tiếp nhận, cấp lần đầu, phiên bản, vào hàng đợi, bắt đầu xử lý, trạng thái mở | đo đúng và tìm nguyên nhân |
| Báo cáo tối thiểu | danh sách đối soát có thể xuất/kiểm tra, chưa cần dashboard nâng cao | có đường kiểm chứng ngay từ lần sử dụng đầu |
| Duy trì | chủ sở hữu quy tắc, bộ ca và người hỗ trợ | thay đổi không làm mất kiểm soát sau pilot |

MVP-1 có thể dùng bảng ghi nhận phù hợp cho một phần báo cáo nếu có cơ chế chống ghi đè và đối soát. Nó không bắt buộc phải có biểu đồ hoặc một engine DMN mới. DMN/BPMN có thể giúp diễn đạt logic/quy trình, nhưng ký pháp không tự thay người, dữ liệu hay hệ thống thực thi.

### 4.3. Phần có thể để sau nếu không làm mất kết quả MVP

Các ứng viên để đợt sau, cần xem trong bối cảnh thật:

- dashboard tương tác nâng cao sau khi dữ liệu gốc đã đo được;
- hỗ trợ đơn vị khác, danh mục chứng từ khác;
- kênh API hoặc nhập hàng loạt chưa nằm trong phạm vi sử dụng mới;
- tự động gợi ý kiểm tra tệp khi hiện đã có người xác minh phù hợp;
- phân tích dự báo tải hoặc tối ưu hiển thị không quyết định hành trình hiện tại.

Không thể chỉ ghi “API để sau” nếu người dùng của phạm vi hiện tại vẫn gửi qua API và tạo tác vụ mới. Cần chốt luồng nào thuộc MVP, luồng nào tiếp tục được xử lý bằng cơ chế hiện hành có trách nhiệm và cách nhận diện. Không tạo một đường bỏ qua điều kiện tiếp nhận.

Nếu báo cáo chờ là yêu cầu bắt buộc, có thể lùi hình thức dashboard nhưng không lùi dữ liệu mốc. Nếu danh mục chứng từ chưa rõ, đó là điều kiện trước sử dụng, không phải tính năng bổ sung tùy chọn.

### 4.4. Lát theo hành trình và các task kỹ thuật

Một lát có ích là người dùng gửi phiếu, nhận kết quả phù hợp, bổ sung nếu cần, phiếu đủ điều kiện đến đúng cấp và có dấu vết. Các task xây form, adapter, bảng quyết định, log và kiểm thử góp vào lát đó nhưng chưa chắc tạo giá trị độc lập.

Không chia đợt 1 “chọn cấp”, đợt 2 “kiểm tra chứng từ”, đợt 3 “kiểm tra tiền” rồi dùng từng đợt cho phiếu thật. Trình tự đó làm các đợt đầu không đáp ứng quy tắc. Có thể xây kỹ thuật theo thứ tự phù hợp trong môi trường thử; thứ tự lập trình khác với thời điểm cho phép sử dụng một hành trình.

Sơ đồ khái niệm:

```mermaid
flowchart LR
    A[Tiền hợp lệ?] --> B[Chứng từ đủ?]
    B --> C[Chọn đúng cấp]
    C --> D[Người nhận việc và xử lý]
    A --> E[Kết quả và dấu vết]
    B --> E
    C --> E
    D --> E
    E --> F[Đối soát và học từ phạm vi MVP]
```

Sơ đồ thể hiện quan hệ ý nghĩa, không phải BPMN/DMN thực thi đầy đủ. Các nhánh sai tiền, bổ sung và xác minh phải được mô tả trong đặc tả, không bị mất chỉ vì hình vẽ gọn.

## 5. Chọn phạm vi thí điểm để học điều còn chưa biết

### 5.1. Thẻ pilot đề xuất

```text
pilotId, phiên bản giải pháp/quy tắc:
Mục đích và giả thuyết cần kiểm chứng:
Đơn vị, nhóm người, loại phiếu và kênh:
Điều kiện nhận hồ sơ và phần ngoài phạm vi:
Thời gian dự kiến, thời điểm xem lại và căn cứ:
Trạng thái ban đầu, dữ liệu và hồ sơ đang mở:
Điều kiện trước khi dùng:
Cách hỗ trợ, người nhận vấn đề và công suất:
Phép đo, đường cơ sở, mẫu số và log thiếu:
Tiêu chí tiếp tục / điều chỉnh / chưa mở rộng / dừng:
Cách đối soát, xử lý sự cố và chuyển tiếp:
Người xác nhận chuyên môn và người có quyền quyết định:
Bằng chứng cần lưu và giới hạn suy rộng:
```

Nếu chỉ thử trên dữ liệu giả lập trong sandbox, ghi đó là diễn tập/kiểm tra, chưa phải bằng chứng sử dụng thực. Nếu pilot có hồ sơ công việc thật, cần phạm vi và cơ chế vận hành đã được người có quyền cho phép. Không cần hỏi lại mọi thao tác thường lệ trong một phạm vi đã được giao; cũng không suy quyền pilot thành quyền mở toàn bộ.

### 5.2. Cấu hình pilot giả lập cho MVP-1

Đề xuất một pilot tại đơn vị A với 12 tài khoản thuộc ba nhóm: người nộp, người tiếp nhận/xác minh và người xử lý theo cấp. Thời gian kế hoạch bốn tuần dùng để quan sát vận hành và dữ liệu, có thời điểm xem lại khi xuất hiện vấn đề trọng yếu. Các con số là **giả định tổ chức thử**, không phải chuẩn số người hoặc thời lượng đủ cho mọi dự án.

Phạm vi cần thể hiện đủ hai cấp duyệt, thao tác bổ sung/gửi lại và dữ liệu không hợp lệ. Hồ sơ thực tế có thể không tự tạo đủ mọi biên; dùng bộ ca được xác nhận trước và trong môi trường thử để bổ sung bằng chứng chức năng. Không tạo một giao dịch thật chỉ để ép có ca đúng 20 triệu trong pilot.

Chọn người dùng theo góc nhìn và công việc cần học, không chỉ những người thân thuộc thiết kế. Ghi mức kinh nghiệm, hỗ trợ được cung cấp và công việc ngoài hệ thống. Một nhóm chuyên gia có người hỗ trợ trực tiếp có thể cho kết quả khác nhóm tự phục vụ sau này.

### 5.3. Giới hạn để có thể quản lý, không để che vấn đề

Giới hạn đơn vị và bộ chứng từ giúp kiểm tra vận hành trong phạm vi hiểu được. Tuy vậy, nếu chỉ chọn phiếu đủ chứng từ dưới 20 triệu, pilot chưa kiểm tra cách xử lý thiếu chứng từ, cấp giám đốc hoặc ca biên. Có thể chủ động giới hạn như vậy cho một câu hỏi hẹp, nhưng không được báo nó chứng minh toàn quy tắc.

Không loại các phiếu phát sinh vấn đề khỏi báo cáo sau khi đã nhận vào pilot chỉ để đạt tỷ lệ tốt. Ghi tiêu chí vào/ra từ đầu, lý do và số bị loại. Khi có hồ sơ ngoài phạm vi, cần cách chuyển tới luồng có trách nhiệm, không để người dùng lặp việc hoặc hồ sơ bị mất.

### 5.4. Tách pilot hỗ trợ nhiều khỏi khả năng tự vận hành

Thử nghiệm có thể cần người hỗ trợ sát để thu dữ liệu và sửa lỗi nhanh. Đó là nguồn lực phải ghi nhận, không mặc định sẽ có khi mở rộng. Theo dõi:

- số lần cần nhắc/hỗ trợ, loại vấn đề và công sức;
- tác vụ người hỗ trợ thực hiện thay người dùng;
- lỗi dữ liệu hoặc thao tác được sửa thủ công;
- công việc xác minh, đối soát và quản trị phát sinh;
- khả năng chuyển việc cho đội vận hành chính thức.

Một MVP có phần thủ công vẫn có thể hữu ích để học. Nhưng nếu mọi phiếu chỉ đúng vì người xây mô hình kiểm tra lại phía sau, chưa thể kết luận đội đích tự vận hành được. Cần mô tả thành phần người đó và thử khả năng bàn giao trước mở rộng.

GOV.UK mô tả beta giới hạn người sử dụng để thu phản hồi và cải thiện, cùng yêu cầu chuẩn bị năng lực hỗ trợ khi tăng quy mô. Bài tham khảo cách triển khai có giới hạn và học dần; không áp quy trình đánh giá dịch vụ chính phủ Anh như quy định cho tình huống nội bộ. Xem [GOV.UK — How the beta phase works](https://www.gov.uk/service-manual/agile-delivery/how-the-beta-phase-works).

## 6. Điều kiện bắt đầu, tiêu chí kết thúc và cách xử lý vấn đề

### 6.1. Điều kiện trước khi pilot dùng cơ chế mới

Các điều kiện đề xuất phải có người xác nhận và bằng chứng, không chỉ có dấu tích “sẵn sàng”:

| Điều kiện | Bằng chứng cần xem |
|---|---|
| Quy tắc và chuẩn đã rõ | nguồn, phạm vi, phiên bản, ca đúng/sai tiền, thiếu/đủ chứng từ và ngưỡng |
| Đầu vào đủ nghĩa | số tiền theo đồng, quy tắc kiểu dữ liệu, nguồn `FULL` đã xác minh |
| Luồng hoàn chỉnh hoạt động | dữ liệu gửi qua kênh pilot, đầu ra và tác vụ tạo/không tạo đúng |
| Người nhận việc được xác định | người giữ vai trò, phạm vi quyền và xác nhận nhận trách nhiệm |
| Mốc đo giữ được | log cấp lần đầu, vào hàng đợi, bắt đầu xử lý, lịch sử sửa và trạng thái chưa rõ |
| Hỗ trợ/khôi phục có đường thực hiện | đầu mối vấn đề, cách giữ hồ sơ và xử lý phần bị ảnh hưởng |
| Hồ sơ cũ/luồng ngoài phạm vi có cách xử lý | quy tắc nhận diện, chuyển tiếp và trách nhiệm |
| Quyết định cho phép bước đó có căn cứ | đúng phiên bản, nhóm/kênh, thời kỳ và quyền được giao |

Phần quyền và dữ liệu phải phù hợp với sử dụng thật. Chữ pilot không tự giảm các yêu cầu bắt buộc của công việc đang xử lý. Một POC kỹ thuật đạt chưa thay cho việc có người xử lý hoặc có đường hỗ trợ.

### 6.2. Bộ ca chức năng trước sử dụng

| Ca | Kết quả chuẩn đề xuất |
|---|---|
| `0/FULL` | sai tiền, cấp rỗng |
| `-100/MISSING` | sai tiền trước, chưa chọn cấp |
| `12500000.50/FULL` | không nguyên đồng, chưa chọn cấp, không làm tròn |
| `null/FULL` | thiếu/không có giá trị tiền theo hợp đồng, chưa chọn cấp |
| `12000000/MISSING` | trả bổ sung, chưa chọn cấp |
| `20000000/MISSING` | trả bổ sung, chưa chọn giám đốc |
| `19999999/FULL` | trưởng bộ phận |
| `20000000/FULL` | giám đốc |
| `20000001/FULL` | giám đốc |
| `12000000/UNKNOWN` | cần xác minh, chưa chọn cấp theo đề xuất đã được xác nhận |

So toàn bộ mã, hành động, cấp và việc tạo tác vụ nếu thuộc phạm vi. Cùng nhãn bổ sung nhưng vẫn có cấp/tác vụ là sai. Lỗi engine hoặc nguồn không sẵn sàng phải khác đầu ra “sai tiền”; không được đi vào một cấp mặc định.

Các ca trên chưa phủ mọi miền, mọi loại hồ sơ hoặc mọi kênh. Bổ sung kiểu dữ liệu, gửi lại, thay đổi số tiền và các giới hạn theo hợp đồng thật. Kết quả mong đợi phải có căn cứ độc lập, không chép actual thành expected để đạt kiểm thử.

### 6.3. Tiêu chí xem xét sau pilot

Phân biệt ba nhóm:

1. **Điều kiện bắt buộc:** quy tắc, hợp đồng dữ liệu, quyền và hành vi không được vi phạm.
2. **Kết quả cần học/đo:** người dùng thực hiện ra sao, công sức hỗ trợ, log, chờ và sai cấp.
3. **Điều kiện mở rộng:** năng lực, chi phí và phần khác biệt của đợt tiếp theo đã được xác minh.

Mọi ca bắt buộc được thiết kế trước phải khớp chuẩn là tiêu chí chức năng hợp lý của ví dụ; nó không chứng minh mọi ca sản xuất luôn đúng. Nếu trong vận hành phát hiện vi phạm tiền/chứng từ/ngưỡng, giữ bằng chứng và xử lý theo cơ chế có quyền; không xem một tổng tỷ lệ cao là cách bù vi phạm.

Mức chờ, độ bao phủ log hoặc lượng hỗ trợ chấp nhận được cần được thống nhất với người sở hữu. Bài không tự tạo một con số ngành như “pilot phải có 95% thành công” hoặc “bốn tuần là đủ”. Tiêu chí chưa chốt là việc phải làm rõ, không tự coi đã đạt.

### 6.4. Các kết luận có thể có

| Kết luận | Khi phù hợp | Hành động |
|---|---|---|
| Mở đợt tiếp theo trong phạm vi đã chốt | đủ điều kiện, bằng chứng phù hợp với phần mở rộng, nguồn lực sẵn | quyết định đúng thẩm quyền và ghi phạm vi |
| Điều chỉnh và thử lại | có vấn đề thiết kế/luồng cần sửa, cơ chế còn có triển vọng | cập nhật bản, ca và kiểm tra phần bị ảnh hưởng |
| Chưa đủ kết luận | thiếu ca, log, thời kỳ hoặc góc nhìn quan trọng | bổ sung đúng dữ liệu cần, không kéo dài chung chung |
| Chưa mở rộng, xử lý phần bị ảnh hưởng | có vi phạm/khả năng hỗ trợ chưa đủ | phân tích nguyên nhân, khôi phục/điều chỉnh theo quyền |
| Dừng hoặc đổi hướng | giả thuyết cốt lõi không phù hợp hoặc không có đường khả thi | giữ kết quả học, xử lý dữ liệu/hồ sơ và xem lựa chọn khác |

“Chưa mở rộng” khác với tự động tắt mọi xử lý đang chạy. Cần người có trách nhiệm đánh giá phần bị ảnh hưởng, nghĩa vụ với hồ sơ đang mở và hành động được phép. Cũng không để mặc vì pilot còn thời gian: sự cố có thể cần xử lý ngay theo cơ chế đã được thiết lập.

## 7. Đo thí điểm để không gọi thiếu dữ liệu là thành công

### 7.1. Định nghĩa chờ trước khi thu log

```text
Chờ đã kết thúc = bắt đầu xử lý tại cấp duyệt − vào hàng đợi cấp duyệt
Tuổi hàng đợi mở = mốc báo cáo − vào hàng đợi cấp duyệt
```

Hàng đợi cấp duyệt bắt đầu khi phiếu hợp lệ và đủ chứng từ. Bắt đầu xử lý khác phê duyệt xong. Nếu cần chờ tiếp nhận/bổ sung, đặt chỉ số riêng có mốc rõ.

Ví dụ độc lập với các tập số khác, cùng ngày và múi giờ:

| Ca | Vào hàng đợi | Bắt đầu xử lý | Trạng thái tại 11:00 | Kết quả |
|---|---|---|---|---|
| W1 | 08:00 | 08:30 | đã bắt đầu | chờ đã kết thúc 30 phút |
| W2 | 08:10 | chưa bắt đầu | đang mở đã xác nhận | tuổi mở 170 phút; chờ đã kết thúc chưa có |

Không ghi W2 bằng 0 vào trung bình chờ đã kết thúc. Cũng không trộn 170 với 30 như hai giá trị cùng loại. Thiếu timestamp chưa chứng minh đang mở nếu trạng thái cũng không được xác nhận. Báo số hoàn tất, còn mở, chưa rõ và khoảng dữ liệu để người đọc hiểu chỉ số.

### 7.2. Sai cấp lần đầu và lỗi tiếp nhận

Định nghĩa đề xuất:

```text
Tỷ lệ sai cấp lần đầu =
  số phiếu tiền hợp lệ, đủ chứng từ bị chọn sai cấp ngay lần đầu
  / số phiếu tiền hợp lệ, đủ chứng từ đã định tuyến lần đầu × 100%
```

Phiếu thiếu chứng từ được chọn cấp là vi phạm tiếp nhận riêng, không nằm trong mẫu số phiếu đủ điều kiện. Phiếu sai tiền vẫn đi tiếp cũng phải được nhận diện riêng. Sửa lại cấp không xóa cấp lần đầu.

Nếu log cấp lần đầu thiếu, chưa thể báo tỷ lệ toàn tập. Có thể tính tỷ lệ quan sát được trên tập có đủ log, kèm độ bao phủ và số chưa biết. Không điền cấp mong đợi vào cấp thực tế để làm tỷ lệ đẹp. Mẫu số bằng không là chưa có dữ liệu đo, không phải 0%.

### 7.3. Báo cáo kết quả pilot giả lập có dữ liệu thiếu

Ví dụ **hoàn toàn giả lập**, không phải pilot đã được thực hiện:

| Nhóm trong 160 phiếu duy nhất | Số phiếu | Bằng chứng giả lập |
|---|---:|---|
| Tiền không hợp lệ | 10 | được chặn ở tiền, chưa có cấp |
| Tiền hợp lệ thiếu chứng từ | 30 | trả bổ sung, chưa có cấp |
| Tiền hợp lệ đủ chứng từ | 120 | 118 phiếu có log cấp lần đầu; 2 phiếu thiếu log |
| Trong 118 phiếu đủ log | — | 3 sai cấp, 115 đúng cấp |

Tỷ lệ sai cấp **quan sát được** là `3/118×100% ≈ 2.54%`. Độ bao phủ log cấp lần đầu là `118/120×100% ≈ 98.33%`. Chưa đủ căn cứ công bố tỷ lệ sai cấp của cả 120 phiếu. Không dùng `3/120 = 2.5%` như thể hai phiếu thiếu log đều đúng.

Ba ca sai cần phân tích nguyên nhân, phần bị ảnh hưởng và cách sửa; hai ca thiếu log là vấn đề dữ liệu cần đối soát. 10/30 ca bị chặn đúng là bằng chứng về nhóm được xét, chưa bù cho ba ca sai. Không diễn giải tỷ lệ thấp thành “được phép sai” hoặc mở rộng tự động khi đã có điều kiện bắt buộc chưa được giải quyết.

Một quyết định phù hợp với báo cáo này có thể là chưa mở đợt mới, xác minh ba ca sai và hai log thiếu, rồi xem lại các điều kiện. Nếu nguyên nhân nằm ngoài logic đã thử, vẫn phải xử lý toàn luồng; người dùng nhận kết quả sai không được giải quyết chỉ bằng việc bảng quyết định riêng lẻ đúng.

### 7.4. Giới hạn của bằng chứng pilot

Một đơn vị, một bộ chứng từ và nhóm người có hỗ trợ không đại diện cho mọi đơn vị hoặc loại phiếu. Nếu ca nào ngoài mẫu chưa xuất hiện, không xem là đã được kiểm tra. Bộ ca có chủ đích bổ sung biên tốt nhưng không biến tập vận hành nhỏ thành mẫu thống kê đại diện.

Muốn đánh giá giảm chờ/sai cấp do thay đổi, cần đường cơ sở hoặc đối chứng phù hợp, cùng định nghĩa, khoảng thời gian và cơ cấu dữ liệu. Nhân sự, lưu lượng, loại phiếu hoặc hỗ trợ tăng thêm có thể làm kết quả khác. Đếm ngày go-live hoặc tài khoản đã tạo chưa chứng minh giá trị đã đạt.

Công sức hỗ trợ, xác minh và đối soát cũng là dữ liệu. Pilot đúng nhờ đội triển khai làm thay nhiều việc có thể cần thiết kế hoặc nguồn lực khác trước mở rộng. Giữ phần đó trong chi phí và kế hoạch, không báo một mô hình vận hành không có người làm.
## 8. Chia các đợt mở rộng theo bất định và năng lực

### 8.1. Nhìn rõ chiều nào đang tăng

“Mở rộng” không chỉ là thêm tính năng. Mỗi chiều có thể làm thay đổi bằng chứng cần có:

| Chiều thay đổi | Câu hỏi mới cần giải quyết |
|---|---|
| Thêm đơn vị/người sử dụng | vai trò, lịch làm việc, cách bàn giao và khả năng tự sử dụng có giống không? |
| Thêm loại phiếu/bộ chứng từ | khái niệm đủ, ngoại lệ và người xác nhận có thay đổi không? |
| Thêm kênh/API | kiểu dữ liệu, định danh, gửi lại, lỗi và dấu vết có cùng nghĩa không? |
| Thêm nguồn dữ liệu | bên nào cung cấp dữ kiện, độ trễ, thiếu hoặc mâu thuẫn được xử lý thế nào? |
| Tăng lưu lượng | xác minh, người duyệt, hệ thống và hỗ trợ có tiếp nhận được không? |
| Tăng tự động hóa | phần người đang làm thay được chuyển thành cơ chế nào, ai kiểm tra ngoại lệ? |
| Thêm phạm vi vận hành | ai trực, ai sửa quy tắc, ai đối soát và ai chịu trách nhiệm hồ sơ? |

Một đợt có thể tăng nhiều chiều nếu có lý do và năng lực. Tuy nhiên, khi đồng thời đổi đơn vị, loại phiếu và kênh, khó xác định vì sao kết quả khác. Đề xuất chọn tổ hợp thay đổi nhỏ đủ trả lời câu hỏi của đợt, ghi rõ những yếu tố đổi cùng lúc và giới hạn kết luận.

Không lấy số đơn vị đã thêm làm thước đo duy nhất. Một đơn vị mới có quy trình khác có thể tạo nhiều công việc hơn thêm nhiều người vào cùng bối cảnh đã hiểu.

### 8.2. Lộ trình giả lập theo điều kiện

Bảng dưới là **phương án học tập đề xuất**, không phải thứ tự bắt buộc hoặc cam kết triển khai của một tổ chức. Mọi đợt có nhận phiếu vẫn giữ nguyên thứ tự tiền → chứng từ → cấp và dữ liệu đo bắt buộc.

| Bước/đợt | Phạm vi đề xuất | Câu hỏi mới | Bằng chứng và điều kiện chuyển bước |
|---|---|---|---|
| Chuẩn bị và kiểm tra trong môi trường thử | mô hình, dữ liệu thử, luồng tích hợp thuộc MVP-1 | hành trình có thực hiện được và đúng quy tắc không? | chuẩn nghiệp vụ, ca biên, đầu ra/tác vụ, log, quyền và người vận hành đã xác nhận; đây chưa là bằng chứng dùng thật |
| Pilot MVP-1 | đơn vị A, một loại phiếu, biểu mẫu, danh mục chứng từ đã rõ | người dùng hoàn thành được không; điểm chờ, sai cấp và công sức hỗ trợ ở đâu? | hồ sơ pilot, độ bao phủ log, ca bắt buộc, kết quả và vấn đề được xử lý; có kết luận đúng phạm vi |
| Đợt 2 | thêm đơn vị B với cùng loại phiếu/kênh, nếu phạm vi này được xác nhận phù hợp | cách vận hành có chuyển giao được không? | kiểm tra khác biệt vai trò/danh mục/lịch; người nhận việc và hỗ trợ đủ; ca và log của B có thể đối soát |
| Đợt 3 | thêm kênh API cho phạm vi đã chọn | hợp đồng, gửi lại, ánh xạ lỗi và trạng thái có giữ đúng hành trình không? | định danh, kiểm tra dữ liệu, kiểm tra chứng từ, chống tạo việc trùng theo hợp đồng, xử lý lỗi và phép đo xuyên kênh được chứng minh |
| Đợt tiếp theo | thêm loại phiếu, bộ chứng từ hoặc mức tải đã chọn | khác biệt nào còn chưa được kiểm tra, năng lực nào cần tăng? | phân tích khoảng trống mới, ca mới, khả năng xử lý/đối soát/hỗ trợ và trách nhiệm chuyển tiếp phù hợp |

Nếu API là kênh bắt buộc ngay từ MVP-1 thì phải đưa nó vào MVP-1 và kiểm tra ở đó. Không dùng vị trí “đợt 3” trong bảng để trì hoãn cơ chế cần thiết cho một kênh đang nhận hồ sơ thật.

Cũng không bắt đơn vị B dùng bộ chứng từ của A chỉ để giữ cùng phạm vi. Trước hết xác minh chúng thực sự tương đương; nếu khác, ghi đó là một chiều mở rộng và thiết kế bằng chứng tương ứng.

### 8.3. Tách dự báo thời gian khỏi điều kiện cho phép mở

Một roadmap có thể ghi khoảng thời gian dự kiến để phối hợp nhân sự và ngân sách. Mốc đó là dự báo dựa trên giả định, không tự là quyết định cho phép mở. Khi chưa có dữ liệu để ước lượng, ghi mức bất định và thời điểm xem lại thay vì tạo ngày chính xác giả.

Ví dụ biểu đạt đề xuất:

> “Đợt 2 dự kiến sau khi có kết luận pilot và xác nhận năng lực đơn vị B. Phạm vi là cùng loại phiếu qua biểu mẫu. Chủ sở hữu kế hoạch cập nhật thời gian sau khi các vấn đề sai cấp/log đã được xử lý và bằng chứng được người có quyền xem xét.”

Tránh câu “hết tuần 4 tự chuyển toàn bộ đơn vị”. Pilot có thể cần thêm dữ liệu, đổi thiết kế hoặc không còn đáng mở rộng. Nếu ngày bắt buộc có thật, ghi nguồn ràng buộc và chọn lại phạm vi/nguồn lực phù hợp; không bỏ điều kiện đúng tiền/chứng từ/cấp để giữ lịch.

### 8.4. Lập phụ thuộc trước khi xếp thứ tự

Một thẻ đợt nên chỉ rõ phụ thuộc nào thực sự chặn kết quả:

- danh mục chứng từ và người xác nhận trước khi kết luận đủ;
- ánh xạ vai trò, người được giao và công suất trước khi nhận thêm việc;
- hợp đồng dữ liệu và định danh trước khi mở kênh mới;
- mốc và khóa đối soát trước khi dùng số đo để kết luận;
- hỗ trợ, cách xử lý tồn và phiên bản trước chuyển tiếp.

Không coi mọi ý kiến mong muốn là phụ thuộc bắt buộc. Ví dụ dashboard nâng cao có thể không chặn một pilot đã có báo cáo đối soát tối thiểu, trong khi thiếu mốc hàng đợi lại chặn câu hỏi đo chờ. BA cần giải thích quan hệ giữa phụ thuộc và kết quả, thay vì chỉ đánh dấu mọi thứ “must-have”.

## 9. Thiết kế chuyển tiếp, thu hẹp và khôi phục

### 9.1. Giữ rõ hồ sơ nào đi theo cơ chế nào

Trước một đợt, cần biết hồ sơ cũ đang ở đâu và hồ sơ mới được nhận theo tiêu chí nào. Một bảng chuyển tiếp đề xuất:

| Đối tượng | Quyết định cần ghi | Bằng chứng đối soát |
|---|---|---|
| Phiếu mới trong phạm vi | kênh tiếp nhận, phiên bản và đơn vị chịu trách nhiệm | mã phiếu, thời điểm nhận, kết quả tiếp nhận |
| Phiếu ngoài phạm vi | luồng xử lý hiện hành, người nhận bàn giao | không thất lạc, không nhận hai nơi mà thiếu kiểm soát |
| Phiếu đã trả bổ sung | gửi lại gắn hồ sơ nào, thay đổi dữ liệu nào, đánh giá lại ra sao | lịch sử, liên kết bản nộp và kết quả mới |
| Phiếu đủ điều kiện đang chờ | tiếp tục hay chuyển, ai thực hiện và cách giữ mốc | hàng đợi, cấp lần đầu, người nhận và lý do chuyển |
| Phiếu đang xử lý | giữ trách nhiệm hiện tại hay bàn giao theo quyết định cụ thể | trạng thái, người nhận bàn giao và tác vụ còn mở |
| Hồ sơ đã kết thúc | cách tra lịch sử và chứng minh kết quả | phiên bản, dữ kiện, quyết định và dấu vết cần giữ |

Không mặc định chuyển tất cả hồ sơ sang phiên bản mới nhất. Việc chọn phiên bản theo thời điểm nộp, thời điểm tiếp nhận lại hoặc mốc nghiệp vụ khác cần được người sở hữu xác nhận. Các lựa chọn đó có thể cho kết quả khác nhau khi có thay đổi chính sách.

Trong ví dụ này, ngưỡng 20 triệu không đổi giữa các đợt. Nếu sau này có chính sách ngưỡng khác, đó là thay đổi nghiệp vụ riêng cần nguồn, hiệu lực và cách áp dụng cho hồ sơ đang mở; không tự phát sinh từ việc “đang mở rộng”.

### 9.2. Gửi lại cần có nhận diện và lịch sử

Đề xuất giữ mã hồ sơ ổn định và phân biệt lần nộp hoặc phiên bản dữ liệu khi bổ sung. Đây là lựa chọn thiết kế cần xác nhận, không phải yêu cầu dùng một cấu trúc cơ sở dữ liệu duy nhất.

Nếu người dùng thay đổi số tiền khi gửi lại, cần đánh giá tiền trước, rồi chứng từ, rồi cấp theo dữ liệu áp dụng. Không dùng lại kết luận cũ một cách máy móc. Giữ cấp lần đầu và lịch sử thay đổi để hiểu lỗi, đồng thời phân biệt một thay đổi hợp lệ của dữ liệu với việc hệ thống định tuyến sai trên cùng dữ kiện.

Nếu hai cơ chế cùng tồn tại, cần khóa nhận diện hoặc cơ chế đối soát phù hợp để tránh một hồ sơ bị tạo việc hai lần. Đóng biểu mẫu cũ không tự xử lý các hồ sơ hoặc thông điệp đã được nhận trước đó.

### 9.3. Quay lại bản trước không xóa tác động đã tạo

Một kế hoạch khôi phục phải xét cả hành vi và dữ liệu. Quay lại mã hoặc cấu hình trước có thể ngừng hành vi lỗi mới nhưng không tự thu hồi tác vụ, thông báo hoặc chuyển trạng thái đã phát sinh.

Cách xử lý đề xuất khi phát hiện định tuyến sai:

1. Xác định bản/kênh/thời kỳ và hồ sơ có thể bị ảnh hưởng từ dữ liệu thật.
2. Người có trách nhiệm quyết định cách hạn chế phần lỗi và giữ đường xử lý công việc cần thiết.
3. Đối soát tác vụ đã tạo, người đã nhận và trạng thái hiện tại trước khi điều chỉnh.
4. Thực hiện sửa hoặc bàn giao trong quyền được giao, có dấu vết và tránh tạo thêm việc trùng.
5. Kiểm tra lại phần bị ảnh hưởng và điều kiện để nhận thêm hồ sơ.

Không tự xóa lịch sử để tỷ lệ sai về 0. Không giả định đổi cấp ở một bảng đã thu hồi được việc trong mọi hệ thống liên quan.

### 9.4. Kết thúc cơ chế cũ là một việc có điều kiện

Chỉ đề xuất kết thúc một luồng cũ khi đã biết hồ sơ còn mở, tác vụ đang chờ, cách tra lịch sử, hỗ trợ và bên tiếp nhận trách nhiệm. Nếu còn trường hợp ngoài phạm vi cơ chế mới, cần phương án cho chúng trước khi bỏ luồng cũ.

Đây không phải lý do giữ hai hệ thống vô thời hạn. BA cần đưa chi phí cùng tồn tại, công việc còn lại và điều kiện kết thúc vào roadmap để người có quyền quyết định trên bằng chứng.

## 10. Hồ sơ quyết định của mỗi đợt

### 10.1. Thẻ đợt mở rộng

Mẫu đề xuất dùng được dù roadmap trình bày bằng bảng, công cụ hay slide:

```text
waveId, phiên bản và phạm vi:
Kết quả cần đạt, giả thuyết/bất định mới:
Đơn vị, người dùng, loại hồ sơ, kênh và phần loại trừ:
Điều kiện bắt buộc giữ nguyên:
Khác biệt so với đợt trước và giả định cần xác minh:
Phụ thuộc, nguồn lực, năng lực xử lý và hỗ trợ:
Dữ liệu/bộ ca/bằng chứng, mẫu số và giới hạn kết luận:
Điều kiện bắt đầu, tiếp tục, thu hẹp, chưa mở hoặc dừng:
Kế hoạch chuyển tiếp hồ sơ và xử lý phần bị ảnh hưởng:
Dự báo thời gian, căn cứ, mức chắc chắn và điểm xem lại:
Người cung cấp bằng chứng, người xác nhận và người quyết định:
Quyết định, lý do, vấn đề còn mở và hành động theo dõi:
```

Không cần biến mẫu thành nghi thức dài cho mọi thay đổi nhỏ. Phần ghi phải đủ để người nhận hiểu phạm vi, lý do, điều kiện và trách nhiệm; độ chi tiết theo mức thay đổi.

### 10.2. Phân định trách nhiệm trong ví dụ

| Vai trò đề xuất | Đóng góp vào quyết định |
|---|---|
| Chủ sở hữu nghiệp vụ | xác nhận quy tắc, ý nghĩa kết quả và cách xử lý chuyển tiếp thuộc quyền |
| BA | liên kết nhu cầu, giả thuyết, phạm vi, ca, số đo và vấn đề; diễn đạt giới hạn bằng chứng |
| Nhóm kỹ thuật/kiểm thử | cung cấp bằng chứng thực thi, tích hợp, phiên bản và khả năng phục hồi |
| Vận hành/đơn vị nhận | xác nhận người, năng lực, hỗ trợ và hồ sơ đang mở |
| Người phụ trách dữ liệu/đối soát | làm rõ nguồn, mốc, khóa, số chưa biết và khả năng tái lập báo cáo |
| Người được giao quyền triển khai | quyết định đúng phạm vi trên bằng chứng và ghi điều kiện đi kèm |

Một người có thể giữ nhiều vai trò, nhưng quyền cần có căn cứ. Giám đốc là cấp duyệt phiếu từ 20 triệu trong tình huống không tự có nghĩa là người quyết định mọi đợt triển khai. BA cũng không tự có quyền đó chỉ vì lập roadmap.

### 10.3. Ghi quyết định bằng kết quả cụ thể

Ví dụ ghi nhận **giả lập** sau báo cáo ở mục 7:

> “Chưa mở thêm đơn vị trong đề xuất đợt 2. Báo cáo có 3 ca sai trên 118 ca đủ log và 2/120 ca đủ điều kiện thiếu log. Nhóm được giao xác định nguyên nhân, phạm vi ảnh hưởng và bổ sung bằng chứng trước lần xem xét tiếp. Việc tiếp tục xử lý hồ sơ đang mở thực hiện theo phương án được chủ sở hữu vận hành quyết định. Chưa kết luận tỷ lệ toàn tập hoặc khả năng tự vận hành của đơn vị B.”

Ghi thêm người quyết định, ngày, phiên bản và hành động có người nhận khi dùng thật. Không tự điền tên hoặc hạn hoàn thành không có căn cứ.

Một đợt được mở cũng cần điều kiện theo dõi: phiên bản, nhóm nhận, phép đo, đầu mối và dấu hiệu cần xem lại. “Đã go-live” không kết thúc công việc kiểm chứng giá trị.
## 11. Áp dụng tư duy phạm vi vào các tình huống độc lập

Các tình huống dưới đây là **những bài toán độc lập**, không ghép số liệu vào pilot phiếu và không cộng với nhau. Dữ kiện bổ sung về cách triển khai, mã và hồ sơ là đề xuất giả lập để minh họa việc chia phạm vi. Điểm chung là có thể giảm bề rộng MVP nhưng phải giữ điều kiện làm cho hành trình trong phạm vi có nghĩa.

### 11.1. Hoàn tiền: giảm kênh, không bỏ nhận diện yêu cầu gửi trùng

Dữ kiện: đơn hàng `900000` đồng có hai lần hoàn hợp lệ `300000` và `200000` đồng; yêu cầu thứ hai được gửi trùng. Kết quả nghiệp vụ mong đợi sau hai lần hoàn là:

```text
Đã hoàn = 300000 + 200000 = 500000 đồng
Còn lại chưa hoàn = 900000 − 500000 = 400000 đồng
```

Lần gửi lại của yêu cầu thứ hai không phải ý định hoàn mới. Nếu thực thi thêm `200000` chỉ vì nhận thêm một lần gửi, kết quả không còn đúng với hai lần hoàn của đề bài. Phép tính mong đợi chưa chứng minh hệ thống thực đã xử lý đúng; cần đối soát trạng thái và ghi nhận thực thi nếu đánh giá một hệ thống.

MVP đề xuất có thể giới hạn một kênh và một đơn vị tiền. Nếu kênh có gửi lại, phạm vi tối thiểu cần cách nhận diện cùng ý định hoàn, lưu kết quả và xử lý gửi lại phù hợp. Khóa, thời gian lưu và hành vi khi cùng khóa nhưng nội dung khác cần được xác nhận; không lấy “cùng số tiền” làm bằng chứng duy nhất về yêu cầu trùng.

Trong bước thử, kiểm tra lần gửi đầu, gửi lại, trạng thái chưa rõ và yêu cầu đến đồng thời nếu tình huống đó thuộc phạm vi. Không để “chống trùng ở giai đoạn 2” khi giai đoạn 1 đã nhận cùng yêu cầu nhiều lần. Khi mở kênh khác, cần kiểm tra khóa có giữ được ý nghĩa xuyên kênh và ai đối soát kết quả. Đây là thiết kế học tập, không phải chỉ thị thực hiện giao dịch hoàn tiền thật.

### 11.2. Fit-Gap: hai phương án CRM phục vụ một câu hỏi có giới hạn

Dữ kiện: bài Fit-Gap so sánh **hai phương án CRM**. Ví dụ giả lập đặt tên `CRM-A` và `CRM-B`, dùng cùng tập nhu cầu và cùng nghĩa của mức đáp ứng. Không đưa ba hồ sơ nhà cung cấp của tình huống sau vào thành ba phương án CRM.

Một phạm vi khám phá tối thiểu có thể chọn một hành trình chăm sóc khách hàng và các yêu cầu bắt buộc liên quan, thu bằng chứng cho cả hai phương án, chỉ ra phần đáp ứng, cấu hình, cần mở rộng và chưa chứng minh. Ghi rõ hành trình nào chưa được đánh giá. Nếu chỉ thử vài yêu cầu thuận tiện rồi kết luận phù hợp toàn bộ CRM thì đã suy vượt phạm vi.

Một đợt tiếp theo có thể mở thêm hành trình hoặc kiểm tra tích hợp còn bất định. Phép học của đợt này là khoảng trống và chi phí/khả năng giải quyết có căn cứ, không phải số màn hình đã demo. Không có dữ kiện về hai phương án thì chưa kết luận phương án thắng; roadmap có thể ghi công việc bổ sung bằng chứng.

### 11.3. Lựa chọn nhà cung cấp: ba hồ sơ riêng, điều kiện trước điểm số

Dữ kiện: có **ba hồ sơ độc lập với bài Fit-Gap**, phải loại bên chưa chứng minh đủ điều kiện trước khi chấm điểm.

Để minh họa, giả lập `NCC-1` và `NCC-3` đã chứng minh đạt tập điều kiện bắt buộc được xác nhận, còn `NCC-2` chưa cung cấp đủ bằng chứng cho một điều kiện. Theo ràng buộc bài tập, `NCC-2` bị loại khỏi tập chấm ở thời điểm xét. Không tự kết luận họ không bao giờ có khả năng đáp ứng; chỉ ghi tình trạng và lý do loại của lần xét này.

Một công cụ hỗ trợ lựa chọn tối thiểu vẫn phải phân biệt bước đủ điều kiện và bước chấm. Không chấm `NCC-2` điểm thấp hoặc cho 0 ở tiêu chí bắt buộc rồi để giá tốt bù lại. Nếu quy trình cho phép bổ sung và xét lại, cần điều kiện, thời điểm và trách nhiệm nhất quán; không thay ngầm kết quả cũ.

Thí điểm công cụ có thể dùng bộ hồ sơ giả lập để kiểm tra thứ tự lọc → chấm, minh bạch điểm và khả năng truy vết. Nó chưa chứng minh một nhà cung cấp thực đáp ứng hoặc cho phép ký hợp đồng. Bài này chưa cung cấp điểm/trọng số nên không xếp hạng `NCC-1` và `NCC-3`.

### 11.4. Sự kiện API giao hàng: lưu bằng chứng nhận khác với cập nhật trạng thái

Dữ kiện: sự kiện có thể đến sai thứ tự, gửi trùng hoặc thất lạc; đối soát theo mã vận đơn và mã sự kiện. Ví dụ giả lập bổ sung vận đơn `WB001`, nguồn có thứ tự nghiệp vụ đã được xác nhận là `E1 → E2 → E3`, trong khi thứ tự nhận là:

```text
(WB001, E1), (WB001, E3), (WB001, E3), (WB001, E2)
```

Có bốn lần nhận và ba khóa sự kiện duy nhất `(mã vận đơn, mã sự kiện)`. Lần nhận `E3` thứ hai là trùng theo khóa; `E2` đến muộn. Không suy thứ tự nghiệp vụ chỉ từ tên mã hoặc thứ tự mạng nhận; ví dụ đã nêu riêng giả định về thứ tự của nguồn.

MVP đề xuất cho một nguồn API cần phân biệt lưu vết nhận, nhận diện khóa, áp dụng sự kiện và đối soát. Có thể giữ lịch sử nhận để thấy bốn lần, đồng thời ngăn cùng sự kiện tạo tác động hai lần. Cùng khóa nhưng nội dung khác là xung đột cần xử lý theo hợp đồng, không tự coi bản nào cũng là gửi trùng hợp lệ.

Cách cập nhật trạng thái cần dựa trên ngữ nghĩa sự kiện/thứ tự nguồn đã xác nhận. Không cập nhật lùi chỉ vì sự kiện cũ đến sau. Cũng không tự bỏ mọi sự kiện đến muộn nếu chúng chứa thông tin còn cần cho lịch sử hoặc phép tính khác.

Khi mới nhận `E1, E3, E3`, chưa thấy `E2` có thể do trễ. Muốn nghi thất lạc cần biết tập/khoảng sự kiện kỳ vọng từ nguồn và thời hạn chờ/đối soát đã thỏa thuận. Một mã rỗng trong bản nhận là lỗi dữ liệu khác với một sự kiện không bao giờ đến. Sau khi nhận đủ chuỗi ví dụ, không còn thiếu `E2` trong tập ba sự kiện kỳ vọng.

Đợt mở rộng sang nguồn khác phải kiểm tra lại hợp đồng mã, thứ tự, gửi lại, đối soát và trách nhiệm nguồn–đích. Kết quả ở `WB001` không tự chứng minh mọi vận đơn hoặc mọi nguồn.

## 12. Bài tập thực hành

Các đề bài ở mục này tách khỏi phần tự đối chiếu tại mục 13. Những con số và cấu hình mới trong bài tập tiếp tục là giả lập; không phải tiêu chí triển khai bắt buộc ngoài tình huống học.

### Bài 1 — Sửa cách chia MVP

Một nhóm đề xuất:

- bản 1 chọn trưởng bộ phận nếu dưới 20 triệu, giám đốc nếu từ 20 triệu;
- bản 2 mới thêm kiểm tra chứng từ;
- bản 3 mới kiểm tra tiền nguyên dương;
- dashboard và dữ liệu mốc cùng để sau pilot.

Nhóm muốn dùng từng bản cho phiếu thật tại một đơn vị. Hãy:

1. Nêu vì sao bản 1 chưa là một hành trình được phép dùng theo dữ kiện bài.
2. Viết lại phạm vi MVP cho một loại phiếu qua biểu mẫu, gồm kết quả cho tiền sai, thiếu chứng từ và đủ điều kiện.
3. Chọn hai thứ có thể để sau và một thứ về đo lường không thể lùi nếu phải đánh giá chờ/sai cấp.
4. Phân biệt thứ tự xây kỹ thuật với điều kiện đưa luồng vào sử dụng.

### Bài 2 — Thiết kế pilot có thể kết luận

Đề xuất giả lập: đơn vị A, 12 tài khoản, một loại phiếu, biểu mẫu, thời gian dự kiến bốn tuần. Người thiết kế muốn chỉ lấy phiếu đủ chứng từ dưới 20 triệu và có mặt hỗ trợ từng thao tác. Sau đó họ dự định báo “giải pháp sẵn sàng cho toàn bộ đơn vị”.

Hãy lập một thẻ pilot ngắn, có:

1. Một giả thuyết và phạm vi kết luận phù hợp.
2. Cách xem xét nhánh thiếu chứng từ và cấp giám đốc mà không tạo phiếu công việc thật chỉ để thử.
3. Các dữ liệu về hỗ trợ, chờ, cấp lần đầu và số chưa biết cần giữ.
4. Cách xử lý khi hết bốn tuần nhưng thiếu ca hoặc thiếu log.

Giải thích vì sao 12 tài khoản/bốn tuần không tự chứng minh đủ bằng chứng.

### Bài 3 — Đọc báo cáo và số đo

Một tập giả lập gồm 160 phiếu duy nhất: 10 sai tiền được chặn, 30 tiền hợp lệ thiếu chứng từ được trả bổ sung, 120 hợp lệ đủ chứng từ. Trong nhóm 120, có 118 phiếu có log cấp lần đầu; 3 sai và 115 đúng. Hai phiếu thiếu log chưa xác định cấp thực tế.

Một ví dụ chờ độc lập, cùng ngày/múi giờ:

- W1 vào hàng đợi 08:00, bắt đầu xử lý 08:30.
- W2 vào hàng đợi 08:10, được xác nhận chưa bắt đầu lúc báo cáo 11:00.

Hãy:

1. Tính tỷ lệ sai cấp quan sát được và độ bao phủ log, nêu rõ mẫu số.
2. Nhận xét câu “toàn bộ 120 phiếu chỉ sai 2.5%, đủ tốt để mở rộng”.
3. Tính hai đại lượng chờ có thể báo; giải thích vì sao không lấy trung bình `(30 + 0)/2`.
4. Đề xuất quyết định bước tiếp theo và bằng chứng còn cần, không tự tạo một ngưỡng chấp nhận sai cấp.

### Bài 4 — Viết hai thẻ đợt và kế hoạch chuyển tiếp

Giả lập pilot tại A đã có kết luận đủ điều kiện cho phạm vi được xét. Có hai ứng viên tiếp theo: thêm đơn vị B qua biểu mẫu và thêm kênh API. Chưa có bằng chứng danh mục chứng từ/vai trò của B giống A; API có khả năng gửi lại yêu cầu khi chưa nhận phản hồi.

Hãy đề xuất hai đợt hoặc một cách sắp xếp khác có giải thích. Với mỗi đợt, ghi câu hỏi mới, điều kiện trước mở, bằng chứng, người xác nhận theo vai trò và cách hỗ trợ. Bổ sung cách nhận diện phiếu đang mở, phiếu trả bổ sung và dữ liệu cần giữ khi chuyển phiên bản.

Nêu điều gì phải làm nếu quay lại bản trước sau khi đã tạo tác vụ; không giả định việc quay lại tự xóa tác động.

### Bài 5 — Tìm điều kiện không thể bỏ trong phạm vi nhỏ

Giải từng ca độc lập:

| Ca | Dữ kiện | Yêu cầu |
|---|---|---|
| Hoàn tiền | đơn hàng 900000 đồng; hai lần hoàn 300000 và 200000; yêu cầu thứ hai gửi trùng | tính kết quả mong đợi, nêu cơ chế tối thiểu nếu MVP nhận gửi lại |
| Fit-Gap | so sánh hai phương án CRM trên cùng nhu cầu; chưa có kết quả đáp ứng | chọn phạm vi học nhỏ và giới hạn kết luận; có kết luận phương án thắng được không? |
| Nhà cung cấp | ba hồ sơ độc lập; giả lập hai hồ sơ đã chứng minh đủ điều kiện, một chưa chứng minh | xác định tập được chấm và lý do không dùng tổng điểm để bù |
| API giao hàng | cùng WB001 nhận E1, E3, E3, E2; giả lập nguồn xác nhận thứ tự E1 → E2 → E3 | đếm lần nhận/khóa duy nhất, phân biệt muộn/trùng và điều kiện nghi thất lạc |

Với mỗi ca, đề xuất một chiều có thể thu hẹp trong MVP và một bằng chứng cần thêm trước mở rộng.

## 13. Tự đối chiếu

### Bài 1

Bản 1 có thể chọn cấp khi tiền sai hoặc chưa đủ chứng từ. Điều đó trái thứ tự bắt buộc, kể cả nếu nó hoạt động đúng cho một số phiếu đủ điều kiện. Bản chưa hoàn chỉnh có thể dùng trong môi trường phát triển/thử đúng mục đích, chưa đủ cho phạm vi công việc thật đã nêu.

Một phạm vi phù hợp: một đơn vị, một loại phiếu, danh mục đã xác nhận, biểu mẫu; kiểm tra tiền nguyên dương trước; tiền sai dừng tại kết quả sai tiền; tiền hợp lệ thiếu chứng từ trả bổ sung; đủ mới chọn cấp dưới/từ 20 triệu; có người nhận việc, trạng thái, gửi lại, hỗ trợ và dấu vết. Dữ kiện chứng từ chưa rõ cần cách xác minh đã được xác nhận, chưa chọn mặc định.

Có thể để sau dashboard nâng cao và thêm đơn vị nếu báo cáo tối thiểu đã dùng được. Không lùi mốc vào hàng đợi/bắt đầu xử lý hoặc cấp lần đầu nếu đây là dữ liệu cần để trả lời câu hỏi pilot. Thứ tự task trong đội có thể khác, nhưng khi sử dụng phải có hành trình đáp ứng đầy đủ điều kiện trong phạm vi.

### Bài 2

Một giả thuyết phù hợp có thể là “người nộp hiểu kết quả tiếp nhận và người xử lý nhận đúng việc tại A qua biểu mẫu, với mức hỗ trợ được ghi nhận”. Cần ghi loại phiếu, danh mục, vai trò, điều kiện nhận, cách bàn giao ngoài phạm vi, phép đo và trách nhiệm.

Nếu pilot chỉ quan sát nhóm đủ chứng từ dưới 20 triệu, kết luận cũng chỉ trong nhóm đó và điều kiện hỗ trợ đã cung cấp. Muốn kiểm tra toàn quy tắc trong phạm vi, cần ca tiền sai, thiếu chứng từ, hai cấp và biên; dùng dữ liệu thử được xác nhận ở môi trường thích hợp để bổ sung ca không xuất hiện tự nhiên, phân biệt với bằng chứng dùng thật.

Ghi việc người hỗ trợ làm thay, công sức, lỗi sửa thủ công, mốc chờ, cấp lần đầu, log thiếu, trạng thái còn mở và phiên bản. Hết thời gian mà thiếu dữ liệu thì có thể “chưa đủ kết luận”; chọn công việc bổ sung có mục tiêu hoặc xem lại thiết kế, không tự công bố thành công và cũng không kéo dài không có câu hỏi.

Số tài khoản không bằng số người dùng thực; số tuần không đảm bảo có đúng tình huống, lượng hồ sơ hoặc khả năng tự vận hành. Cần nhìn vào bằng chứng cho giả thuyết và mức khác biệt của phạm vi muốn mở.

### Bài 3

- Sai cấp quan sát được: `3/118 × 100% ≈ 2.54%` trên tập đủ log cấp lần đầu.
- Độ bao phủ log: `118/120 × 100% ≈ 98.33%` trên tập hợp lệ đủ chứng từ.
- Hai phiếu còn lại chưa rõ, nên chưa tính được tỷ lệ sai cấp toàn tập 120. Không coi hai phiếu đó đúng; 10 sai tiền và 30 thiếu chứng từ thuộc các kết quả tiếp nhận riêng.
- W1 có chờ đã kết thúc 30 phút. W2 có tuổi hàng đợi mở 170 phút tại 11:00, chưa có chờ đã kết thúc. Gán W2 bằng 0 sẽ báo sai; trung bình chờ đã kết thúc của một ca đã bắt đầu hiện là 30 phút, phải kèm số ca và báo riêng ca mở.

Câu báo “đủ tốt để mở” vừa dùng sai mẫu số toàn tập, vừa tự đặt ý nghĩa chấp nhận cho tỷ lệ. Đề xuất chưa mở đợt mới, đối soát hai log thiếu, xác minh ba sai cấp và phạm vi ảnh hưởng, xử lý nguyên nhân và kiểm tra phần liên quan. Quyết định đối với hồ sơ đang mở và phạm vi hiện tại phải có người có trách nhiệm, không suy ra tự động tắt hoặc tiếp tục mọi thứ.

Ngay cả sau khi xử lý, cần xem bằng chứng và năng lực của đợt kế tiếp. Kết quả ở A không tự chứng minh B hoặc API.

### Bài 4

Một phương án hợp lý là thêm B qua biểu mẫu trước, rồi API; phương án khác có thể phù hợp nếu phụ thuộc và nhu cầu khác. Chất lượng nằm ở lý do, sự khác biệt và bằng chứng, không ở việc trùng đúng thứ tự bảng mục 8.

Với B, xác minh loại phiếu, danh mục chứng từ, vai trò, lịch nhận việc và hỗ trợ; không giả định tương đương. Giữ quy tắc tiền/chứng từ/ngưỡng; có ca và log của B, người nhận trách nhiệm và giới hạn lưu lượng theo năng lực đã xác nhận.

Với API, cần hợp đồng kiểu/đơn vị tiền, ý nghĩa chứng từ, định danh và gửi lại, trạng thái lỗi, ánh xạ vai trò, tác vụ và mốc đo. Kiểm tra dữ liệu qua chính kênh, gồm phản hồi chưa rõ/gửi lại và không tạo việc trùng theo thiết kế. Nếu API là điều kiện cho giá trị trước đó, có thể cần đổi thứ tự, đồng thời điều chỉnh phạm vi kế hoạch.

Chuyển tiếp cần danh sách hồ sơ đang mở, mã ổn định hoặc liên kết rõ, lần nộp, dữ liệu/phiên bản áp dụng, cấp lần đầu, hàng đợi và người chịu trách nhiệm. Quy tắc chọn phiên bản cần xác nhận; không ép tất cả sang bản mới hoặc tự reset mốc chờ.

Khi quay lại bản trước, đối soát các tác vụ/thông báo/trạng thái đã phát sinh. Có người quyết định cách giữ, sửa, thu hồi hoặc bàn giao trong quyền được giao, có bằng chứng. Không thể dựa riêng vào việc phục hồi mã để nói dữ liệu và công việc đã trở lại như cũ.

### Bài 5

| Ca | Tự đối chiếu kết quả và phạm vi |
|---|---|
| Hoàn tiền | hai lần hoàn hợp lệ tổng 500000, còn 400000 đồng; gửi trùng yêu cầu thứ hai không tạo lần hoàn thứ ba. Có thể giới hạn một kênh, nhưng kênh đó có gửi lại thì phải nhận diện cùng yêu cầu và xử lý kết quả theo hợp đồng. Trước thêm kênh, kiểm tra ý nghĩa khóa, trạng thái và đối soát xuyên kênh. |
| Fit-Gap | chỉ hai phương án CRM; có thể giới hạn một hành trình và tập yêu cầu đã chọn, so bằng chứng cùng chuẩn. Chưa có dữ liệu đáp ứng thì chưa chọn bên thắng. Trước mở thêm hành trình/tích hợp, xác minh khoảng trống và công việc phát sinh; không ghép hồ sơ NCC vào phép so này. |
| Nhà cung cấp | chỉ hai hồ sơ đã chứng minh đủ điều kiện được vào bước chấm ở lần xét giả lập; hồ sơ chưa chứng minh bị loại trước điểm. Giá hoặc điểm khác không bù điều kiện bắt buộc. Có thể thử công cụ bằng hồ sơ giả lập, nhưng cần bằng chứng thực và trách nhiệm trước dùng cho quyết định thực tế. Chưa có điểm thì chưa xếp hai bên còn lại. |
| API giao hàng | 4 lần nhận, 3 khóa duy nhất theo vận đơn + mã sự kiện; E3 trùng, E2 muộn theo giả định nguồn. Có thể giới hạn một nguồn, nhưng cần kiểm tra thứ tự/ngữ nghĩa, nhận diện trùng và đối soát trong nguồn đó. Chưa thấy E2 ngay sau E3 chưa đủ gọi mất; cần kỳ vọng từ nguồn và thời hạn đối soát đã thỏa thuận. Trước thêm nguồn, kiểm tra lại hợp đồng và trách nhiệm. |

## 14. Những lỗi làm roadmap mất giá trị quyết định

| Lỗi | Cách sửa |
|---|---|
| Gọi mọi bản ít tính năng là MVP | ghi kết quả/giả thuyết và bằng chứng mà phạm vi đó thực sự tạo được |
| Chia tiền, chứng từ và cấp thành các bản dùng thật riêng | giữ toàn hành trình bắt buộc; giảm đơn vị, loại hoặc kênh phù hợp |
| Dùng chữ pilot để bỏ quyền, hỗ trợ hoặc chất lượng | xác định điều kiện cần cho mức sử dụng thật và người chịu trách nhiệm |
| Chỉ chọn ca thuận lợi rồi suy ra mọi phạm vi | ghi rõ giới hạn; bổ sung ca/bằng chứng cho bất định còn thiếu |
| Coi hết thời gian là tự mở đợt mới | xem lại điều kiện, dữ liệu, vấn đề và năng lực theo phạm vi đợt |
| Báo log thiếu là đúng, chờ chưa kết thúc là 0 | giữ số chưa biết, độ bao phủ và tuổi mở riêng |
| Giấu việc hỗ trợ/sửa tay | đưa công sức vào kết quả, chi phí và khả năng bàn giao |
| Thêm đơn vị hoặc nguồn mà không kiểm tra khác biệt | đặt giả thuyết và điều kiện mới cho chiều đang tăng |
| Quay lại mã rồi bỏ qua tác vụ đã tạo | đối soát tác động và xử lý hồ sơ theo trách nhiệm/ quyền đã xác nhận |
| Đánh dấu hoàn thành khi đã giao tính năng | theo dõi hành vi, kết quả, chất lượng dữ liệu và điều kiện mở rộng tiếp |

Một roadmap hữu ích nối được từng đợt với câu hỏi cần trả lời, phạm vi có thể dùng, điều kiện phải giữ, bằng chứng sẽ thu và người chịu trách nhiệm cho quyết định. Kế hoạch có thể thay đổi khi học thêm; quy tắc áp dụng và giới hạn của bằng chứng cần được giữ rõ qua mỗi lần thay đổi.
