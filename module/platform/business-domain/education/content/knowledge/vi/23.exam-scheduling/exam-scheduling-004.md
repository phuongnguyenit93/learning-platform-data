# Phòng thi, chỗ ngồi và yêu cầu thiết bị

> **Trọng tâm bài học:** Chuyển danh sách đủ điều kiện của đúng lần thi thành phương án phòng, vị trí và thiết bị có thể vận hành. **Nguyên tắc cốt lõi:** Chỉ xác nhận phương án khi từng người có chỗ tương thích, đủ dự phòng và không xung đột trong toàn bộ khoảng giữ tài nguyên theo chính sách áp dụng của cơ sở đào tạo.

## Mục tiêu học tập

Trong kế hoạch thi, có đủ tổng số ghế chưa chứng minh được rằng tất cả người học có thể dự thi. Phòng có thể không đáp ứng hình thức thi, một máy có thể không chạy đúng phần mềm, vị trí ngồi có thể không tiếp cận được, hoặc tài nguyên đã được giữ cho hoạt động khác trong thời gian chuẩn bị.

Sau bài này, người học có thể:

- Xác định nhu cầu phòng và chỗ ngồi từ danh sách đủ điều kiện của đúng lần thi.
- Phân biệt sức chứa danh nghĩa, sức chứa theo bố trí thi và số chỗ thực sự được phép phân bổ.
- Mô tả ràng buộc thiết bị, chỗ ngồi hỗ trợ và thời gian chiếm dụng tài nguyên.
- Phân tích việc chia phòng, giữ chỗ dự phòng, công bố sơ đồ và xử lý thay đổi mà không mất dấu lịch sử.
- Đặt tiêu chí nghiệm thu cho kế hoạch phân phòng và xếp chỗ.

Bài tập trung vào nghiệp vụ giáo dục và đào tạo. Cách xác định điểm thi, xử lý phúc khảo hoặc xét tốt nghiệp không thuộc phạm vi phân phòng; chỉ đề cập khi chúng làm thay đổi đúng đối tượng cần chỗ thi.

> Các quy tắc, mã học phần, số liệu và tên cơ sở trong ví dụ là dữ liệu học tập giả lập. Khi áp dụng thực tế, phải xác minh quy định của cơ sở đào tạo và phiên bản chính sách có hiệu lực, không coi ví dụ là quy định chung.

## 2. Đặt đúng đơn vị nghiệp vụ trước khi đếm chỗ

### 2.1. Các đối tượng không được gộp làm một

| Đối tượng | Ý nghĩa đối với phân phòng thi |
|---|---|
| Học phần | Đơn vị kiến thức trong chương trình, có mã và yêu cầu đánh giá |
| Lớp học phần | Một lần tổ chức giảng dạy học phần trong kỳ học; nhiều lớp có thể thi chung |
| Kỳ học | Bối cảnh thời gian tổ chức đào tạo, không phải một lần thi |
| Lần đăng ký | Quan hệ đăng ký cụ thể của người học vào lớp học phần, có trạng thái và lịch sử |
| Lần thi | Một cơ hội đánh giá xác định của người học; phải phân biệt lần thi đầu, thi lại hoặc thi được bố trí bù theo chính sách |
| Suất thi | Một phiên tổ chức có thời gian và hình thức cụ thể, có thể sử dụng nhiều phòng |
| Phân công phòng | Việc giữ một phòng cho suất thi trong khoảng chiếm dụng xác định |
| Phân chỗ | Việc gán người dự thi vào một vị trí hợp lệ trong phòng của suất thi |

Một lớp học phần có 80 người đăng ký không đồng nghĩa lần thi có 80 người cần chỗ. Có người đã rút đăng ký, không đủ điều kiện, được công nhận tín chỉ theo quyết định có hiệu lực hoặc chưa được duyệt thi lại. Ngược lại, suất thi chung có thể nhận người học từ nhiều lớp hoặc nhiều khóa.

Mô hình liên kết tối thiểu:

```mermaid
flowchart TD
    A["Chương trình theo khóa và chính sách có hiệu lực"] --> C["Xác nhận quyền dự thi"]
    B["Lần đăng ký và quyết định học vụ"] --> C
    C --> D["Danh sách hồ sơ lần thi đủ điều kiện"]
    D --> E["Suất thi và yêu cầu hỗ trợ"]
    E --> G["Phân công phòng và phân chỗ"]
    F["Sơ đồ phòng, thiết bị và lịch giữ"] --> G
    G --> H{"Đủ chỗ tương thích và không xung đột?"}
    H -->|Không| I["Điều chỉnh phương án hoặc trả hồ sơ học vụ"]
    I --> G
    H -->|Có| J["Phê duyệt và xác nhận tài nguyên"]
    J --> K["Công bố và ghi nhận dự thi thực tế"]
```

Việc bố trí lại phòng không tự tạo một lần thi mới. Đổi chỗ từ máy A sang máy B cũng không tạo thêm người dự thi. Nếu một quyết định học vụ tạo quyền dự thi mới, hồ sơ lần thi cần được xác lập trước khi bổ sung chỗ.

### 2.2. Cách lấy danh sách đầu vào

Đầu vào nên là danh sách đủ điều kiện đã được đơn vị có thẩm quyền xác nhận cho đúng lần thi, kèm thời điểm chốt và phiên bản. Danh sách đăng ký học phần, danh sách chờ hoặc danh sách học viên có mặt trên hệ thống chỉ là nguồn đối chiếu.

Cần kiểm tra tối thiểu:

1. Người học thuộc chương trình áp dụng cho khóa nào, kể cả trường hợp chuyển chương trình hoặc học lại.
2. Đang xét lần đăng ký và lần thi nào, không nhầm dữ liệu học phần trùng mã giữa các kỳ.
3. Quyết định công nhận tín chỉ, rút học phần, hoãn thi hoặc thi lại đã có hiệu lực chưa.
4. Một người có xuất hiện hai lần do gộp danh sách nhiều lớp hay không.
5. Có yêu cầu hỗ trợ đã được duyệt ảnh hưởng đến chỗ ngồi, thiết bị hoặc thời gian không.

Điều kiện tiên quyết và quyền đăng ký là kiểm tra ở luồng học vụ. Người lập sơ đồ thi không được tự suy ra quyền thi chỉ vì thấy người học có tên trong lớp. Nếu kết quả kiểm tra theo chương trình của khóa còn tranh chấp, phải trả hồ sơ về đơn vị chịu trách nhiệm, thay vì dùng một ghế trống để hợp thức hóa quyền thi.

Danh sách chờ đăng ký học phần cũng không phải danh sách dự phòng của phòng thi. Chỉ khi việc đăng ký và quyền dự thi đã được xác nhận theo chính sách, người học đó mới được đưa vào nhu cầu chỗ.

## 3. Hồ sơ chính sách cần chốt

Mỗi kế hoạch phải chỉ rõ cơ sở đào tạo, đơn vị áp dụng và phiên bản quy định. Tránh các mô tả thiếu căn cứ như “thi lại luôn được thi chung” hoặc “mỗi phòng bắt buộc để trống hai ghế”.

| Nhóm quy tắc | Câu hỏi phải có câu trả lời |
|---|---|
| Đối tượng | Khóa, hệ đào tạo, chương trình và hình thức thi nào thuộc phạm vi? |
| Hiệu lực | Phiên bản nào áp dụng cho lần thi này? Có điều khoản chuyển tiếp không? |
| Bố trí | Cho phép ghép lớp, ghép khóa hoặc ghép các đề thi nào? |
| Chỗ thi | Quy tắc giãn cách, bố trí đề, khu vực cấm sử dụng và chỗ hỗ trợ là gì? |
| Thiết bị | Thiết bị và phần mềm nào bắt buộc, được phép hoặc bị cấm? |
| Dự phòng | Cần dự phòng bao nhiêu chỗ, loại chỗ nào, ai được phép kích hoạt? |
| Thời gian | Chuẩn bị, kiểm tra thiết bị, làm bài, hỗ trợ thêm giờ và thu hồi tài nguyên được tính thế nào? |
| Thay đổi | Ai duyệt đổi phòng, đổi chỗ, bổ sung thí sinh sau khi chốt? Thông báo bằng kênh nào? |

Hồ sơ cần giữ mã chính sách, phiên bản, phạm vi áp dụng và người phê duyệt. Khi quy định thay đổi, phải đánh giá ảnh hưởng đối với suất thi đã công bố; không âm thầm áp dụng “bản mới nhất” cho mọi kế hoạch cũ.

