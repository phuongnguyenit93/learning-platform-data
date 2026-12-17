# Ngày hiệu lực của kết quả được công nhận

> **Trọng tâm bài học:** Xác định ngày một kết quả công nhận được phép dùng cho người học, chương trình theo khóa và sự kiện đào tạo cụ thể. **Nguyên tắc cốt lõi:** Luôn tách ngày hiệu lực với ngày hệ thống biết quyết định; chỉ sử dụng trong phạm vi quyết định và phiên bản chính sách của đúng cơ sở, không tự viết lại giao dịch đã chốt.

## Mục tiêu học tập

- Phân biệt ngày hoàn thành nguồn, ngày quyết định, ngày hiệu lực, thời điểm ghi nhận và mốc chốt nghiệp vụ.
- Kiểm chứng một kết quả công nhận có được dùng tại một sự kiện theo chương trình áp dụng cho khóa và chính sách của cơ sở hay không.
- Thiết kế đầu ra giải thích được căn cứ, hai trục thời gian và phạm vi sử dụng kết quả.
- Xử lý quyết định hồi tố, quyết định có hiệu lực tương lai và dữ liệu nhập muộn mà không sửa ngầm lịch sử.
- Đánh giá tác động tới tiên quyết, lần đăng ký, lần xét và kết quả đã sử dụng khi có sửa đổi hoặc thu hồi.

## 1. Vấn đề nghiệp vụ cần giải quyết

Một sinh viên đã hoàn thành học phần tại cơ sở khác vào tháng 6, nộp hồ sơ vào tháng 8 và được cơ sở tiếp nhận ban hành quyết định công nhận vào tháng 9. Ba mốc này không tự động trả lời được câu hỏi: **từ lúc nào sinh viên được dùng kết quả đó để đáp ứng điều kiện học tiếp hoặc tích lũy cho chương trình đang theo học?**

Ngày hiệu lực là mốc làm cho một kết quả công nhận bắt đầu có giá trị nghiệp vụ, trong phạm vi được quyết định và chính sách cho phép. Nó không mặc nhiên là ngày sinh viên học xong, ngày nhận hồ sơ, ngày ký quyết định hay ngày cán bộ nhập dữ liệu.

Trong quản lý đào tạo từ tuyển sinh đến tốt nghiệp, cùng một kết quả có thể ảnh hưởng đến:

- Điều kiện đăng ký học phần có tiên quyết.
- Nghĩa vụ phải học một học phần trong chương trình đích.
- Tổng tín chỉ được tính vào tiến độ hoặc điều kiện xét tốt nghiệp.
- Bảng điểm, báo cáo và các đợt xét đã chốt.
- Việc điều chỉnh một lần đăng ký đang tồn tại sau khi có quyết định công nhận.

Vì vậy, phân tích ngày hiệu lực phải trả lời đồng thời ba câu hỏi:

> Kết quả nào có giá trị, cho người học nào và chương trình nào, tại thời điểm nào, theo chính sách của cơ sở nào?

Bài học này thuộc phạm vi **BUSINESS_DOMAIN_EDUCATION**, tập trung vào nghiệp vụ công nhận tín chỉ. Các mã cơ sở, chính sách và tình huống dưới đây đều là giả định để phân tích, không phải quy định chung áp dụng cho mọi cơ sở giáo dục.

## 2. Xác định đúng đối tượng mang ngày hiệu lực

### 2.1. Ngày hiệu lực thuộc kết quả công nhận tại cơ sở tiếp nhận

Kết quả gốc chứng minh người học đã đạt một kết quả học tập ở nguồn. Kết quả công nhận thể hiện cơ sở tiếp nhận chấp nhận dùng bằng chứng đó cho một mục tiêu đào tạo cụ thể.

Ví dụ:

- Kết quả nguồn: sinh viên SV24018 đạt học phần Toán rời rạc, 3 tín chỉ, tại cơ sở GD-B.
- Kết quả công nhận: cơ sở GD-A chấp nhận kết quả đó cho học phần đích CS120 trong chương trình CNTT-2026.
- Ngày hiệu lực: từ ngày được xác định trong quyết định, SV24018 có thể dùng kết quả này theo những mục đích GD-A cho phép.

Không nên chỉ ghi một ngày trên hồ sơ tổng rồi áp dụng ngầm cho mọi học phần. Một quyết định có thể có nhiều dòng công nhận, trong đó một số dòng có ngày hiệu lực hoặc phạm vi khác nhau. Nếu nghiệp vụ cho phép khác biệt, mỗi dòng phải có ngày hiệu lực riêng hoặc kế thừa rõ ràng từ quyết định.

### 2.2. Không trộn các khái niệm đào tạo

| Đối tượng | Ý nghĩa trong bài toán ngày hiệu lực |
|---|---|
| Học phần | Đơn vị kiến thức thuộc danh mục; kết quả được ánh xạ tới mã và phiên bản học phần đích |
| Lớp học phần | Một lần tổ chức giảng dạy trong một kỳ; có lịch, giảng viên và chỉ tiêu |
| Kỳ học | Đơn vị thời gian đào tạo của cơ sở; không phải bản thân một ngày hiệu lực |
| Lần đăng ký | Một giao dịch sinh viên đăng ký học phần hoặc lớp học phần; có thời điểm và trạng thái riêng |
| Lần thi | Một lần đánh giá gắn với quy trình thi; không được tự sinh chỉ vì có công nhận tín chỉ |
| Kết quả công nhận | Sự chấp thuận có phạm vi, căn cứ và hiệu lực đối với kết quả nguồn |
| Lần xét | Một đợt đánh giá tiến độ hoặc tốt nghiệp, có mốc chốt và dữ liệu được sử dụng |

Công nhận học phần CS120 không đồng nghĩa sinh viên đã học lớp CS120-01, đã có một lần đăng ký tại GD-A hoặc đã dự thi ở GD-A. Nếu cần hiển thị trên bảng điểm, đó là cách trình bày kết quả công nhận, không phải lý do tạo lịch sử học và thi không có thật.

## 3. Tách các mốc thời gian

### 3.1. Các mốc cần làm rõ với phòng đào tạo

| Mốc | Câu hỏi nó trả lời | Không được mặc định |
|---|---|---|
| Ngày hoàn thành kết quả nguồn | Người học đạt kết quả ở nguồn khi nào? | Không tự là ngày được công nhận tại cơ sở đích |
| Ngày tiếp nhận hồ sơ | Cơ sở đã nhận đề nghị và bằng chứng khi nào? | Không tự phát sinh quyền sử dụng kết quả |
| Ngày phê duyệt hoặc ban hành quyết định | Người có thẩm quyền chấp thuận khi nào? | Không nhất thiết trùng ngày bắt đầu hiệu lực |
| Ngày bắt đầu hiệu lực | Từ khi nào kết quả có giá trị trong phạm vi được công nhận? | Không thay được trạng thái phê duyệt |
| Mốc kết thúc hiệu lực, nếu có | Từ mốc nào kết quả không còn được áp dụng cho các sự kiện thuộc phạm vi đó? | Không mặc định mọi kết quả đều có hạn dùng |
| Thời điểm ghi nhận vào hệ thống | Hệ thống biết phiên bản thông tin này từ khi nào? | Không được sửa thành ngày hiệu lực để che việc nhập muộn |
| Mốc chốt của một nghiệp vụ | Đợt đăng ký, xét tiến độ hoặc xét tốt nghiệp dùng dữ liệu tới đâu? | Không tự bằng ngày chạy báo cáo |