Yêu cầu hỗ trợ chỉ nên thể hiện bằng thông tin vận hành cần thiết như vị trí tiếp cận, loại thiết bị và thời gian làm bài được duyệt. Không đưa chẩn đoán hoặc hồ sơ sức khỏe vào sơ đồ phòng thi công khai.

## 4. Từ sức chứa phòng đến chỗ thi có thể phân bổ

### 4.1. Các lớp sức chứa

- **Sức chứa danh nghĩa:** số người hoặc vị trí theo hồ sơ cơ sở vật chất.
- **Sức chứa theo bố trí thi:** số vị trí trong sơ đồ được duyệt cho hình thức thi cụ thể.
- **Số chỗ hợp lệ:** các vị trí trong sơ đồ thi đáp ứng yêu cầu và sẵn dùng trong khoảng thời gian cần thiết.
- **Số chỗ dự phòng:** tập con của chỗ hợp lệ được giữ lại cho tình huống đã quy định.
- **Số chỗ phân bổ thông thường:** chỗ hợp lệ còn lại sau khi giữ dự phòng.

Ví dụ, phòng học có 60 ghế nhưng sơ đồ thi viết được duyệt chỉ có 30 vị trí. Nếu hai vị trí không dùng được và phải giữ hai chỗ dự phòng thì chỉ có 26 chỗ phân bổ thông thường. Không lấy 60 trừ hai để kết luận có 58 chỗ thi.

Với tập vị trí được duyệt cho phòng (r):

```text
Chỗ hợp lệ
= vị trí trong sơ đồ thi
  thỏa đồng thời điều kiện sử dụng, thiết bị, tiếp cận và thời gian

Chỗ phân bổ thông thường
= Chỗ hợp lệ \ Chỗ dự phòng

Số người được xếp
≤ số chỗ phân bổ thông thường
```

Ký hiệu “\” trong công thức là phép loại tập hợp. Một vị trí vừa hỏng máy vừa hỏng ổ điện chỉ bị loại một lần. Không cộng các số lỗi chồng lấp rồi trừ hai lần.

Chỗ tiếp cận được, chỗ có thiết bị đặc biệt và chỗ dự phòng không phải lúc nào cũng là các nhóm rời nhau. Một máy có thể vừa tiếp cận được vừa là máy dự phòng. Các thống kê phải chỉ rõ chúng là tập con, không cộng chúng thành sức chứa mới.

### 4.2. Công suất theo nhiều ràng buộc

Đối với thi thực hành, mỗi chỗ có thể cần một bộ tài nguyên: vị trí ngồi, máy, màn hình, thiết bị nhập liệu, kết nối nội bộ và quyền sử dụng phần mềm. Thiếu một thành phần bắt buộc thì bộ đó chưa phải chỗ hợp lệ.

Nếu mọi chỗ hoàn toàn tương đương, có thể ước lượng bằng giá trị nhỏ nhất của các nguồn lực, chẳng hạn số vị trí, số máy hoạt động và số quyền sử dụng phần mềm khả dụng. Tuy nhiên, cách lấy giá trị nhỏ nhất chỉ là kiểm tra sơ bộ.

Ví dụ: có 20 vị trí tiếp cận được ở khu A và 20 máy tương thích ở khu B nhưng không có máy tương thích tại khu A. Tổng các nguồn lực không chứng minh được rằng người cần hỗ trợ có một chỗ phù hợp. Phải kiểm tra từng tổ hợp vị trí và thiết bị có thể thực sự cấp cho người đó.

Với thiết bị dùng chung như máy in, tai nghe kiểm tra hoặc thiết bị chuyên dụng, cần thêm khả năng phục vụ đồng thời và quy trình sử dụng. Một thiết bị dùng chung không mặc nhiên phục vụ được cả phòng trong cùng một thời điểm.

### 4.3. Năng lực tối đa không phải mức nên sử dụng

Kế hoạch có thể đạt sức chứa nhưng vẫn khó vận hành nếu:

- Không có chỗ thay thế tương thích khi một thiết bị gặp sự cố.
- Người được thêm giờ phải chuyển phòng giữa lúc làm bài.
- Lối di chuyển không phù hợp với bố trí đã duyệt.
- Thiếu giám thị hoặc nhân sự hỗ trợ để sử dụng số phòng dự kiến.
- Quãng đường giữa các địa điểm khiến người học không thể kịp suất thi liền kề.

Giới hạn an toàn, điều kiện vận hành và năng lực giám sát đã được phê duyệt phải được xem như ràng buộc cứng. Không tăng số chỗ vượt giới hạn để đạt tỷ lệ lấp đầy.

## 5. Đặc tả yêu cầu thiết bị theo hình thức thi

Một yêu cầu như “phòng máy tốt” không đủ để kiểm tra đạt hay không đạt. Cần xác định thuộc tính, cách kiểm chứng, thời điểm kiểm chứng và người xác nhận.

| Thành phần | Nội dung cần làm rõ |
|---|---|
| Hình thức thi | Viết, trắc nghiệm trên máy, thực hành, vấn đáp hoặc phối hợp |
| Chỗ ngồi | Mã vị trí, sơ đồ, bàn ghế, tầm nhìn và khả năng di chuyển cần thiết |
| Máy tính | Cấu hình tối thiểu theo bài thi, hệ điều hành và thiết bị ngoại vi |
| Phần mềm | Tên, phiên bản, cấu hình, quyền sử dụng và dữ liệu mẫu bắt buộc |
| Tài khoản | Tài khoản người dự thi, quyền truy cập, giới hạn phiên sử dụng |
| Kết nối | Chỉ dùng nội bộ, cần Internet hay không được truy cập mạng ngoài |
| Dữ liệu | Bộ dữ liệu đầu vào, nơi lưu bài, cách nộp và khả năng khôi phục bài |
| Nguồn điện | Khả năng đáp ứng, phương án xử lý mất điện theo kế hoạch cơ sở |
| Hỗ trợ | Thiết bị trợ giúp và cấu hình riêng được phê duyệt |
| Vật dụng | Công cụ được mang vào và công cụ bị cấm theo chính sách của kỳ thi |

Thi viết có thể không cần máy tính, nhưng vẫn cần sơ đồ chỗ hợp lệ và điều kiện phòng được xác nhận. Thi vấn đáp có thể cần khu chờ và khu đánh giá riêng; công suất của luồng chờ và thời gian mỗi lượt cần được kiểm tra cùng số ghế.

Một phòng đã đạt yêu cầu ở học kỳ trước chưa chắc còn đạt trong lần thi này. Tình trạng thiết bị, phần mềm và phạm vi giấy phép có thể thay đổi. Cần lưu dấu kiểm tra gắn với cấu hình yêu cầu của suất thi, không chỉ một cờ “phòng tốt”.

Kết quả kiểm tra thường gồm:

- Đạt, kèm thời điểm và người xác nhận.
- Đạt có điều kiện, nêu điều kiện phải hoàn tất trước hạn nào.
- Không đạt, nêu tài nguyên bị loại và ảnh hưởng đến công suất.
- Chưa kiểm tra, không được coi tương đương với đạt.

Tài nguyên “đạt có điều kiện” có thể dùng trong phương án nháp nếu quy trình cho phép, nhưng không được đưa vào kế hoạch đủ điều kiện công bố khi điều kiện chưa được đóng.

## 6. Khoảng chiếm dụng và xung đột tài nguyên

### 6.1. Giữ phòng cho cả vòng vận hành

Khoảng làm bài chỉ là một phần của khoảng cần giữ tài nguyên:

```text
Bắt đầu giữ phòng
= thời điểm bắt đầu làm bài - thời gian chuẩn bị

Kết thúc giữ phòng
= thời điểm kết thúc làm bài muộn nhất trong phòng
  + thời gian thu hồi, bàn giao và khôi phục phòng
```

Thời điểm kết thúc muộn nhất phải tính cả trường hợp được thêm giờ. Máy, thiết bị dùng chung và nhân sự hỗ trợ có thể có khoảng giữ riêng nếu quy trình cho phép tách chúng một cách an toàn.

Để tránh mơ hồ tại ranh giới, cơ sở cần thống nhất cách biểu diễn khoảng thời gian. Với quy ước nửa kín `[bắt đầu, kết thúc)`, hai lượt có thể tiếp giáp khi lượt sau bắt đầu giữ phòng đúng lúc lượt trước kết thúc giữ phòng. Quy ước này không thay thế yêu cầu có đủ thời gian bàn giao; thời gian bàn giao phải được tính trước trong khoảng giữ.

### 6.2. Ba loại xung đột cần kiểm tra

1. **Tài nguyên:** cùng phòng, vị trí, máy hoặc thiết bị không thể phục vụ hai hoạt động chồng nhau.
2. **Người dự thi:** cùng người không được xếp hai suất thi chồng nhau; cần xét thời gian thêm giờ và di chuyển được yêu cầu.
3. **Nhân sự:** giám thị, kỹ thuật viên hoặc người hỗ trợ không được cam kết vượt khả năng phục vụ.

Một phòng còn trống trong lịch thi nhưng đang có lớp học, bảo trì hoặc sự kiện đã được giữ cũng không khả dụng. Cần có đầu mối dữ liệu giữ tài nguyên thống nhất hoặc quy trình đối soát giữa các đơn vị.

Nếu hai cán bộ đồng thời chọn chỗ cuối cùng của phòng, cả hai bản nháp có thể trông hợp lệ. Khi xác nhận, chỉ một phân bổ được giữ chỗ thành công; phân bổ còn lại phải nhận kết quả hết chỗ hoặc thay đổi phiên bản để lập lại phương án. Không cho phép cùng một vị trí được xác nhận hai lần rồi giải quyết bằng việc đến sớm.

## 7. Quy trình từ nhu cầu đến bàn giao phòng

### Bước 1. Chốt bối cảnh và nhu cầu

Xác nhận suất thi, phiên bản chính sách, cấu hình yêu cầu và phiên bản danh sách đủ điều kiện. Tách rõ người đã được xác nhận, người chờ giải quyết học vụ và nhu cầu hỗ trợ đã duyệt.

### Bước 2. Kiểm kê tài nguyên theo thời gian

Lấy sơ đồ thi được duyệt, tình trạng từng vị trí và thiết bị, các lịch giữ phòng và phạm vi giấy phép cần thiết. Không chỉ lấy danh sách phòng có cùng số ghế.

### Bước 3. Lập phương án phân phòng và chỗ

Chọn tổ hợp phòng đáp ứng ràng buộc cứng, phân bổ người cần hỗ trợ vào chỗ tương thích trước, sau đó phân các chỗ còn lại. Giữ chỗ dự phòng theo đúng loại yêu cầu.

Các mục tiêu như ít phòng hơn, gần nhau hơn hoặc lấp đầy cao hơn chỉ dùng để chọn giữa những phương án đã hợp lệ. Không được đánh đổi quyền hỗ trợ đã duyệt để giảm số phòng.

### Bước 4. Kiểm tra liên kết

Đối soát đủ người, không trùng người, không trùng chỗ, không xung đột tài nguyên, đủ thiết bị và đúng khoảng giữ. Kiểm tra riêng các trường hợp ghép lớp, học lại, thi lại và khác chương trình áp dụng.

### Bước 5. Phê duyệt và xác nhận giữ tài nguyên

Phê duyệt phải gắn với bản kế hoạch cụ thể. Nếu không giữ được một trong các phòng hoặc tài nguyên bắt buộc, kế hoạch chưa được coi là xác nhận đầy đủ. Không công bố phần đã giữ thành công như thể toàn bộ phương án đã hoàn tất.

### Bước 6. Công bố có kiểm soát

Người học nhận đúng phòng, chỗ, thời gian, địa điểm và hướng dẫn cần thiết. Giám thị và kỹ thuật viên nhận bản có thông tin phục vụ nhiệm vụ. Không công khai dữ liệu hỗ trợ cá nhân vượt nhu cầu.

Lưu phiên bản đã công bố, thời điểm, đối tượng nhận và trạng thái gửi. Việc thông báo chưa đến được người học là một vấn đề cần xử lý, không phải bằng chứng rằng họ đã biết thay đổi.

### Bước 7. Kiểm tra trước thi và bàn giao

Xác nhận lại những tài nguyên quan trọng trước hạn theo quy trình. Bàn giao sơ đồ hiện hành, danh sách dự thi, chỗ dự phòng, biên bản thiết bị và đầu mối xử lý sự cố.

### Bước 8. Ghi nhận thực tế và đóng

Ghi nhận người có mặt, vắng mặt, chuyển chỗ và thiết bị đã sử dụng. Bàn giao lại tài nguyên sau khi hoàn tất. Giữ lịch sử phân bổ để truy vết bài thi; không xóa chỗ cũ chỉ vì người học đã chuyển sang chỗ mới.

## Sản phẩm mẫu: thi thực hành học phần Cơ sở dữ liệu

### 8.1. Bối cảnh và chính sách giả lập

Cơ sở giả lập: **Trường Đại học An Minh**.

- Kỳ học: HK2, năm học 2026–2027.
- Học phần: DB201, Cơ sở dữ liệu.
- Suất thi: ST-DB201-01, thi thực hành 90 phút.
- Chính sách áp dụng: **AM-THI-2027.1**, được giả định áp dụng cho suất thi này.
- Chương trình của khóa 2025: **CT-CNTT-2025-v1.0**.
- Hai hồ sơ thi lại thuộc khóa 2024 dùng **CT-CNTT-2024-v2.1**; việc cho thi chung đã được duyệt theo đối chiếu nội dung và hình thức đánh giá.
- Không tự suy ra hai phiên bản chương trình tương đương chỉ vì cùng mã DB201.

Trong tình huống này, chính sách quy định:

1. Mỗi người dự thi dùng một máy đạt cấu hình yêu cầu.
2. Mỗi phòng giữ hai máy hợp lệ làm dự phòng, không phân bổ thông thường.
3. Hai người được duyệt chỗ tiếp cận được và thêm 50% thời gian làm bài.
4. Cần có ít nhất một máy dự phòng tiếp cận được cho nhóm hỗ trợ đó.
5. Chuẩn bị 30 phút và bàn giao 30 phút sau khi người cuối cùng kết thúc.
6. Chỉ công bố kế hoạch khi tất cả phòng, phần mềm và danh sách đủ điều kiện đã được xác nhận.

Yêu cầu môi trường: gói phần mềm minh họa **LabSQL 5.2**, bộ dữ liệu đề thi đã kiểm tra, tài khoản hợp lệ và kết nối tới cổng nộp bài nội bộ. Không cần Internet công cộng. Các máy hợp lệ trong ví dụ đều đáp ứng các yêu cầu này, trừ những máy đã được liệt kê là không đạt.

### 8.2. Xác định số người cần chỗ

Danh sách dự kiến ban đầu gồm 67 người khác nhau từ hai lớp học phần:

| Điều chỉnh | Số người | Cách xử lý |
|---|---:|---|
| Danh sách ban đầu | 67 | Chưa dùng trực tiếp làm số chỗ cuối cùng |
| Có quyết định công nhận tín chỉ có hiệu lực, không phải dự lần thi này | -2 | Loại khỏi nhu cầu của suất thi |
| Đã rút đăng ký hợp lệ và không có quyền thi ở lần này | -1 | Loại khỏi nhu cầu |
| Hồ sơ thi lại đã duyệt, chưa có trong danh sách ban đầu | +2 | Bổ sung đúng lần thi |
| **Danh sách đủ điều kiện phiên bản DS-v3** | **66** | Căn cứ phân chỗ |

Ba người trong danh sách chờ đăng ký học phần chưa được xác nhận quyền dự thi nên không nằm trong 66 người. Không dùng chỗ dự phòng để nhận họ vào phòng.

Hai người cần hỗ trợ đã nằm trong tổng 66; không cộng thêm hai lần. Các điều chỉnh trên là các nhóm không chồng lấp trong dữ liệu giả lập này.

### 8.3. Tính công suất từng phòng

Ba phòng cùng cơ sở được xem xét:

| Phòng | Máy danh nghĩa | Vị trí trong sơ đồ thi | Vị trí không đạt | Chỗ hợp lệ | Chỗ dự phòng | Chỗ phân bổ thường |
|---|---:|---:|---|---:|---:|---:|
| L01 | 30 | 30 | M07 lỗi mạng nội bộ; M12 sai phiên bản phần mềm; M23 hỏng máy | 27 | 2 | 25 |
| L02 | 28 | 26 | M08 hỏng máy | 25 | 2 | 23 |
| L03 | 24 | 22 | M04 và M10 hỏng máy | 20 | 2 | 18 |
| **Tổng** | **82** | **78** | **6 vị trí riêng biệt** | **72** | **6** | **66** |