Ngày chứng từ, thời điểm xác thực hồ sơ và ngày thông báo cho sinh viên cũng có thể cần lưu khi chính sách gắn quyền hoặc thời hạn xử lý với chúng. Không thay thế các mốc này bằng ngày tạo bản ghi.

### 3.2. Hai trục thời gian khác nhau

Cần phân biệt:

1. **Thời gian có giá trị nghiệp vụ:** quyết định nói kết quả được áp dụng từ khi nào.
2. **Thời gian hệ thống biết thông tin:** phiên bản quyết định được ghi nhận, xác thực và có thể sử dụng trong hệ thống từ khi nào.

Một quyết định ban hành ngày 15/09 có thể cho hiệu lực từ 01/09 nếu chính sách của cơ sở cho phép và quyết định ghi rõ. Nếu được nhập ngày 16/09 thì:

- Lịch sử nghiệp vụ có thể ghi nhận hiệu lực từ 01/09.
- Hệ thống không thể khẳng định rằng tại ngày 05/09 nó đã biết quyết định đó.
- Các kết quả kiểm tra ngày 05/09 không tự bị sửa lại như thể quyết định đã có mặt khi xử lý.

Khi xem báo cáo, phải nói rõ đang hỏi:

- “Với thông tin hiện có, kết quả có giá trị tại ngày 05/09 không?”
- Hay “Vào ngày 05/09, hệ thống đã biết và sử dụng những kết quả nào?”

Hai câu hỏi có thể cho đáp án khác nhau mà không mâu thuẫn.

### 3.3. Ngày, giờ và kỳ học không thay thế cho nhau

Nếu quyết định ghi theo ngày, cơ sở cần quy ước ngày hiệu lực bắt đầu lúc nào và theo múi giờ nào. Trong các ví dụ của bài, ngày bắt đầu được hiểu là 00:00 theo múi giờ cơ sở GD-A; đây là quy ước giả định của tình huống.

Nếu dùng khoảng hiệu lực, có thể thống nhất:

```text
[ngay_bat_dau, moc_ket_thuc)
```

Mốc bắt đầu được tính, mốc kết thúc không được tính. Nếu quyết định chỉ ghi “có giá trị đến hết ngày 30/09”, cần chuyển nghĩa nghiệp vụ đó thành mốc kết thúc đầu ngày 01/10 theo quy ước đã thống nhất, không vô tình loại cả ngày 30/09.

Nếu chính sách nói “áp dụng từ kỳ 1 năm học 2026–2027”, phải tham chiếu kỳ của đúng cơ sở, xác định sự kiện nào trong kỳ được áp dụng và cách xử lý các giao dịch trước ngày bắt đầu kỳ. Không tự lấy ngày đầu kỳ để thay cho toàn bộ điều khoản còn chưa rõ.

## 4. Gắn hiệu lực với cơ sở và phiên bản chính sách

### 4.1. Không có một quy tắc ngày hiệu lực dùng cho mọi cơ sở

Những cách xác định sau đều có thể xuất hiện trong một chính sách giả định:

| Cách xác định | Điều cần phân tích |
|---|---|
| Có hiệu lực ngay khi quyết định được ban hành | Mốc ban hành nào được xem là chính thức; cần điều kiện công bố hay không |
| Có hiệu lực vào ngày ghi trong quyết định | Ngày đó có được sớm hơn ngày ký hoặc muộn hơn ngày ký không |
| Có hiệu lực từ một kỳ được chỉ định | Phạm vi kỳ, chương trình và sự kiện đào tạo nào được bao phủ |
| Có hiệu lực sau khi đáp ứng điều kiện bổ sung | Ai xác nhận điều kiện, mốc xác nhận nào kích hoạt hiệu lực |
| Được áp dụng hồi tố trong phạm vi được cho phép | Phải xác định đối tượng, thời gian và các nghiệp vụ được xét lại |

Những lựa chọn này là nội dung cần xác nhận từ chính sách của cơ sở, không phải các tùy chọn để hệ thống tự quyết.

### 4.2. Lưu căn cứ đủ để giải thích quyết định sau này

Một kết quả công nhận cần xác định ít nhất:

- Cơ sở tiếp nhận và đơn vị có thẩm quyền ra quyết định.
- Người học, hồ sơ học tập hoặc chương trình đích chịu tác động.
- Học phần đích và phiên bản chương trình hoặc danh mục học phần liên quan.
- Bằng chứng nguồn và nguồn cấp kết quả.
- Số hoặc mã quyết định, dòng quyết định và ngày ban hành.
- Mã, phiên bản chính sách; điều khoản về ngày hiệu lực và phạm vi áp dụng.
- Ngày bắt đầu hiệu lực, mốc kết thúc nếu có, điều kiện kèm theo.
- Quan hệ với quyết định sửa đổi, thay thế hoặc thu hồi nếu phát sinh.

Cùng một cơ sở có thể có quy định khác nhau theo trình độ đào tạo, chương trình, khóa tuyển sinh hoặc cơ sở thành viên. Không chỉ dựa vào tên trường để chọn chính sách.

### 4.3. Chọn phiên bản chính sách là một quyết định nghiệp vụ

Giả sử GD-A có:

- **CN-2026.1:** áp dụng cho hồ sơ tiếp nhận trước ngày 01/10/2026.
- **CN-2026.2:** áp dụng cho hồ sơ tiếp nhận từ ngày 01/10/2026.
- Điều khoản chuyển tiếp cho phép một nhóm hồ sơ đang xử lý tiếp tục theo CN-2026.1.

Hồ sơ nhận ngày 25/09, duyệt ngày 05/10 không mặc nhiên chuyển sang CN-2026.2. Cần áp dụng tiêu chí tiếp nhận và điều khoản chuyển tiếp đã nêu. Đây chỉ là quy tắc của ví dụ; một cơ sở khác có thể chọn ngày ban hành hoặc khóa tuyển sinh làm căn cứ.

Không chọn phiên bản mới nhất tại thời điểm chạy báo cáo để tính lại toàn bộ lịch sử. Cũng không lấy ngày hiệu lực kết quả làm căn cứ duy nhất chọn phiên bản chính sách nếu chính sách không quy định như vậy.

Phải tách:

- **Hiệu lực của chính sách:** văn bản hoặc phiên bản nào điều chỉnh trường hợp.
- **Hiệu lực của kết quả công nhận:** quyền sử dụng kết quả cụ thể bắt đầu và kết thúc khi nào.

## 5. Trạng thái phê duyệt khác với trạng thái hiệu lực

Một hồ sơ được phê duyệt chưa chắc đã có hiệu lực ngay. Một kết quả từng có hiệu lực cũng có thể đang chịu một quyết định điều chỉnh mới.

| Tình trạng | Ví dụ | Cách hiểu |
|---|---|---|
| Đang thẩm định | Chưa có quyết định | Chưa có kết quả công nhận đủ căn cứ để sử dụng |
| Đã phê duyệt, chưa đến ngày hiệu lực | Ký 15/08, hiệu lực 01/09 | Có quyết định nhưng chưa được dùng cho sự kiện ngày 20/08 |
| Đang có hiệu lực | Đã qua ngày bắt đầu, chưa có giới hạn ngăn áp dụng | Có thể xét sử dụng, nhưng vẫn phải đúng mục đích và phạm vi |
| Đã qua mốc kết thúc được quy định | Hiệu lực chỉ cho một giai đoạn cụ thể | Không dùng cho sự kiện sau mốc đó theo phạm vi đã kết thúc |
| Có quyết định thay thế hoặc thu hồi | Một phần kết quả không còn được chấp nhận từ mốc xác định | Áp dụng phiên bản quyết định tương ứng, giữ lịch sử cũ |

“Đang có hiệu lực” nên được xác định theo thời điểm đang xét, không chỉ là một nhãn cập nhật thủ công hằng ngày. Nếu lưu nhãn để phục vụ vận hành, nhãn đó không được thay thế các mốc và căn cứ gốc.

Không tự đặt ngày kết thúc cho mọi kết quả công nhận. Hạn nộp hồ sơ, độ mới chấp nhận được của kết quả nguồn và thời gian hiệu lực của kết quả đã được công nhận là ba vấn đề khác nhau.

Ví dụ: quy định chỉ tiếp nhận kết quả nguồn được hoàn thành trong một khoảng thời gian nhất định là điều kiện xét hồ sơ. Nó không tự có nghĩa rằng sau khi được công nhận, tín chỉ sẽ biến mất đúng vào ngày kết quả nguồn vượt quá khoảng thời gian đó.

## 6. Quyết định kết quả có được dùng tại một sự kiện hay không

### 6.1. Không chỉ so sánh hai ngày

Để dùng kết quả công nhận tại một sự kiện đào tạo, cần kiểm tra:

1. Đúng người học và đúng hồ sơ hoặc chương trình đích.
2. Đúng học phần, phiên bản hoặc nhóm yêu cầu đã được công nhận.
3. Quyết định đã được xác thực và có trạng thái cho phép sử dụng.
4. Thời điểm nghiệp vụ thuộc khoảng hiệu lực áp dụng.
5. Mục đích sử dụng nằm trong phạm vi công nhận.
6. Phiên bản chính sách và điều khoản chuyển tiếp đã được xác định.
7. Không có quyết định thay thế, hạn chế hoặc thu hồi có giá trị tại thời điểm đó.
8. Đáp ứng quy tắc về mốc chốt, dữ liệu được biết và quyền xét lại của nghiệp vụ đang thực hiện.
9. Không cộng trùng cùng một phần kết quả vào yêu cầu tích lũy mà chính sách không cho phép tính nhiều lần.

Một kết quả có thể được dùng để đáp ứng nghĩa vụ hoàn thành học phần nhưng không được quy đổi thành điểm tính trung bình, tùy chính sách. Ngày hiệu lực không tự mở rộng mục đích công nhận.

### 6.2. Khung đánh giá nghiệp vụ

```text
Đánh giá sử dụng kết quả công nhận:
  - Chọn người học, chương trình và yêu cầu cần đáp ứng.
  - Xác định loại sự kiện và thời điểm nghiệp vụ.
  - Xác định mốc dữ liệu được dùng hoặc phiên bản hồ sơ đã chốt.
  - Chọn phiên bản quyết định và chính sách có căn cứ.
  - Kiểm tra phạm vi, hiệu lực và điều kiện kèm theo.
  - Trả kết luận cùng lý do và phiên bản căn cứ.

Kết luận có thể là:
  ĐƯỢC_DÙNG
  CHƯA_ĐẾN_NGÀY_HIỆU_LỰC
  NGOÀI_PHẠM_VI
  CHƯA_ĐỦ_CĂN_CỨ
  ĐÃ_BỊ_THAY_THẾ_HOẶC_THU_HỒI
  CẦN_XÉT_LẠI_THEO_THỦ_TỤC
```

Đây là khung suy luận nghiệp vụ, không phải thuật toán thay thế quy định của cơ sở. Các điều kiện bắt buộc và thứ tự ưu tiên phải được cụ thể hóa cho từng chính sách.

### 6.3. Sơ đồ kiểm tra quyền sử dụng

```mermaid
flowchart TD
    A["Sự kiện: người học, chương trình theo khóa và thời điểm"] --> B["Chọn chính sách, quyết định và chế độ dữ liệu"]
    B --> C{"Đúng phạm vi và có căn cứ đã xác thực?"}
    C -->|Không| D["Chưa đủ căn cứ hoặc ngoài phạm vi"]
    C -->|Có| E{"Thời điểm thuộc khoảng hiệu lực?"}
    E -->|Không| F["Chưa đến hiệu lực hoặc đã ngoài khoảng"]
    E -->|Có| G{"Bản chốt hoặc giao dịch cũ cần xét lại?"}
    G -->|Có| H["Tiếp nhận thủ tục xét lại; giữ kết luận cũ"]
    G -->|Không| I["Cho dùng kết quả cho mục đích được công nhận"]
    H --> J{"Được phê duyệt dùng trong lần xét lại?"}
    J -->|Không| L["Giữ kết luận cũ; ghi lý do hoặc chờ xử lý"]
    J -->|Có| I
    I --> K["Kiểm tra tiếp điều kiện riêng của nghiệp vụ"]
```

Sơ đồ không cấp suất lớp hay thay thế quy trình xét tốt nghiệp. Ở bước chọn chế độ dữ liệu, một yêu cầu tái hiện giao dịch cũ phải dùng đúng bản đã biết hoặc bản chốt; một đánh giá nhìn lại bằng thông tin hiện có phải ghi rõ đó là đánh giá mới.

## 7. Tác động theo các nghiệp vụ đào tạo

### 7.1. Đăng ký học phần có tiên quyết

Cần xác định cơ sở kiểm tra tiên quyết tại:

- Thời điểm sinh viên gửi yêu cầu đăng ký.
- Thời điểm xác nhận đăng ký.
- Một mốc chốt trước khi lớp học phần bắt đầu.
- Hay nhiều mốc với quy tắc giữ chỗ và kiểm tra lại khác nhau.

Nếu GD-A kiểm tra tại thời điểm xác nhận đăng ký thì quyết định có hiệu lực sau thời điểm đó không tự làm một lần đăng ký trước đây đủ điều kiện. Cần quy trình xét lại hoặc tạo yêu cầu đăng ký mới, tùy quy định.