Mã vị trí đầy đủ gồm phòng và máy, ví dụ `L01-M07`. Hai máy cùng mang số M07 ở hai phòng khác nhau không phải cùng tài nguyên.

- L01 sử dụng sơ đồ M01–M30; giữ M29 và M30 dự phòng.
- L02 chỉ dùng sơ đồ M01–M26; giữ M25 và M26 dự phòng.
- L03 chỉ dùng sơ đồ M01–M22; giữ M21 và M22 dự phòng.
- Tại L01, M01, M02 và M30 đều tiếp cận được. M01 và M02 phân cho hai người cần hỗ trợ; M30 là chỗ dự phòng tiếp cận được.
- Các vị trí bị loại không trùng các vị trí dự phòng.
- Phạm vi quyền sử dụng phần mềm đủ cho 72 phiên đồng thời, kể cả khi kích hoạt máy dự phòng.

Phương án phân bổ: 25 người ở L01, 23 người ở L02 và 18 người ở L03. Tổng bằng 66. Sáu máy dự phòng không được hiểu là sáu quyền nhận thêm người.

Đây là phương án khớp đúng công suất phân bổ thông thường. Nếu danh sách đủ điều kiện tăng lên 67, phương án phải được điều chỉnh hoặc phê duyệt lại theo chính sách, không tự lấy một máy dự phòng.

### 8.4. Tính thời gian giữ phòng

Giả định tất cả bắt đầu làm bài lúc 08:00 cùng ngày:

- Người không có hỗ trợ thêm giờ kết thúc lúc 09:30.
- Hai người được thêm 50% của 90 phút, tức thêm 45 phút, kết thúc lúc 10:15.
- L01 chứa hai người này nên giữ phòng từ 07:30 đến 10:45.
- L02 và L03 giữ phòng từ 07:30 đến 10:00.

Một yêu cầu giữ L01 bắt đầu lúc 10:00 bị xung đột, dù 23 người trong phòng đã kết thúc lúc 09:30. Hoạt động tiếp theo chỉ có thể bắt đầu chiếm dụng L01 từ 10:45 nếu mọi điều kiện bàn giao đã được tính đủ và lịch không có chặn khác.

Cách cho nhóm kết thúc sớm rời L01 phải được đơn vị tổ chức duyệt để không ảnh hưởng hai người còn làm bài. Không tự chuyển họ sang phòng khác giữa bài thi chỉ để giải phóng phòng.

### 8.5. Gán chỗ và kiểm tra

| Hồ sơ lần thi minh họa | Phòng và vị trí | Yêu cầu |
|---|---|---|
| LT-001 | L01-M01 | Tiếp cận được, làm bài đến 10:15 |
| LT-002 | L01-M02 | Tiếp cận được, làm bài đến 10:15 |
| 23 hồ sơ khác | Các chỗ thường hợp lệ còn lại của L01 | Không dùng M07, M12, M23, M29, M30 |
| 23 hồ sơ khác | Các chỗ thường hợp lệ của L02 | Không dùng M08, M25, M26 |
| 18 hồ sơ khác | Các chỗ thường hợp lệ của L03 | Không dùng M04, M10, M21, M22 |

Bảng minh họa chỉ biểu diễn các nhóm; sơ đồ vận hành phải có một dòng cho từng hồ sơ lần thi. Cần đối soát:

```text
Số hồ sơ đủ điều kiện = 66
Số phân chỗ đang hiệu lực = 66
Số hồ sơ chưa được phân = 0
Số hồ sơ được phân nhiều chỗ cùng lúc = 0
Số vị trí có nhiều người cùng thời gian = 0
Số phân chỗ vi phạm yêu cầu thiết bị hoặc hỗ trợ = 0
```

Không chỉ so tổng. Hai người bị xếp trùng chỗ và hai người chưa có chỗ có thể vẫn tạo một báo cáo đếm dòng trông có vẻ đúng.

### 8.6. Một thay đổi ngay trước thi

Nếu L01-M02 gặp sự cố sau khi đã công bố:

1. Khóa vị trí M02, ghi nguyên nhân và thời điểm.
2. Kiểm tra M30 vẫn đạt yêu cầu và còn sẵn dùng.
3. Người có thẩm quyền kích hoạt M30 cho LT-002.
4. Kết thúc hiệu lực phân chỗ cũ, tạo phân chỗ mới và cập nhật phiên bản sơ đồ.
5. Giữ liên kết người dự thi, lần thi và dữ liệu bài làm; không tạo lần thi mới.
6. Cập nhật bản vận hành và thông báo trực tiếp cho người liên quan.
7. Đánh giá lại yêu cầu có ít nhất một chỗ dự phòng tiếp cận được.

Bước cuối rất quan trọng: M30 được sử dụng thì không còn là máy dự phòng. Nếu chính sách yêu cầu duy trì một máy dự phòng tiếp cận được trong suốt thời gian thi, phương án hiện tại không còn đáp ứng. Cần bổ sung tài nguyên tương thích hoặc xử lý ngoại lệ theo thẩm quyền và chính sách; không gắn nhãn M29 là “tiếp cận được” chỉ vì M29 còn trống.

Nếu sự cố xảy ra khi người học đang làm bài, việc chuyển chỗ còn phải tuân thủ quy trình bảo toàn bài làm và xử lý thời gian của cơ sở. Bài này không tự đặt quy tắc cộng phút hay quyết định kết quả thi.

### 8.7. Bộ tiêu chí chấp nhận đầu ra của phương án

Sản phẩm bàn giao gồm kế hoạch ST-DB201-01 gắn DS-v3, chính sách AM-THI-2027.1, sơ đồ từng phòng, danh mục thiết bị đã xác nhận và bản phân chỗ có một dòng cho mỗi hồ sơ lần thi. Bảng quy tắc dưới đây là phần đặc tả dùng để nghiệm thu sản phẩm, không thay thế danh sách vận hành 66 dòng.

| Mã | Given: điều kiện đầu vào | When: thao tác | Then: kết quả bắt buộc |
|---|---|---|---|
| AC-01 | DS-v3 có 66 hồ sơ đủ điều kiện; hai chương trình theo khóa đã được đối chiếu và duyệt thi chung | Xác nhận kế hoạch | Có đúng 66 phân chỗ đang hiệu lực, mỗi hồ sơ đúng một chỗ; không thêm ba người trong danh sách chờ |
| AC-02 | L01, L02, L03 có lần lượt 27, 25, 20 chỗ hợp lệ và giữ hai dự phòng mỗi phòng | Phân chỗ thường | Giới hạn lần lượt 25, 23, 18; các mã dự phòng M29/M30, M25/M26, M21/M22 không có phân chỗ thường |
| AC-03 | LT-001 và LT-002 cần chỗ tiếp cận, M30 là dự phòng tiếp cận | Kiểm tra sơ đồ L01 | Hai hồ sơ ở M01/M02, M30 còn trống và đạt yêu cầu; không cộng thêm người vì có chỗ hỗ trợ |
| AC-04 | Danh sách, thiết bị, quyền phần mềm và khoảng giữ đều đã xác nhận | Công bố bản đầu | Bản người học và bản vận hành cùng phiên bản; L01 giữ 07:30–10:45, L02/L03 giữ 07:30–10:00; không có lịch chồng |
| AC-05 | Một nguồn gộp lặp lại LT-001 nhưng không tạo quyền dự thi mới | Đối soát danh sách | LT-001 vẫn chỉ có một nhu cầu; báo trùng theo định danh hồ sơ lần thi, không xóa hồ sơ lần thi khác của cùng người |
| AC-06 | L01-M02 hỏng sau công bố; M30 còn tương thích và được người có thẩm quyền duyệt kích hoạt | Chuyển LT-002 sang M30 | Kết thúc phân chỗ cũ, tạo phân chỗ thay thế và thông báo bản mới; tổng vẫn 66, không tạo lần thi mới; đánh giá lại dự phòng tiếp cận còn bằng 0 |
| AC-07 | Danh sách đổi thành 67 người sau phê duyệt, không đổi công suất | Yêu cầu công bố bản điều chỉnh | Không xác nhận phương án cũ là đủ chỗ; phải có tài nguyên bổ sung hoặc phương án được duyệt lại theo chính sách trước khi thay bản đang hiệu lực |