Ngược lại, nếu cơ sở cho phép đăng ký có điều kiện và yêu cầu hoàn tất công nhận trước mốc chốt, hệ thống phải biểu diễn đúng điều kiện đang chờ. Không được hiển thị như thể tín chỉ đã chính thức được công nhận.

### 7.2. Người học đã có một lần đăng ký học phần đích

Sinh viên có thể đăng ký CS120 trước khi kết quả công nhận CS120 có hiệu lực. Khi quyết định có hiệu lực:

- Không tự biến lần đăng ký đó thành một lần “đã học đạt”.
- Không tự hủy lớp học phần hoặc xóa tên sinh viên khỏi lịch sử.
- Xác định có được rút hoặc hủy lần đăng ký hay không, theo thủ tục và thời hạn riêng.
- Xác định kết quả nào được dùng nếu sinh viên vẫn học hoặc đã có kết quả tại cơ sở đích.
- Không suy ra quyền hoàn học phí chỉ từ ngày hiệu lực công nhận.

Ngày hiệu lực là đầu vào cho các quyết định này, không phải quyền tự động thực hiện tất cả thay đổi.

### 7.3. Tích lũy và xét tốt nghiệp

Cần tách thời điểm người học đã hoàn thành một yêu cầu về mặt nghiệp vụ với thời điểm cơ sở chốt hồ sơ cho một đợt xét.

Ví dụ: kết quả có hiệu lực trước ngày chốt nhưng được nhập sau ngày chốt có thể cần bổ sung hồ sơ hoặc xin xét lại. Không tự đưa sinh viên vào danh sách tốt nghiệp đã ban hành.

Khi xét lại được phép:

- Xác định đợt xét nào được mở lại hoặc bổ sung.
- Ghi căn cứ cho việc tiếp nhận dữ liệu muộn.
- Lưu kết luận cũ và kết luận điều chỉnh.
- Xác định các văn bản, bảng điểm hoặc báo cáo nào cần phát hành lại.

Không mặc định ngày hiệu lực công nhận cũng là ngày tốt nghiệp hoặc ngày cấp bằng. Những mốc đó có quy trình và quyết định riêng.

### 7.4. Bảng điểm và báo cáo

Một bảng điểm nên phân biệt kết quả được công nhận với kết quả thi tại cơ sở. Việc in theo kỳ nào, có hiển thị ngày quyết định hay không và có tính vào điểm trung bình hay không phải theo chính sách đã xác định.

Báo cáo lịch sử nên ghi rõ chế độ dữ liệu:

- Theo quyết định và thông tin hiện có cho thời điểm nghiệp vụ quá khứ.
- Theo dữ liệu đã được biết khi lập báo cáo ban đầu.
- Theo bản chốt hoặc phiên bản báo cáo đã phát hành.

Nếu chỉ đổi truy vấn sang ngày hiện tại, số tín chỉ lịch sử có thể thay đổi mà người đọc không hiểu nguyên nhân.

### 7.5. Không dùng ngày hiệu lực để bỏ qua các kiểm tra khác

Khi rà soát, phải lấy chương trình áp dụng cho **khóa của người học**, không lấy chương trình mới nhất của danh mục. Các kiểm tra dưới đây vẫn độc lập với việc kết quả công nhận đã có hiệu lực:

| Tình huống | Điều ngày hiệu lực có thể xác nhận | Điều phải kiểm tra riêng theo chính sách cơ sở |
|---|---|---|
| Tiên quyết | CS120 được phép dùng tại mốc kiểm tra của CS220 | Quan hệ tiên quyết trong đúng bản chương trình theo khóa, mức đạt và phạm vi công nhận |
| Trùng lịch | Kết quả đã đủ căn cứ cho tiên quyết | Lịch của lớp học phần, loại buổi được kiểm tra và quy tắc chấp nhận xung đột |
| Tranh suất cuối | Hai người đều có thể đủ điều kiện học thuật | Quy tắc ưu tiên, thời điểm xác nhận và bảo đảm chỉ cấp suất một lần |
| Danh sách chờ | Người chờ có thể đã đáp ứng tiên quyết | Điều kiện vào danh sách, thứ tự và việc kiểm tra lại khi có suất |
| Học lại | Nghĩa vụ học phần có thể đã được đáp ứng | Xử lý lần đăng ký đang tồn tại, thời hạn rút, tính điểm và học phí |
| Phúc khảo kết quả nguồn | Có thể phát sinh bằng chứng cần rà soát | Kết luận phúc khảo, quyết định sửa công nhận và ngày hiệu lực mới; không lấy ngày nộp phúc khảo để tự đổi hiệu lực |

## 8. Sản phẩm mẫu: hiệu lực hồi tố nhưng dữ liệu đến muộn

### 8.1. Dữ kiện

Tất cả dữ kiện thuộc một tình huống giả định tại **GD-A**:

| Thuộc tính | Giá trị |
|---|---|
| Người học | SV24018, chương trình CNTT-2026 |
| Chương trình theo khóa | CNTT-2026 là bản áp dụng cho khóa 2026 tại GD-A trong tình huống này |
| Kết quả nguồn | Học phần tại GD-B, hoàn thành ngày 20/06/2026 |
| Học phần được công nhận tại GD-A | CS120, 3 tín chỉ |
| Học phần muốn đăng ký | CS220, có tiên quyết là hoàn thành CS120 |
| Lớp học phần muốn vào | CS220-01, kỳ K1-2026 của GD-A |
| Ngày tiếp nhận hồ sơ | 20/08/2026 |
| Ngày ban hành quyết định | 15/09/2026 |
| Ngày bắt đầu hiệu lực ghi trong quyết định | 01/09/2026 |
| Thời điểm quyết định được xác thực và nhập hệ thống | 16/09/2026 lúc 10:00 |
| Ngày yêu cầu đăng ký CS220-01 lần đầu | 05/09/2026 |
| Mốc chốt đợt xét tiến độ | Hết ngày 10/09/2026 |
| Mốc đóng đăng ký lớp CS220-01 | Hết ngày 18/09/2026 |

Chính sách giả định **GD-A/CN-2026.1** áp dụng cho hồ sơ này và quy định:

1. Cho phép ngày hiệu lực sớm hơn ngày ban hành nếu được ghi rõ trong quyết định có thẩm quyền.
2. Kết quả CS120 này được dùng để đáp ứng nghĩa vụ học phần và điều kiện tiên quyết; không quy đổi thành điểm tính trung bình.
3. Đăng ký được kiểm tra khi xác nhận, dựa trên các quyết định đã được xác thực trong hệ thống.
4. Khi có quyết định nhập muộn, sinh viên được đề nghị xét lại yêu cầu đăng ký nếu chưa đóng đăng ký và lớp còn khả năng tiếp nhận.
5. Đợt xét tiến độ đã chốt không tự thay đổi; cần một lần xét bổ sung được phê duyệt.

Tình huống không cho biết lớp còn chỗ hay đề nghị xét lại đã được duyệt. Không được suy ra sinh viên chắc chắn được nhận vào lớp.

### 8.2. Sản phẩm đầu ra hoàn chỉnh: phiếu kết luận sử dụng kết quả

Phiếu đánh giá lập sau 10:00 ngày 16/09/2026, dùng thông tin hiện có và GD-A/CN-2026.1; không giả định đã có phê duyệt xét lại:

| Thành phần | Kết luận ghi vào phiếu |
|---|---|
| Đối tượng | SV24018; CS120, 3 tín chỉ; chương trình CNTT-2026 của khóa 2026 tại GD-A |
| Căn cứ | Dòng CS120 trong quyết định ban hành 15/09; hiệu lực từ 00:00 ngày 01/09 theo múi giờ GD-A; không nêu mốc kết thúc |
| Thời gian được biết | Bản quyết định đã xác thực vào 16/09 lúc 10:00; không ghi lùi thời điểm này |
| Phạm vi | Đáp ứng nghĩa vụ CS120 và tiên quyết; không quy đổi điểm trung bình; không tạo lần thi tại GD-A |
| Tái hiện lần đăng ký 05/09 | Chưa đủ căn cứ tại lúc xử lý do chưa có quyết định được xác thực trong hệ thống; giữ lịch sử và lý do cũ |
| Đánh giá hiệu lực nhìn lại ngày 05/09 | Trong khoảng hiệu lực theo thông tin hiện có; khác với việc hệ thống đã biết tại ngày đó |
| Yêu cầu vào CS220-01 sau khi nhập quyết định | Có căn cứ công nhận cho tiên quyết; chưa kết luận xác nhận đăng ký, vì còn kiểm tra điều kiện lớp và thủ tục xét lại |
| Đợt xét tiến độ chốt 10/09 | Giữ bản chốt; có thể tiếp nhận đề nghị xét bổ sung theo thẩm quyền, chưa tự cộng 3 tín chỉ vào bản đó |
| Việc cần làm tiếp | Ghi nhận đề nghị xét lại trước mốc đóng 18/09 nếu người học đề nghị; kiểm tra điều kiện tiếp nhận, lưu quyết định xét lại và liên kết lần đăng ký gốc |

Các tiêu chí chấp nhận của phiếu:

- **Given** chỉ có dữ liệu được biết ngày 05/09, **When** tái hiện lần kiểm tra tiên quyết đã xử lý, **Then** không đưa quyết định biết ngày 16/09 vào như dữ liệu đã tồn tại trước đó.
- **Given** quyết định đã xác thực ngày 16/09, **When** đánh giá lại hiệu lực tại 05/09 bằng thông tin hiện có, **Then** ghi nhận CS120 thuộc khoảng hiệu lực, đồng thời ghi nhãn đánh giá lại và phiên bản căn cứ.
- **Given** còn trước hạn 18/09 nhưng chưa biết khả năng tiếp nhận của lớp, **When** tiếp nhận đề nghị xét lại, **Then** giữ trạng thái chờ xử lý, không trả kết quả “đã xác nhận vào lớp”.
- **Given** đợt xét tiến độ đã chốt 10/09, **When** nhập quyết định hồi tố, **Then** giữ bản chốt cũ và chỉ tạo kết luận điều chỉnh khi có lần xét bổ sung được phê duyệt.

### 8.3. Phân tích lựa chọn và nhánh ngoại lệ

1. **Giữ hai trục thời gian:** Ngày 01/09 trả lời quyền sử dụng theo quyết định; ngày 16/09 trả lời thông tin đã được biết. Cách này giải thích được vì sao lần kiểm tra 05/09 chưa đủ căn cứ mà không phủ nhận kết quả nguồn.
2. **Gắn chương trình theo khóa và mục đích:** Phiếu chốt CNTT-2026 cho khóa 2026, CS120 và hai mục đích được phép. Vì vậy không tự cộng điểm trung bình hoặc áp dụng cho một bản chương trình khác.
3. **Tách quyền học thuật khỏi giao dịch lớp:** Đủ tiên quyết chỉ là một điều kiện. Trùng lịch, suất còn lại, thứ tự danh sách chờ và thẩm quyền xét lại vẫn cần quy tắc đăng ký riêng; ngày hiệu lực không ưu tiên SV24018 trước người khác.
4. **Giữ bản chốt và quan hệ điều chỉnh:** Một lần xét bổ sung phải chỉ tới bản chốt 10/09, nêu phần chênh lệch và căn cứ. Không ghi đè để làm mất kết luận từng được phát hành.

**Nhánh biên:** Nếu đến 19/09 mới có đề nghị xét lại, điều kiện “chưa đóng đăng ký” của CN-2026.1 không còn đạt. Kết quả công nhận vẫn có hiệu lực trong phạm vi của nó, nhưng đề nghị vào CS220-01 không được xử lý theo nhánh xét lại trước hạn của tình huống; cần một ngoại lệ được chính sách và thẩm quyền khác cho phép, không tự kéo dài hạn đăng ký.

## 9. Tình huống đối chiếu: quyết định đã có nhưng chưa đến hiệu lực

GD-A ban hành quyết định cho SV24032 ngày 15/08/2026, công nhận CS120 từ 01/09/2026. Quyết định được xác thực trong hệ thống ngày 16/08; không có điều khoản cho sử dụng sớm.

- Tại sự kiện xác nhận đăng ký ngày 25/08: không được dùng kết quả để đáp ứng tiên quyết theo quy tắc kiểm tra tại thời điểm xác nhận.
- Tại sự kiện ngày 02/09: có thể xét dùng nếu đúng chương trình, phạm vi và các điều kiện còn lại.
- Không đổi ngày hiệu lực thành 16/08 chỉ vì dữ liệu đã có trong hệ thống.
- Nếu cơ sở có quy trình giữ chỗ có điều kiện thì phải áp dụng quy trình đó riêng, không giả lập rằng kết quả đã có hiệu lực.

Hai tình huống cho thấy “đã được biết” và “đã có hiệu lực” là hai điều kiện độc lập cần kết hợp.

## 10. Sửa đổi, thay thế và thu hồi theo thời gian

### 10.1. Sửa ngày hiệu lực không phải chỉnh một ô vô hại

Nếu cán bộ nhập nhầm ngày 01/10 thành 01/09, việc sửa có thể ảnh hưởng các lần đăng ký và xét tiến độ trong tháng 9. Cần phân biệt:

- Sửa dữ liệu nhập sai để khớp quyết định đã có.
- Quyết định mới thay đổi quyền công nhận.
- Sửa lỗi trình bày không ảnh hưởng quyền hoặc phạm vi.

Mỗi loại cần căn cứ và người có thẩm quyền tương ứng. Không dùng chức năng sửa ngày để thay cho một quyết định nghiệp vụ mới.

### 10.2. Hiệu lực thu hồi phải được nêu rõ

Giả sử ngày 20/11 có quyết định thu hồi một kết quả. Cần xác định quyết định:

- Ngừng cho dùng từ ngày 20/11.
- Hay hủy giá trị kể từ ngày hiệu lực ban đầu trong phạm vi được nêu.