### 8.8. Vì sao chọn thiết kế này?

1. **Tách quyền dự thi khỏi việc cấp chỗ:** quyết định học vụ theo chương trình khóa tạo nhu cầu hợp lệ trước. Nhờ đó, một ghế trống hoặc việc phúc khảo chưa có kết quả không làm phát sinh quyền thi.
2. **Quản lý vị trí bằng định danh phòng và máy:** `L01-M07` khác `L02-M07`; kiểm tra từng bộ vị trí, thiết bị và khoảng giữ ngăn lỗi đủ tổng số nhưng thiếu cấu hình tương thích.
3. **Giữ dự phòng theo loại, không chỉ theo số lượng:** M30 phục vụ nhu cầu tiếp cận đã duyệt. Khi kích hoạt, phải tính lại cả tổng dự phòng lẫn loại tiếp cận, thay vì chỉ thay một mã máy trong danh sách.
4. **Phiên bản hóa thay đổi sau công bố:** liên kết bản cũ, bản mới, quyết định và trạng thái thông báo giúp giám thị dùng đúng sơ đồ và truy vết dữ liệu bài làm mà không sửa lịch sử lần thi.

## 9. Dữ liệu và trạng thái cần quản lý

### 9.1. Hồ sơ tối thiểu

| Hồ sơ | Dữ liệu nghiệp vụ chính |
|---|---|
| Phiên bản kế hoạch | Mã suất thi, phiên bản danh sách, chính sách, người duyệt, trạng thái |
| Phòng và sơ đồ | Cơ sở, tòa nhà, phòng, phiên bản sơ đồ thi, giới hạn sử dụng |
| Vị trí | Mã vị trí, tọa độ hoặc nhãn trên sơ đồ, thuộc tính tiếp cận, trạng thái theo thời gian |
| Hồ sơ thiết bị | Thiết bị gắn với vị trí, cấu hình, phiên bản phần mềm, kết quả kiểm tra |
| Giữ tài nguyên | Tài nguyên, hoạt động sử dụng, khoảng giữ, trạng thái và đơn vị chịu trách nhiệm |
| Phân chỗ | Hồ sơ lần thi, suất thi, phòng, vị trí, hiệu lực, bản kế hoạch |
| Dự phòng | Vị trí được giữ, loại nhu cầu được phục vụ, điều kiện và thẩm quyền kích hoạt |
| Thay đổi | Trước và sau, lý do, người đề nghị, người duyệt, thời điểm và thông báo |
| Bàn giao thực tế | Tình trạng nhận trả, sự cố, chuyển chỗ và người xác nhận |

Phiên bản sơ đồ phòng khác phiên bản kế hoạch thi. Sửa bố trí vật lý của phòng có thể buộc nhiều kế hoạch tương lai phải đánh giá lại; không chỉ đổi một số tổng sức chứa.

Không đặt mọi trạng thái vào một trường. “Kế hoạch đã công bố”, “phòng đang bảo trì” và “phân chỗ đã thay thế” thuộc các đối tượng khác nhau.

### 9.2. Vòng đời đề xuất

```mermaid
flowchart LR
    A["Nháp"] --> B["Đã kiểm tra"]
    B --> C["Đã phê duyệt và xác nhận tài nguyên"]
    C --> D["Đã công bố"]
    D --> E["Đang sử dụng"]
    E --> F["Đã bàn giao"]
    B -->|Không đạt| A
    D --> G["Bản điều chỉnh chờ kiểm tra"]
    G --> B
```

Đây là mô hình tham khảo, cần điều chỉnh theo quy trình cơ sở.

- Từ nháp sang đã kiểm tra: đủ dữ kiện và không còn vi phạm ràng buộc bắt buộc.
- Trước công bố: phải còn hiệu lực phê duyệt, danh sách và xác nhận tài nguyên.
- Sau công bố: thay đổi tạo bản điều chỉnh và dấu vết thông báo, không sửa âm thầm bản cũ.
- Hủy suất thi: thu hồi phân bổ, giải phóng đúng tài nguyên chưa còn cần và thông báo cho đối tượng liên quan.
- Đã bàn giao: phản ánh kết thúc sử dụng thực tế; không chỉ kết thúc theo giờ dự kiến.

Một bản kế hoạch nháp mới chưa làm mất hiệu lực bản đang công bố. Khi chuyển sang bản mới, phải xác định thời điểm bản mới thay thế bản cũ và bảo đảm không xuất hiện hai sơ đồ hiện hành mâu thuẫn.

## 10. Những quy tắc cần đặc tả rõ

1. **Một hồ sơ lần thi chỉ có một phân chỗ đang hiệu lực trong cùng suất thi.** Nếu quy trình có nhiều phần thi, từng phần phải có định danh và khoảng thời gian rõ, không gộp thành trùng chỗ.
2. **Một vị trí không có hai người sử dụng chồng thời gian.** Áp dụng cả khi hai kế hoạch do hai đơn vị khác nhau lập.
3. **Mọi phân chỗ phải khớp yêu cầu của người dự thi và hình thức thi.** Không thay máy tương thích bằng ghế trống thông thường.
4. **Công suất tính theo trạng thái có hiệu lực trong khoảng giữ.** Phòng đạt hôm nay nhưng bị bảo trì ngày thi không phải tài nguyên khả dụng.
5. **Chỗ dự phòng có loại và mục đích.** Kích hoạt dự phòng làm thay đổi năng lực dự phòng còn lại.
6. **Vắng mặt không tự động tạo quyền nhận thêm người.** Cần thẩm quyền và kiểm tra điều kiện, không dựa vào ghế nhìn có vẻ trống.
7. **Bổ sung người sau chốt phải đi qua xác nhận học vụ.** Việc phúc khảo làm thay đổi quyền thi lại chỉ tác động khi có kết quả và quyết định có hiệu lực.
8. **Học lại không mặc nhiên đồng nghĩa thi lại.** Phải biết người đó thuộc lần đăng ký mới hay đang sử dụng quyền thi của lần đăng ký cũ.
9. **Công nhận tín chỉ chỉ điều chỉnh nhu cầu khi áp dụng đúng chương trình và lần thi.** Không tự loại mọi người có một quyết định công nhận bất kỳ.
10. **Xung đột không được giải quyết bằng cách ghi đè.** Phải chọn phương án khác hoặc điều chỉnh có thẩm quyền, lưu lý do và thông báo.
11. **Hạn chế chia sẻ thông tin cá nhân.** Bản cho người học và bản cho nhân sự vận hành có thể cần những trường khác nhau.
12. **Tối ưu sau khi hợp lệ.** Giảm số phòng, khoảng cách hoặc chi phí không được làm mất ràng buộc bắt buộc.

## 11. Tình huống nghiệm thu

Các kết quả dưới đây dùng chính sách giả lập AM-THI-2027.1 trong ví dụ, không phải quy tắc mặc định của mọi trường.

| Tình huống | Kết quả cần kiểm chứng |
|---|---|
| Phòng có 30 máy danh nghĩa nhưng chỉ 27 máy đạt, giữ hai dự phòng | Chỉ cho phân bổ thường tối đa 25 người |
| Có đủ tổng chỗ nhưng thiếu vị trí tiếp cận được cho một hồ sơ đã duyệt hỗ trợ | Không xác nhận kế hoạch là hợp lệ |
| Hai nguồn danh sách cùng chứa LT-001 | Chỉ có một nhu cầu cho đúng hồ sơ lần thi; không xóa nhầm hồ sơ lần thi khác của cùng người |
| Người trong danh sách chờ yêu cầu dùng một máy dự phòng | Không phân chỗ khi chưa xác nhận quyền dự thi |
| Hai người lập kế hoạch cùng xác nhận chỗ cuối | Chỉ một phân bổ được giữ thành công, bên còn lại phải điều chỉnh |
| L01 có lượt khác bắt đầu giữ lúc 10:00 | Báo xung đột với khoảng giữ đến 10:45 |
| M12 được cài lại phần mềm nhưng chưa kiểm tra xác nhận | Không tự chuyển thành chỗ hợp lệ chỉ từ yêu cầu sửa |
| Danh sách đủ điều kiện đổi từ 66 lên 67 sau phê duyệt | Đánh giá lại công suất và phê duyệt; không tự lấy chỗ dự phòng |
| LT-002 chuyển M02 sang M30 | Không đổi số người, không tạo lần thi mới, giữ lịch sử chuyển |
| M30 là dự phòng tiếp cận duy nhất và được kích hoạt | Cảnh báo không còn dự phòng loại này; xử lý theo yêu cầu duy trì của chính sách |
| Thông báo đổi phòng gửi thất bại cho một người | Ghi nhận chưa giao được và xử lý tiếp qua kênh được phép |
| Hủy suất thi sau khi giữ ba phòng | Giải phóng đúng khoảng giữ, thu hồi sơ đồ hiện hành và lưu dấu hủy |