Hai cách này có tác động rất khác nhau tới đăng ký, bảng điểm và xét tốt nghiệp trước ngày 20/11. Không mặc định thu hồi luôn có hiệu lực hồi tố, cũng không mặc định mọi giao dịch cũ đều được giữ nguyên.

Hệ thống phải giữ bản ghi quyết định cũ, quyết định mới, mốc tác động và liên kết thay thế. Các nghiệp vụ đã hoàn tất cần được đưa vào danh sách rà soát theo thẩm quyền; không tự xóa kết quả thi, hủy tư cách tốt nghiệp hoặc phát hành văn bản mới chỉ từ thao tác đổi trạng thái.

### 10.3. Chỉ điều chỉnh phần chịu tác động

Một quyết định có thể công nhận nhiều học phần. Nếu chỉ dòng CS120 bị sửa ngày hiệu lực, không kéo theo thay đổi ngày của các dòng khác.

Tương tự, một nguồn bằng chứng có thể hỗ trợ nhiều yêu cầu trong chương trình. Phải xác định phần nào được tính, phần nào bị thay thế và cách ngăn cộng trùng, thay vì cộng toàn bộ tín chỉ nguồn mỗi lần ngày hiệu lực thay đổi.

## 11. Thông tin tối thiểu cần lưu để vận hành

Bảng dưới là mô hình thông tin nghiệp vụ tham khảo, không bắt buộc triển khai thành một bảng dữ liệu duy nhất.

| Nhóm | Nội dung cần giữ |
|---|---|
| Định danh | Mã kết quả công nhận, người học, hồ sơ đào tạo, dòng quyết định |
| Phạm vi | Cơ sở tiếp nhận, chương trình và phiên bản, học phần đích, mục đích sử dụng |
| Bằng chứng | Kết quả nguồn, nơi cấp, ngày hoàn thành, tham chiếu hồ sơ đã xác thực |
| Căn cứ | Quyết định, thẩm quyền, ngày ban hành, mã và phiên bản chính sách, điều khoản chuyển tiếp |
| Hiệu lực | Ngày bắt đầu, mốc kết thúc nếu có, quy ước thời gian, điều kiện kèm theo |
| Lịch sử ghi nhận | Thời điểm hệ thống nhận phiên bản, người xác thực, thời điểm cập nhật và lý do |
| Quan hệ phiên bản | Bản được sửa, thay thế hoặc thu hồi; phạm vi và mốc tác động |
| Dấu vết sử dụng | Lần đăng ký, lần xét, bản chốt hoặc báo cáo đã sử dụng kết quả và phiên bản nào |

Một giải thích hữu ích cho người vận hành nên có dạng:

> Chưa dùng kết quả CN-018 cho yêu cầu đăng ký này vì ngày xác nhận dự kiến là 25/08, trước ngày hiệu lực 01/09 của dòng CS120; căn cứ GD-A/CN-2026.1 và quyết định tương ứng.

Giải thích “không hợp lệ” là chưa đủ để phân biệt chưa đến hiệu lực, sai chương trình hay đang thiếu quyết định.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Lấy ngày nhập làm ngày hiệu lực | Gộp hai trục thời gian; nhập chậm làm thay đổi quyền học tập | Lưu riêng hiệu lực 01/09 và thời điểm biết 16/09; giải thích cả hai trên phiếu xử lý |
| Lấy ngày hoàn thành ở nguồn | Tự tạo hiệu lực trước khi cơ sở đích chấp thuận | Giữ 20/06 là ngày nguồn, dùng ngày 01/09 trong quyết định GD-A làm căn cứ hiệu lực |
| Phê duyệt là cho dùng ngay | Bỏ qua điều khoản hiệu lực tương lai, dẫn tới xác nhận tiên quyết sớm | Với quyết định ký 15/08, hiệu lực 01/09, từ chối dùng cho xác nhận 25/08 và ghi lý do chưa đến hiệu lực |
| Đổi toàn bộ kết quả sang chính sách mới nhất | Viết lại lịch sử không có điều khoản chuyển tiếp | Chốt mã phiên bản theo tiêu chí chọn; hồ sơ nhận 25/09 vẫn dùng CN-2026.1 khi quy tắc chọn theo ngày nhận |
| Đồng nhất hiệu lực với kỳ hiển thị bảng điểm | Kỳ trình bày bị dùng như căn cứ cho giao dịch ngoài thời gian áp dụng | Tách ngày hiệu lực của dòng kết quả khỏi kỳ in; kiểm tra ngày sự kiện thay vì chỉ so kỳ |
| Hồi tố là tự tính lại mọi đợt xét | Làm sai hồ sơ đã chốt hoặc văn bản đã ban hành | Giữ bản chốt 10/09, mở lần xét bổ sung có phê duyệt và liên kết kết luận điều chỉnh với bản cũ |
| Công nhận là tạo lần thi đạt | Tạo lịch sử đánh giá không có thật tại cơ sở đích | Ghi nguồn “công nhận” cho CS120 và tham chiếu bằng chứng GD-B; không tạo lần thi hoặc đăng ký giả |
| Hết hạn tiếp nhận bằng chứng là hết hiệu lực tín chỉ | Nhầm điều kiện đầu vào với giá trị sau quyết định; loại bỏ tín chỉ không có căn cứ | Lưu tiêu chí độ mới khi thẩm định; chỉ kết thúc hiệu lực theo mốc hoặc quyết định có thẩm quyền |
| Thu hồi là xóa bản ghi | Mất căn cứ giải thích quyền đã được sử dụng và không xác định được phần chịu tác động | Giữ quyết định cũ, thêm quyết định thu hồi với mốc tác động; lập danh sách giao dịch cần rà soát thay vì xóa lịch sử |

## 13. Câu hỏi cần chốt khi đặc tả cho một cơ sở

Trước khi xác định ngày hiệu lực và hành vi liên quan, cần có câu trả lời cụ thể cho các điểm sau:

1. Cơ sở hoặc đơn vị nào có quyền ban hành và xác nhận kết quả công nhận?
2. Chính sách nào áp dụng cho trình độ, chương trình và khóa của người học?
3. Căn cứ chọn phiên bản là ngày nhận hồ sơ, ngày quyết định, khóa tuyển sinh hay điều kiện nào khác?
4. Quyết định có được cho hiệu lực hồi tố hoặc hiệu lực tương lai không?
5. Hiệu lực được xác định ở cấp quyết định hay từng dòng học phần?
6. Điều kiện kèm theo được xác nhận thế nào và có ảnh hưởng ngày bắt đầu không?
7. Kết quả được dùng cho tích lũy, tiên quyết, miễn nghĩa vụ học hay tính điểm theo phạm vi nào?
8. Đăng ký kiểm tra điều kiện tại thời điểm nào, có đăng ký có điều kiện hoặc xét lại không?
9. Hồ sơ nhập muộn có được bổ sung vào một đợt xét đã chốt không, ai quyết định?
10. Mốc kết thúc, thay thế và thu hồi được diễn giải ra sao; các kết quả đã sử dụng cần xử lý thế nào?
11. Báo cáo quá khứ dùng thông tin hiện có, thông tin đã biết lúc đó hay một bản chốt?
12. Người học nhìn thấy ngày, trạng thái và lý do chưa được dùng kết quả ở đâu?