Bộ nghiệm thu phải kiểm tra cả bản ghi và tài liệu vận hành: sơ đồ người học nhận có trùng với bản giám thị đang dùng không, vị trí bị khóa có còn xuất hiện trong bản in cũ không, thiết bị dự phòng có thực sự sẵn dùng không.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Dùng số máy danh nghĩa để kết luận đủ chỗ | Bỏ qua sơ đồ thi, lỗi thiết bị và dự phòng; có người được xếp vào vị trí không dùng được | Tính trên tập vị trí hợp lệ trong khoảng giữ rồi loại dự phòng. Sai: L01 có 30 máy nên xếp 30 người. Đúng: 27 chỗ đạt, giữ hai, chỉ xếp thường 25 |
| Cộng số lỗi mạng và số lỗi máy dù cùng một vị trí | Một chỗ bị trừ nhiều lần khiến công suất sai, có thể thuê thêm phòng không cần thiết | Lập tập mã vị trí không đạt duy nhất; một máy vừa lỗi mạng vừa hỏng ổ đĩa chỉ bị loại một lần |
| Cho người trong danh sách chờ ngồi vào máy dự phòng | Nhầm nguồn chỗ trống với quyền dự thi; làm sai danh sách và thiếu dự phòng | Chuyển yêu cầu về đơn vị học vụ để xác nhận lần đăng ký, chương trình và hồ sơ lần thi; chỉ lập lại phương án khi có quyền thi đã duyệt |
| Giải phóng L01 lúc 09:30 theo thời lượng thường | Bỏ qua người được thêm giờ và bàn giao; hoạt động sau có thể chiếm phòng khi người học còn làm bài | Dùng thời điểm kết thúc muộn nhất 10:15 cộng bàn giao 30 phút, giữ đến 10:45; kiểm tra lại mọi lịch giữ liên quan |
| Coi ghế trống bất kỳ là chỗ thay thế tiếp cận được | Kiểm tra số lượng nhưng không kiểm tra thuộc tính; quyền hỗ trợ đã duyệt không được đáp ứng | Kiểm tra thực tế tổ hợp vị trí, thiết bị, lối tiếp cận. Sai: đổi nhãn M29. Đúng: chỉ dùng vị trí tương thích đã được xác nhận và tính lại dự phòng |
| Hai cán bộ cùng lưu chỗ cuối như đều thành công | Hai bản nháp được xem như đã giữ tài nguyên; cùng một vị trí được cam kết cho hai hồ sơ | Khi xác nhận phải kiểm tra khả dụng và giữ chỗ như một thao tác không cho phép phân bổ trùng; một yêu cầu thành công, yêu cầu còn lại nhận hết chỗ và lập lại phương án |
| Sửa đè phòng/chỗ đã công bố hoặc công khai hồ sơ hỗ trợ | Mất bản lịch sử, giám thị dùng bản cũ hoặc lộ thông tin cá nhân không cần thiết | Tạo bản điều chỉnh có hiệu lực, giữ liên kết phân chỗ cũ/mới, ghi trạng thái thông báo; tách bản công khai khỏi bản vận hành có thông tin hỗ trợ cần thiết |

## Bài thực hành

Các bài dưới đây độc lập, không cộng dồn người hoặc công suất giữa các bài. Chỉ dùng các quy tắc giả lập đã nêu trong từng đề.

### Bài 1. Đếm công suất khi lỗi chồng lấp

Tại An Minh, chính sách giả lập AM-THI-2027.1 yêu cầu giữ hai chỗ hợp lệ dự phòng. Phòng C có 32 vị trí thi C01–C32; C03 và C04 hỏng máy, C04 và C05 lỗi mạng. Hai chỗ dự phòng C31, C32 đều đạt; mọi vị trí khác đáp ứng cấu hình thi, không có yêu cầu hỗ trợ riêng hoặc xung đột lịch. Danh sách đã xác nhận có 28 người, mỗi người cần một máy.

**Đầu ra:** liệt kê tập vị trí không đạt duy nhất; tính số chỗ hợp lệ, số chỗ phân bổ thường và số chỗ còn thiếu. Kết luận có thể công bố ngay không, nêu một cách bổ sung nguồn lực không dùng chỗ dự phòng cho phân bổ thường.

### Bài 2. Đủ tổng chỗ nhưng thiếu chỗ tiếp cận

Xét một suất thi thực hành độc lập với ví dụ 66 người ở trên, tại cùng cơ sở giả lập, dùng chính sách giả lập riêng **AM-XY-v1** với các quy tắc sau:

- Danh sách đủ điều kiện đã chốt gồm 38 người, trong đó có hai người cần chỗ tiếp cận được.
- Mỗi người cần một máy tương thích; không được ghép hai người một máy.
- Giữ hai chỗ hợp lệ dự phòng trong mỗi phòng sử dụng.
- Khi công bố phải có ít nhất một chỗ dự phòng tiếp cận được.
- Phòng X có 24 vị trí trong sơ đồ; ba vị trí riêng biệt không đạt. X01 và X02 là hai chỗ tiếp cận được duy nhất; cả hai đều đạt.
- Phòng Y có 22 vị trí trong sơ đồ; một vị trí không đạt. Không vị trí nào của Y tiếp cận được.
- Các chỗ còn lại đều đạt yêu cầu và không có xung đột lịch.
- Mỗi người hỗ trợ đã được thêm 30 phút. Bắt đầu làm bài 13:00, thời lượng thông thường 90 phút, chuẩn bị 20 phút và bàn giao 20 phút.

Hãy trả lời:

1. Tổng công suất phân bổ thường của hai phòng có đủ cho 38 người không?
2. Phương án đã đủ điều kiện công bố chưa? Vì sao tổng số chỗ chưa trả lời được câu hỏi này?
3. Đề xuất một thay đổi để khắc phục mà không bỏ quyền hỗ trợ hoặc dùng hết dự phòng.
4. Nếu hai người hỗ trợ ở phòng X, X phải được giữ từ lúc nào đến lúc nào?
5. Một hồ sơ trong danh sách chờ được gửi sang sau khi đã công bố. Cần kiểm tra gì trước khi nghĩ đến việc bố trí thêm chỗ?

**Đầu ra:** bảng công suất X/Y, kết luận đủ hoặc chưa đủ điều kiện công bố, phương án khắc phục có điều kiện kiểm chứng, khoảng giữ phòng X và luồng tiếp nhận hồ sơ chờ.

### Bài 3. Tranh chỗ cuối và chồng khoảng giữ

Tại An Minh, chính sách giả lập riêng **AM-T-v1** yêu cầu giữ dự phòng riêng. Phòng T chỉ còn T09 là chỗ thường chưa phân, mọi chỗ dự phòng đều được giữ đúng loại. Hai cán bộ cùng xác nhận T09 cho hai hồ sơ lần thi khác nhau đều đã đủ điều kiện; mỗi người cần một chỗ. Nhóm đang xếp vào T bắt đầu làm bài 14:00, thời lượng 60 phút; một người đã có chỗ trong nhóm được thêm 30 phút. Chuẩn bị 20 phút, bàn giao 15 phút. Một đơn vị khác yêu cầu bắt đầu giữ T lúc 15:30 cùng ngày.

**Đầu ra:** tính khoảng giữ T, quyết định với yêu cầu 15:30, và viết ba tiêu chí Given–When–Then cho xác nhận chỗ cuối, kiểm tra xung đột thời gian và chặn công bố khi hồ sơ còn thiếu chỗ. Không giải quyết bằng cách cho hai người dùng chung T09.

### Bài 4. Thiết kế bộ bàn giao có biến động học vụ