Nếu chưa trả lời được các câu này, việc chỉ thêm trường “ngày hiệu lực” vẫn chưa đủ để vận hành công nhận tín chỉ đúng.

## Bài thực hành

Bốn bài dưới đây độc lập; không cộng tín chỉ hoặc mang trạng thái của bài trước sang bài sau. Mọi chính sách bổ sung đều là giả định của GD-A và chỉ dùng trong bài tương ứng.

### Bài 1. Kiểm tra ranh giới hiệu lực

**Đầu vào:** SV26011 thuộc khóa 2026, bản chương trình CNTT-2026. Dòng công nhận CS120 đã được xác thực ngày 28/08/2026; theo GD-A/CN-B1.1, được dùng cho tiên quyết trong khoảng từ 00:00 ngày 01/09 đến trước 00:00 ngày 01/10/2026, theo múi giờ GD-A. Không có quyết định thay thế hoặc điều kiện chưa hoàn thành.

**Đầu ra:** Lập bảng được dùng/chưa được dùng cho các sự kiện xác nhận ngày 31/08 lúc 23:59, 01/09 lúc 00:00, 30/09 lúc 23:59 và 01/10 lúc 00:00; nêu lý do tại hai biên.

### Bài 2. Chọn phiên bản và xử lý dữ liệu biết muộn

**Đầu vào:** SV26021, khóa 2026/CNTT-2026; hồ sơ được GD-A nhận 25/09/2026. CN-2026.1 áp dụng theo ngày nhận trước 01/10, cho phép hồi tố có ghi rõ; CN-2026.2 áp dụng từ ngày nhận 01/10, không có điều khoản chuyển tiếp khác. Quyết định ký 05/10, hiệu lực 28/09, xác thực vào hệ thống 06/10 lúc 09:00. Bản tiến độ chốt 30/09 chỉ dùng quyết định đã xác thực và không tự mở lại; CN-2026.1 cho đề nghị xét bổ sung có phê duyệt.

**Đầu ra:** Chọn phiên bản chính sách, kết luận giá trị nghiệp vụ tại ngày 30/09 khi nhìn lại ngày 06/10, kết luận dữ liệu bản chốt đã dùng và hành động được phép đối với bản chốt. Không giả định đã có phê duyệt.

### Bài 3. Suất cuối, trùng lịch và danh sách chờ

**Đầu vào:** GD-A/DK-B3.1 của kỳ K1-2026 yêu cầu đúng tiên quyết theo chương trình của khóa, không trùng buổi bắt buộc; chỉ cho vào danh sách chờ khi đủ điều kiện học thuật, không trùng lịch và người học đồng ý. Suất cuối chỉ cấp cho một lần xác nhận thành công; khi tranh chấp, chấp nhận giao dịch theo thứ tự xử lý được ghi nhận. Khi gọi từ danh sách chờ, phải kiểm tra lại điều kiện ở thời điểm xác nhận.

A, B, C đều thuộc khóa 2026/CNTT-2026, có kết quả công nhận CS120 đúng phạm vi, hiệu lực từ 01/09, đã xác thực 16/09 lúc 09:00; CS220 yêu cầu CS120. Lớp CS220-01 còn đúng một suất. Lúc 10:00 ngày 16/09, A và B không trùng lịch, cùng đồng ý danh sách chờ; giao dịch xác nhận A được chấp nhận trước B. C có một buổi bắt buộc trùng 20 phút với lớp khác đã đăng ký.

**Đầu ra:** Lập bảng kết quả cho A, B, C và lý do; nêu kết quả công nhận có thay đổi ngày hiệu lực vì hết suất hay không. Không dùng ký hiệu học phần để thay cho lớp học phần.

### Bài 4. Học lại, phúc khảo và hồ sơ đã chốt

**Đầu vào:** SV26061, khóa 2026/CNTT-2026 tại GD-A, có CN-061 công nhận CS120 3 tín chỉ từ 01/09, xác thực 02/09, không tính điểm trung bình. Sinh viên vẫn có lần đăng ký học lại CS120-02 ngày 10/09. Đến 20/09, hệ thống nhận thông báo “đang phúc khảo kết quả nguồn” nhưng chưa có kết luận phúc khảo hoặc quyết định thay thế CN-061.

Chính sách giả định GD-A/CN-B4.1 quy định thông báo đang phúc khảo chỉ tạo nhiệm vụ rà soát, chưa làm đổi hiệu lực; bản tiến độ chốt 15/09 đã ghi 3 tín chỉ cho CS120 và không tự sửa. GD-A/DK-B4.1 quy định rút học sau hết ngày 19/09 phải có phê duyệt ngoại lệ; công nhận không tự hủy đăng ký hay hoàn học phí.

**Đầu ra:** Lập phiếu xử lý ngày 20/09 gồm trạng thái CN-061, lần đăng ký học lại, bản chốt, việc tính tín chỉ/điểm và bằng chứng hoặc phê duyệt cần thu thập tiếp. Nêu điều không được tự động thực hiện.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Bài 1:** 31/08 23:59: chưa đến hiệu lực; 01/09 00:00: được dùng; 30/09 23:59: được dùng; 01/10 00:00: ngoài khoảng hiệu lực. Mốc bắt đầu được tính và mốc kết thúc không được tính theo CN-B1.1; việc đã biết dữ liệu từ 28/08 không cho phép dùng sớm.
2. **Bài 2:** Chọn CN-2026.1 vì căn cứ là ngày nhận 25/09, không phải ngày ký 05/10. Nhìn lại ngày 06/10, sự kiện 30/09 thuộc khoảng hiệu lực bắt đầu 28/09; nhưng bản chốt 30/09 chưa dùng quyết định vì tới 06/10 mới xác thực. Giữ bản chốt, tiếp nhận đề nghị xét bổ sung và chờ phê duyệt; chưa tự cộng tín chỉ hoặc ghi lùi thời điểm hệ thống biết.
3. **Bài 3:** A được xác nhận vào lớp CS220-01 vì đủ điều kiện và giao dịch được chấp nhận trước. B vào danh sách chờ, chưa chiếm suất, vì không còn chỗ và đã đồng ý chờ. C không được xác nhận hoặc vào danh sách chờ theo DK-B3.1 vì trùng buổi bắt buộc, dù đã đủ tiên quyết CS120. Ngày hiệu lực công nhận của cả ba không đổi do trạng thái suất; nếu B được gọi sau này, phải kiểm tra lại điều kiện theo chính sách đăng ký.
4. **Bài 4:** Giữ CN-061 có hiệu lực từ 01/09 theo căn cứ hiện có, tạo nhiệm vụ theo dõi kết luận phúc khảo. Giữ lần đăng ký CS120-02; nếu sinh viên đề nghị rút ngày 20/09, cần phê duyệt ngoại lệ theo DK-B4.1. Bản chốt 15/09 tiếp tục ghi 3 tín chỉ, không cộng thêm 3 chỉ vì có lần học lại và không chuyển thành điểm trung bình. Thu thập kết luận phúc khảo, quyết định sửa công nhận nếu cơ sở ban hành và mốc tác động; không tự hủy tín chỉ, xóa lần thi, hoàn học phí hoặc sửa bản chốt từ thông báo đang phúc khảo.

</details>

## Câu hỏi tự kiểm tra

1. Có thể dùng ngày 20/06 trong tình huống mẫu thay cho ngày hiệu lực của kết quả công nhận tại GD-A không?
2. Tại lần đăng ký ngày 05/09 trong tình huống mẫu, hệ thống có đủ căn cứ xác nhận tiên quyết không?
3. Với thông tin có vào ngày 16/09, kết quả trong tình huống mẫu có giá trị nghiệp vụ tại ngày 05/09 không? Vì sao câu trả lời không mâu thuẫn với câu 2?
4. Có tự sửa lần đăng ký ngày 05/09 thành “đã xác nhận” không, dù kết quả công nhận có hiệu lực hồi tố?
5. Đợt xét tiến độ chốt ngày 10/09 trong tình huống mẫu có tự tăng 3 tín chỉ không?
6. Kết quả công nhận có tạo một lần thi CS120 tại GD-A hoặc làm tăng điểm trung bình không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Không.** Ngày 20/06 là ngày hoàn thành ở nguồn. Căn cứ áp dụng tại GD-A là ngày 01/09 được ghi trong quyết định, theo CN-2026.1.
2. **Chưa đủ căn cứ theo quy tắc đăng ký của tình huống.** Ngày 05/09 chưa có quyết định được xác thực trong hệ thống. Không nên diễn giải thành “sinh viên chưa từng đạt CS120 ở nguồn”.
3. **Có, trong phạm vi quyết định.** Khi nhìn lại bằng thông tin hiện có, khoảng hiệu lực bao gồm ngày 05/09. Đây khác với việc khẳng định hệ thống đã biết quyết định tại ngày đó; câu 2 hỏi dữ liệu có thể dùng lúc xử lý, câu 3 hỏi hiệu lực nhìn lại.
4. **Không tự sửa.** Có thể tiếp nhận đề nghị xét lại trước mốc đóng 18/09, nhưng còn phải kiểm tra khả năng tiếp nhận và phê duyệt. Lịch sử yêu cầu ban đầu cần được giữ.
5. **Không tự tăng trong bản đã chốt.** Có thể xử lý lần xét bổ sung theo chính sách; nếu được duyệt, ghi kết quả điều chỉnh và căn cứ.
6. **Không.** Đây là kết quả công nhận 3 tín chỉ cho học phần đích, không chứng minh một lần học hay lần thi tại GD-A. Kết quả cũng không tự làm tăng điểm trung bình vì CN-2026.1 đã loại trừ mục đích đó.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Chỉ rõ cơ sở, khóa tuyển sinh và bản chương trình dùng để đối chiếu học phần đích.
- [ ] Ghi căn cứ chọn phiên bản chính sách, kể cả điều khoản chuyển tiếp nếu có.
- [ ] Tách ngày hoàn thành nguồn, ngày nhận, ngày ban hành, ngày hiệu lực và thời điểm xác thực vào hệ thống.
- [ ] Quy định múi giờ, cách hiểu mốc bắt đầu/kết thúc và kiểm thử đúng hai biên khoảng hiệu lực.
- [ ] Kiểm tra riêng phạm vi tích lũy, tiên quyết và tính điểm; không suy diễn mục đích chưa được chấp thuận.
- [ ] Tái hiện được một giao dịch theo dữ liệu đã biết lúc đó và phân biệt với đánh giá nhìn lại.
- [ ] Dữ liệu nhập muộn không ghi đè bản chốt; có thủ tục và thẩm quyền xét lại rõ ràng.
- [ ] Đủ tiên quyết không bỏ qua trùng lịch, tranh suất cuối hoặc quy tắc danh sách chờ của lớp học phần.
- [ ] Không tự tạo lần thi, hủy lần đăng ký học lại hoặc hoàn học phí từ thao tác công nhận.
- [ ] Sửa đổi/thu hồi giữ được phiên bản cũ, phạm vi tác động và danh sách nghiệp vụ phải rà soát.
- [ ] Thông báo phúc khảo nguồn không tự thay thế kết quả công nhận nếu chưa có căn cứ theo chính sách.
- [ ] Phiếu kết luận hiển thị lý do, phiên bản căn cứ và hành động tiếp theo thay vì chỉ báo “không hợp lệ”.

## 14. Kết luận

Ngày hiệu lực xác định khi nào một kết quả công nhận có thể được sử dụng, nhưng luôn phải đi cùng **phạm vi, quyết định có thẩm quyền và phiên bản chính sách của đúng cơ sở**.

Mô hình nghiệp vụ tốt không ép ngày hoàn thành nguồn, ngày ban hành, ngày nhập và ngày hiệu lực thành một mốc. Nó giữ được lịch sử, phân biệt học phần với lớp học phần, kỳ, lần đăng ký và lần thi; đồng thời xử lý có kiểm soát các tác động tới đăng ký, tích lũy và tốt nghiệp.

## Tài liệu tham khảo

Các nguồn sau cung cấp khung tra cứu, không ấn định ngày hiệu lực chung cho mọi cơ sở. Khi đặc tả thật, phải bổ sung quy chế đang áp dụng của chính cơ sở, phiên bản chương trình theo khóa và quyết định cụ thể; không xem các mã GD-A trong bài là văn bản có thật.

1. **Bộ Giáo dục và Đào tạo, Thông tư 08/2021/TT-BGDĐT, Quy chế đào tạo trình độ đại học, nội dung công nhận kết quả học tập và chuyển đổi tín chỉ.** Tra cứu khung công nhận ở trình độ đại học và đối chiếu quy chế chi tiết của cơ sở; kiểm tra văn bản sửa đổi, thay thế trước khi áp dụng thực tế. Cổng chính thức: [Bộ Giáo dục và Đào tạo](https://moet.gov.vn/).
2. **European Commission, ECTS Users’ Guide (2015).** Tra cứu việc ghi nhận, chuyển và công nhận tín chỉ cùng các tài liệu học tập; dùng để đối chiếu bằng chứng và phạm vi công nhận, không tự quy đổi ngày ghi bảng điểm thành ngày hiệu lực tại cơ sở nhận. Cổng chính thức: [European Education Area](https://education.ec.europa.eu/).
3. **UNESCO, Global Convention on the Recognition of Qualifications concerning Higher Education (2019).** Tra cứu khung công nhận và vai trò của cơ quan có thẩm quyền; hỗ trợ phân biệt kết quả nguồn với quyết định công nhận của bên tiếp nhận, không thay cho quy trình công nhận tín chỉ từng học phần của trường. Cổng chính thức: [UNESCO](https://www.unesco.org/).