Suất thi độc lập ST-P4 tại An Minh dùng chính sách giả lập AM-P4-v1: mỗi phòng giữ hai chỗ hợp lệ dự phòng; khi công bố phải còn một chỗ dự phòng tiếp cận. Phòng A có 24 chỗ hợp lệ, phòng B có 20 chỗ hợp lệ. A01, A02 và A24 tiếp cận được; giữ A23/A24 và B19/B20 dự phòng. Mọi chỗ đều tương thích, đã xác nhận không xung đột; các yêu cầu nhân sự và thời gian giữ đã đáp ứng. Danh sách nền có 40 hồ sơ khác nhau, gồm hai người hỗ trợ sẽ dùng A01/A02.

Đơn vị học vụ gửi các thay đổi độc lập, không trùng hai hồ sơ hỗ trợ:

- Một hồ sơ trong 40 có quyết định công nhận tín chỉ đã hiệu lực và xác nhận không phải dự lần thi này, đúng chương trình CT-2025-v1.
- Một hồ sơ thi lại ngoài 40 thuộc CT-2024-v2 đã duyệt quyền thi và duyệt thi chung sau đối chiếu đánh giá.
- Một hồ sơ trong danh sách chờ đăng ký chưa được xác nhận đăng ký hoặc quyền dự thi.
- Một người học lại theo lần đăng ký mới đang chờ kiểm chứng điều kiện tiên quyết theo CT-2025-v1, chưa có quyền thi được xác nhận.
- Một hồ sơ đề nghị thi lại vì phúc khảo nhưng phúc khảo chưa có kết quả, chưa có quyết định quyền thi.
- Một dòng bổ sung lặp lại đúng định danh hồ sơ đã có trong 40, không có quyền thi mới.

**Đầu ra:** bảng xử lý sáu thay đổi và danh sách nhu cầu theo số lượng; tính công suất A/B và đề xuất phân bổ; đặc tả tối thiểu bốn tiêu chí nghiệm thu về đối tượng, hỗ trợ/dự phòng, phê duyệt và phiên bản thông báo. Liệt kê nội dung bản người học khác bản vận hành, không dùng dữ liệu sức khỏe để công khai nhu cầu hỗ trợ.

### Đáp án gợi ý cho bài thực hành

<details>
<summary>Mở đáp án Bài 1–4 sau khi tự làm</summary>

**Bài 1.** Tập không đạt là {C03, C04, C05}, có ba vị trí chứ không phải bốn. Chỗ hợp lệ = 32 − 3 = 29; chỗ phân bổ thường = 29 − 2 = 27, thiếu một chỗ cho 28 người. Chưa thể công bố. Có thể sửa một vị trí lỗi và kiểm tra xác nhận đạt trước khi giữ chỗ, khi đó có 30 chỗ hợp lệ và 28 chỗ thường; nếu không sửa được, cần phòng/tài nguyên khác và tính lại dự phòng theo số phòng sử dụng. Không tự giảm hai chỗ dự phòng để làm vừa danh sách.

**Bài 2.**

1. Phòng X có 21 chỗ hợp lệ, trừ hai dự phòng còn 19. Phòng Y có 21 chỗ hợp lệ, trừ hai dự phòng còn 19. Tổng 38, vừa đủ về số lượng.
2. Chưa đủ điều kiện công bố. Nếu phân hai người hỗ trợ vào X01 và X02 thì không còn chỗ dự phòng tiếp cận được. Nếu giữ một trong hai làm dự phòng thì chỉ còn một chỗ tiếp cận để phân cho hai người.
3. Có thể bổ sung hoặc cải tạo một vị trí khác thành chỗ tiếp cận được, kèm máy tương thích và xác nhận đạt trước khi công bố. Nếu chuyển một chỗ thường đã hợp lệ ở X thành chỗ tiếp cận được mà không giảm công suất, có thể phân hai chỗ hỗ trợ và giữ chỗ tiếp cận thứ ba trong hai chỗ dự phòng. Việc cải tạo phải được cơ sở chấp thuận và kiểm tra thực tế; không chỉ đổi thuộc tính trên phần mềm. Một lựa chọn khác là dùng phòng thay thế đáp ứng đầy đủ các ràng buộc rồi tính lại toàn bộ phương án.
4. Bắt đầu giữ X lúc 12:40. Người thông thường kết thúc 14:30, người được thêm giờ kết thúc 15:00, bàn giao đến 15:20. Khoảng giữ là 12:40–15:20.
5. Kiểm tra việc đăng ký, chương trình áp dụng, quyền dự thi của đúng lần thi và quyết định bổ sung có hiệu lực. Nếu được bổ sung, phải đánh giá lại công suất, dự phòng, lịch và phiên bản công bố. Không coi tên trong danh sách chờ là quyền dùng một ghế trống.

**Bài 3.** Phòng T giữ từ 13:40 đến 15:45: người được thêm giờ kết thúc 15:30, sau đó bàn giao 15 phút. Yêu cầu giữ từ 15:30 chồng 15 phút, nên không xác nhận; mốc tiếp giáp sớm nhất là 15:45 nếu không có chặn khác. Ba tiêu chí mẫu:

- Given T09 là chỗ thường cuối và hai yêu cầu cùng đọc thấy trống, When cả hai xác nhận, Then chỉ một yêu cầu được giữ thành công, yêu cầu còn lại nhận kết quả hết chỗ và hồ sơ vẫn chưa được phân. Điều này tránh hai cam kết cho cùng tài nguyên.
- Given khoảng giữ T là [13:40, 15:45), When yêu cầu khác giữ từ 15:30, Then báo chồng lịch và không xác nhận; yêu cầu bắt đầu 15:45 chỉ được xét tiếp sau kiểm tra bàn giao và các điều kiện khác. Giờ làm bài thường không phải giờ giải phóng phòng.
- Given hai hồ sơ đều đủ điều kiện nhưng chỉ một được T09, When kiểm tra công bố, Then kế hoạch chưa đạt cho đến khi hồ sơ còn lại có chỗ hợp lệ hoặc có quyết định học vụ làm thay đổi nhu cầu. Thành công của một giao dịch không làm toàn bộ kế hoạch đủ chỗ.

**Bài 4.** Bảng quyết định:

| Thay đổi | Xử lý nhu cầu | Lý do |
|---|---|---|
| Công nhận tín chỉ đúng chương trình và có hiệu lực | −1 | Không còn phải dự đúng lần thi này theo xác nhận học vụ |
| Hồ sơ thi lại đã duyệt từ CT-2024-v2 | +1 | Quyền thi và việc thi chung đã được xác nhận, không suy từ cùng mã học phần |
| Danh sách chờ | Không thêm | Chưa có đăng ký và quyền thi được xác nhận |
| Học lại ở lần đăng ký mới | Chờ học vụ, không thêm | Chưa kiểm chứng tiên quyết và quyền thi theo CT-2025-v1; không lấy quyền của lần đăng ký cũ |
| Thi lại đề nghị từ phúc khảo đang chờ | Không thêm | Chưa có kết quả và quyết định quyền thi có hiệu lực |
| Dòng lặp hồ sơ đã có | Không thêm | Một hồ sơ lần thi chỉ tạo một nhu cầu, không xóa hồ sơ gốc |

Nhu cầu cuối là 40 − 1 + 1 = 40. A phân thường 24 − 2 = 22 người, B phân 20 − 2 = 18 người; tổng 40, không dư công suất thường. A01/A02 dành cho hai người hỗ trợ, A24 vẫn là dự phòng tiếp cận. Các tiêu chí mẫu:

1. Given bảng quyết định trên được học vụ xác nhận, When chốt danh sách, Then có 40 hồ sơ duy nhất gắn đúng lần đăng ký/lần thi và chương trình; các hồ sơ chờ có danh mục xử lý riêng. Số tổng đúng chưa đủ nếu liên kết hồ sơ sai.
2. Given các chỗ A01/A02/A24 đã kiểm tra, When nghiệm thu sơ đồ, Then hai chỗ hỗ trợ được phân đúng, A24 còn dự phòng và mỗi phòng còn hai chỗ dự phòng. Phải kiểm chứng cả thuộc tính lẫn số lượng.
3. Given danh sách, thiết bị, nhân sự và khoảng giữ đã xác nhận, When phê duyệt, Then lưu người duyệt và phiên bản kế hoạch cụ thể; thiếu một xác nhận bắt buộc thì không công bố. Phê duyệt bản nháp khác không thay thế xác nhận bản hiện tại.
4. Given thay đổi sau công bố được duyệt, When phát hành bản thay thế, Then lưu bản trước/sau, thời điểm hiệu lực và trạng thái giao thông báo; mọi hồ sơ còn thiếu thông báo có người phụ trách xử lý. Không coi thao tác gửi là bằng chứng đã đến người học.

Bản người học thể hiện mã suất thi, danh tính cần thiết để nhận chỗ, thời gian, địa điểm và hướng dẫn được phép chia sẻ; thông tin cá nhân riêng được gửi theo kênh phù hợp. Bản vận hành hạn chế truy cập có thêm định danh hồ sơ lần thi, phân chỗ, nhu cầu hỗ trợ đã duyệt, danh mục thiết bị, dự phòng, đầu mối xử lý và lịch sử thay đổi. Không cần đưa chẩn đoán vào cả hai bản; chỉ cung cấp thông tin hỗ trợ cần cho người thi hành nhiệm vụ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao không lấy số người trong lớp học phần làm số chỗ thi cần phân?
2. Chỗ tiếp cận được có luôn cộng thêm vào sức chứa của phòng không? Vì sao?
3. Điều gì thay đổi và không thay đổi khi một người chuyển sang máy dự phòng trong cùng suất thi?
4. Tại sao không tự áp dụng phiên bản chính sách mới nhất cho mọi kế hoạch đã công bố?
5. Một máy đã sửa xong nhưng chưa kiểm tra lại có được tính là chỗ hợp lệ để công bố không?
6. Vì sao tổng số dòng phân chỗ bằng số người đủ điều kiện vẫn có thể là phương án sai?

### Đáp án gợi ý cho câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án Câu 1–6</summary>

1. Lớp học phần mô tả lần tổ chức giảng dạy; quyền dự thi còn phụ thuộc lần đăng ký, hồ sơ lần thi, quyết định học vụ và chương trình khóa. Có người rút hoặc được công nhận tín chỉ và có hồ sơ thi lại từ lớp khác, nên phải dùng danh sách đủ điều kiện đã xác nhận.
2. Không. Chỗ tiếp cận thường là tập con của chỗ trong sơ đồ, có thể đồng thời thuộc dự phòng; cộng thêm sẽ đếm hai lần cùng vị trí. Cần kiểm tra số người cần hỗ trợ có thể được cấp tổ hợp chỗ và thiết bị tương thích hay không.
3. Thay đổi phân chỗ, phiên bản sơ đồ, trạng thái máy cũ và lượng dự phòng còn lại; không tăng số người, không tự tạo lần thi hoặc lần đăng ký mới. Lưu liên kết thay thế để bảo toàn truy vết bài làm.
4. Phạm vi hiệu lực và điều khoản chuyển tiếp có thể khác theo khóa, chương trình và thời điểm. Cần cơ sở xác định đúng chính sách cho suất thi rồi đánh giá ảnh hưởng, nếu không sẽ sửa cam kết đã công bố mà thiếu căn cứ.
5. Chưa được, vì yêu cầu sửa không phải bằng chứng đáp ứng cấu hình của lần thi. Chỉ tính khi đã có kiểm tra, người xác nhận và tài nguyên sẵn dùng trong khoảng giữ; trường hợp có điều kiện phải được đóng trước công bố.
6. Có thể một người có hai phân chỗ trong khi người khác thiếu chỗ, hai người dùng chung một vị trí hoặc chỗ không tương thích. Phải đối chiếu định danh và ràng buộc từng dòng, không chỉ kiểm tra tổng.

</details>

## Checklist nghiệm thu

- [ ] Kế hoạch ghi rõ cơ sở, suất thi, chương trình theo khóa, phiên bản chính sách và phạm vi hiệu lực đã xác nhận.
- [ ] Danh sách nhu cầu gắn đúng lần đăng ký/lần thi; hồ sơ học lại, thi lại, phúc khảo, công nhận tín chỉ và danh sách chờ có kết luận học vụ rõ ràng.
- [ ] Các vị trí không đạt được loại theo mã duy nhất; số chỗ hợp lệ và chỗ phân bổ thường tính đúng sau khi giữ dự phòng.
- [ ] Mỗi hồ sơ đủ điều kiện có đúng một phân chỗ hiện hành, không còn hồ sơ thiếu chỗ hoặc dòng lặp không giải trình được.
- [ ] Mỗi vị trí chỉ có một người trong khoảng sử dụng chồng nhau; thử tình huống hai yêu cầu tranh chỗ cuối và chỉ một yêu cầu được xác nhận.
- [ ] Chỗ hỗ trợ và máy dự phòng đáp ứng đúng thuộc tính đã duyệt; kích hoạt dự phòng có phép tính lại số lượng và loại dự phòng còn lại.
- [ ] Cấu hình, phần mềm, quyền sử dụng và cổng nộp bài có xác nhận đạt cho lần thi; không coi tài nguyên chưa kiểm tra là đạt.
- [ ] Khoảng giữ bao gồm chuẩn bị, người kết thúc muộn nhất và bàn giao; đã đối soát lịch phòng, thiết bị, người thi và nhân sự hỗ trợ.
- [ ] Phê duyệt gắn với đúng bản danh sách và sơ đồ; toàn bộ tài nguyên bắt buộc đã được giữ thành công trước công bố.
- [ ] Bản công bố và bản vận hành thống nhất phiên bản; dữ liệu hỗ trợ riêng tư chỉ đến đúng người cần biết, không công khai chẩn đoán.
- [ ] Đổi phòng/chỗ lưu lịch sử, người duyệt, thời điểm hiệu lực, trạng thái thông báo và bảo toàn liên kết dữ liệu bài làm.
- [ ] Hủy hoặc kết thúc sử dụng có xác nhận thu hồi phân bổ, bàn giao và giải phóng đúng tài nguyên, không chỉ đánh dấu hết giờ dự kiến.

## Kết luận

Một phương án phòng thi đạt yêu cầu phải đồng thời trả lời được năm câu hỏi: **đúng người, đúng lần thi, đúng chỗ, đúng thiết bị và đúng thời gian**.

Sức chứa danh nghĩa chỉ là điểm bắt đầu. Căn cứ xác nhận là danh sách đủ điều kiện theo chương trình và chính sách áp dụng, tập chỗ thực sự hợp lệ, khả năng phục vụ nhu cầu hỗ trợ và xác nhận giữ tài nguyên không xung đột. Sau công bố, mọi thay đổi cần giữ được tính nhất quán giữa sơ đồ, người dự thi, lần thi và thông tin mà các bên đang sử dụng.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để đối chiếu nội dung quản lý thi. Quy định của các hệ thống thi quốc tế không tự động áp dụng cho cơ sở đào tạo Việt Nam; khi vận dụng phải chốt văn bản và phiên bản mà cơ sở thực sự áp dụng. Liên kết dẫn trang gốc chính thức để tra đúng tên tài liệu, không giả định một đường dẫn bản PDF hay một niên bản cụ thể.

1. **Cambridge International Education, Cambridge Handbook**, các phần chuẩn bị và tổ chức kỳ thi. Trang chính thức: [Cambridge International](https://www.cambridgeinternational.org/).
   Tra cứu yêu cầu về phòng thi, bố trí chỗ, tài liệu và thiết bị; dùng để xây dựng câu hỏi kiểm tra điều kiện tổ chức, không sao chép thành chính sách An Minh.
2. **Joint Council for Qualifications (JCQ), Instructions for conducting examinations (ICE)**. Trang chính thức: [JCQ](https://www.jcq.org.uk/).
   Tra cứu hướng dẫn tổ chức phòng thi, sơ đồ chỗ, thiết bị và công việc trước/trong buổi thi; chọn phiên bản tương ứng với hệ thống thi cần đối chiếu.
3. **Joint Council for Qualifications (JCQ), Access Arrangements and Reasonable Adjustments**. Trang chính thức: [JCQ](https://www.jcq.org.uk/).
   Tra cứu cách gắn hỗ trợ đã được chấp thuận với điều kiện thi và hồ sơ vận hành; không coi ví dụ thêm giờ hay dự phòng trong bài là định mức từ JCQ.
4. **Bộ Giáo dục và Đào tạo, Thông tư 08/2021/TT-BGDĐT ban hành Quy chế đào tạo trình độ đại học**. Trang chính thức: [Bộ Giáo dục và Đào tạo](https://moet.gov.vn/).
   Tra cứu khung đánh giá kết quả học tập và trách nhiệm cụ thể hóa quy định đào tạo; kiểm tra văn bản sửa đổi, thay thế và quy chế cơ sở trước khi xác nhận quyền dự thi hoặc công nhận tín chỉ.

