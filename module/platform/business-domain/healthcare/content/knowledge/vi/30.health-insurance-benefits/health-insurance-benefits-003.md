# Kiểm tra quyền lợi tại tiếp nhận và kiểm tra lại khi phát sinh dịch vụ

> **Trọng tâm bài học:** Tạo mốc đối chiếu hành chính tại tiếp nhận, rồi kiểm tra lại đúng phần thay đổi của dòng dịch vụ thay vì dùng một cờ chung cho cả lượt khám. **Nguyên tắc cốt lõi:** Mỗi kết quả phải gắn đúng hồ sơ, lượt khám, phạm vi và phiên bản bằng chứng; dữ liệu chưa đủ phải giữ trạng thái chưa xác định, không tự chuyển thành phần người bệnh chịu.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt phạm vi mốc tiếp nhận với phạm vi kiểm tra lại khi thêm hoặc sửa một dòng dịch vụ.
2. Lập bản ghi đối chiếu liên kết hồ sơ, lượt khám, dòng dịch vụ, yêu cầu và phiên bản bằng chứng.
3. Kiểm chứng bảng phân bổ tạm tính có phần chưa xác định bằng phép cộng theo dòng và toàn lượt.
4. Thiết kế cách xử lý sự kiện lặp, phản hồi cũ đến muộn và sửa liên kết hồ sơ mà giữ lịch sử.
5. Viết tiêu chí nghiệm thu về quyền truy cập và bàn giao hành chính, tách khỏi quyết định tiếp cận dịch vụ, giao dịch và chi trả thực tế.

Trong một lượt khám, thông tin quyền lợi được ghi nhận lúc tiếp nhận có thể chưa bao quát dịch vụ phát sinh sau đó. Bài toán nghiệp vụ là xác định hệ thống đã đối chiếu **đối tượng nào, với bằng chứng nào, cho phạm vi dịch vụ nào**, rồi giữ được mối nối giữa lần kiểm tra đầu và các lần kiểm tra lại.

Bài học này chỉ xét vận hành hành chính trong cơ sở y tế: nhận diện hồ sơ, liên kết lượt khám, đối chiếu dữ liệu quyền lợi, quản lý phiên bản và lập bảng phân bổ viện phí tạm tính. Mọi mã, phản hồi, trạng thái và số tiền trong ví dụ đều giả lập. Các quy ước dùng để thực hành không đại diện cho quy định bảo hiểm, cam kết chi trả hoặc nghĩa vụ thực tế của bất kỳ bên nào.

Việc thiếu bằng chứng, đang chờ phản hồi hoặc có xung đột dữ liệu chỉ tạo ra công việc đối chiếu hành chính. Không dùng các trạng thái trong bài để quyết định chẩn đoán, điều trị, tiếp cận cấp cứu hay khả năng được tiếp nhận dịch vụ. Bài cũng không hướng dẫn nộp hồ sơ yêu cầu chi trả, thu tiền, hoàn tiền hoặc tư vấn pháp lý, tài chính.

## 1. Hai thời điểm kiểm tra có hai phạm vi khác nhau

### 1.1. Kiểm tra tại tiếp nhận: tạo mốc đối chiếu ban đầu

Khi tiếp nhận, nhân viên cần biết hồ sơ người bệnh nào đang được dùng, lượt khám nào đã được mở và bộ dữ liệu quyền lợi nào được cung cấp cho lượt đó. Kết quả công việc là một bản ghi có thể truy vết, không phải một cờ duy nhất áp dụng cho mọi dịch vụ trong tương lai.

Một mốc đối chiếu ban đầu cần trả lời được:

- Hồ sơ nội bộ nào đã được đối chiếu với mã quyền lợi giả lập nào?
- Đang kiểm tra cho lượt khám nào, không chỉ cho một lịch hẹn?
- Nguồn bằng chứng là gì, mã bản ghi và phiên bản nào?
- Bằng chứng được ghi nhận lúc nào, đề cập khoảng thời gian nào và có thiếu thông tin gì?
- Phạm vi hiện biết gồm những dòng dịch vụ và phiên bản nào?
- Có thể lập phân bổ tạm tính cho dòng nào, dòng nào vẫn chưa đủ dữ liệu?
- Ai thực hiện, ai được xem và có việc đối chiếu nào còn mở?

Nếu chưa có dòng dịch vụ cụ thể, mốc ban đầu chỉ ghi nhận phần thông tin hành chính đã đối chiếu được. Trường phạm vi dịch vụ phải thể hiện “chưa có dòng dịch vụ”, không ghi “tất cả”.

### 1.2. Kiểm tra khi phát sinh dịch vụ: đánh giá phần thay đổi

Khi một dòng dịch vụ được thêm vào hoặc thay đổi, hệ thống cần xác định mốc cũ còn dùng được cho phần nào. Một phản hồi từng khớp với hồ sơ không tự chứng minh rằng nó bao quát dòng dịch vụ mới.

Kiểm tra lại tập trung vào phần chênh lệch:

- Dòng dịch vụ mới thuộc chỉ định nào và lượt khám nào?
- Mã dịch vụ, số lượng, phiên bản giá giả lập hoặc phạm vi hành chính có thay đổi không?
- Bộ bằng chứng trước có thực sự nhắc đến dòng này hoặc phạm vi tương ứng không?
- Có bằng chứng mới, sửa mã quyền lợi hay thay đổi liên kết hồ sơ không?
- Phân bổ tạm tính cũ còn phù hợp ở dòng nào và cần thay ở dòng nào?
- Bản ghi nào sẽ được dùng làm mốc hiện hành sau lần đối chiếu mới?

Có thể tái sử dụng phần bằng chứng còn phù hợp, nhưng phải lưu rõ căn cứ tái sử dụng và phạm vi. Không cần xóa kết quả cũ hoặc tự động kiểm tra lại mọi dòng nếu chỉ một dòng thay đổi.

| Nội dung | Tại tiếp nhận | Khi phát sinh hoặc thay đổi dịch vụ |
|---|---|---|
| Điểm khởi phát | Mở hoặc đối chiếu thông tin cho lượt khám | Có sự kiện ảnh hưởng đến phạm vi đã kiểm tra |
| Đối tượng chính | Hồ sơ, lượt khám, mã quyền lợi và phạm vi dịch vụ đã biết | Dòng dịch vụ và phiên bản cụ thể, cùng mốc đối chiếu trước |
| Kết quả cần lưu | Mốc ban đầu, bằng chứng, điểm chưa rõ | Phần thay đổi, bằng chứng mới, mốc thay thế hoặc việc cần làm rõ |
| Cách dùng số tiền | Chỉ tạm tính khi có đủ dữ liệu giả lập | Tính lại đúng dòng bị ảnh hưởng, giữ lịch sử trước đó |
| Điều không được suy ra | Mọi dịch vụ sau đó đều đã được bao quát | Phản hồi mới cho một dòng có hiệu lực cho mọi dòng khác |

## 2. Phân biệt các đối tượng để không kiểm tra nhầm

| Đối tượng | Vai trò trong nghiệp vụ | Sai lệch cần tránh |
|---|---|---|
| Hồ sơ người bệnh | Danh tính nội bộ và các liên kết định danh đã được kiểm tra | Dùng tên gần giống để gắn nhầm bằng chứng quyền lợi |
| Lịch hẹn | Kế hoạch đến cơ sở tại một thời điểm | Coi hai lịch hẹn là hai lượt khám đã phát sinh |
| Lượt khám | Ngữ cảnh vận hành được tiếp nhận, liên kết các hoạt động liên quan | Lấy kết quả của lượt trước làm kết quả hiện hành cho lượt mới |
| Chỉ định dịch vụ | Yêu cầu nghiệp vụ chứa một hoặc nhiều dòng dịch vụ | Coi kiểm tra một chỉ định đồng nghĩa đã kiểm tra mọi dòng |
| Dòng dịch vụ | Đơn vị cần đối chiếu về phạm vi, số lượng và giá tạm tính | Gắn kết quả chỉ bằng mã dịch vụ, làm lẫn các dòng giống nhau |
| Kết quả dịch vụ | Nội dung đầu ra có mã và phiên bản riêng | Dùng bản sửa kết quả như bằng chứng tự động làm thay đổi quyền lợi |
| Bản ghi quyền lợi giả lập | Dữ liệu được cung cấp về một bên chi trả và phạm vi hành chính | Coi dữ liệu này là số tiền đã được thanh toán |
| Lần kiểm tra | Hoạt động nhận, đối chiếu và ghi kết quả hành chính | Ghi đè lần cũ nên không giải thích được tại sao dữ liệu đổi |
| Bảng phân bổ tạm tính | Bản nháp mô tả các phần dự kiến do từng bên chịu và phần chưa xác định | Coi bản nháp là hóa đơn, công nợ hoặc lệnh thu tiền |

Mối liên kết tối thiểu của một kết quả kiểm tra lại nên chỉ ra hồ sơ đã nhận diện, lượt khám, dòng dịch vụ, phiên bản dòng và bằng chứng đã dùng. Mã lịch hẹn có thể lưu như thông tin nguồn nhưng không thay được mã lượt khám.

Ví dụ, hai dòng cùng mã dịch vụ giả lập `DV-HC-A` trong cùng lượt khám vẫn có thể là hai đối tượng riêng `LINE-A1` và `LINE-A2`. Kết quả cho `LINE-A1/v1` không được tự gắn sang `LINE-A2/v1` chỉ vì mã dịch vụ giống nhau.

## 3. Đọc bằng chứng theo nguồn, phạm vi và phiên bản

### 3.1. Một phản hồi “đã nhận” chưa đủ để nói “đã đối chiếu”

Trong mô hình thực hành, phản hồi có thể đến từ bộ dữ liệu mô phỏng hoặc do người có quyền nhập vào màn hình đối chiếu. Hệ thống cần tách ít nhất ba việc:

1. **Đã nhận dữ liệu:** Có bản ghi đến và có mã nguồn.
2. **Đã đối chiếu liên kết:** Đã kiểm tra bản ghi có khớp hồ sơ, lượt khám và đối tượng yêu cầu không.
3. **Đã xác định phạm vi sử dụng:** Đã biết phần dữ liệu nào có thể dùng trong bản phân bổ tạm tính hiện tại.

Phản hồi đến đúng định dạng nhưng sai hồ sơ chỉ đáp ứng bước đầu. Phản hồi đúng hồ sơ nhưng không bao quát dòng mới vẫn chưa đủ cho bước ba của dòng đó.

### 3.2. Các chiều thời gian cần tách riêng

- **Thời điểm ghi nhận:** Khi hệ thống nội bộ nhận hoặc nhập bằng chứng.
- **Thời điểm nguồn phát hành:** Khi bản ghi mô phỏng được nguồn tạo hoặc sửa.
- **Khoảng thời gian được bằng chứng nhắc đến:** Khoảng áp dụng được ghi trong chính dữ liệu, nếu có.
- **Thời điểm nghiệp vụ đang đối chiếu:** Thời điểm gắn với lượt khám hoặc dòng dịch vụ.
- **Thời điểm lập bản phân bổ:** Khi hệ thống tạo bản tạm tính từ dữ liệu đã chọn.

Không tự đặt một thời hạn hết giá trị chung, chẳng hạn “mọi lần kiểm tra đều dùng được trong 24 giờ”. Nếu dữ liệu hoặc cấu hình bài toán chưa xác định điều kiện tái sử dụng, hệ thống phải thể hiện phần chưa rõ thay vì tự đặt quy tắc bảo hiểm.

Bản ghi mới nhận cũng chưa chắc là phiên bản mới nhất. Một phản hồi cũ có thể đến muộn hơn phản hồi mới. Thứ tự nhận không được thay thế việc đối chiếu mã phiên bản và quan hệ thay thế.

### 3.3. Khi nào cần đánh dấu mốc cũ cần xem lại?

Trong mô hình này, một sự kiện cần được đánh giá ảnh hưởng khi làm thay đổi một trong các thành phần đã dùng để kiểm tra:

- Liên kết hồ sơ hoặc mã quyền lợi.
- Lượt khám hoặc ngữ cảnh hành chính được đối chiếu.
- Danh sách dòng dịch vụ nằm trong phạm vi.
- Phiên bản dòng, số lượng hoặc phiên bản giá tạm tính.
- Phiên bản bằng chứng và nội dung liên quan.
- Trạng thái còn hiệu lực của dòng, ví dụ dòng đã bị hủy trong mô phỏng.
- Kết quả xử lý một mâu thuẫn dữ liệu trước đó.

Đánh dấu cần xem lại không đồng nghĩa phủ nhận toàn bộ lịch sử. Cần lưu sự kiện gây ảnh hưởng, tập dòng bị ảnh hưởng và phần nào vẫn còn dùng được. Nếu một phiên bản hồ sơ thay đổi, không mặc nhiên coi đó là cùng người chỉ dựa trên tên; việc xác nhận liên kết thuộc quy trình nhận diện có người chịu trách nhiệm riêng.

## 4. Luồng kiểm tra tại tiếp nhận

### Bước 1: Xác định đúng hồ sơ và lượt khám

Nhân viên chọn hồ sơ đã được nhận diện trong phạm vi quyền hạn và xác định lượt khám đang làm việc. Khi xuất hiện hai lịch hẹn gần nhau, cần đánh dấu nghi trùng lịch và đối chiếu nguồn tạo lịch. Không mở thêm bản ghi kiểm tra chỉ để hợp thức hóa hai lịch hẹn nếu thực chất đang làm việc với một lượt khám.

Nếu nghi có hai hồ sơ của cùng người, tạo việc rà soát liên kết. Không tự gộp hồ sơ, không tự chuyển bằng chứng giữa hai mã và không công bố thông tin của hồ sơ này trên màn hình hồ sơ kia.

### Bước 2: Lập yêu cầu đối chiếu ban đầu

Yêu cầu ghi rõ mã lần kiểm tra, mục đích “tại tiếp nhận”, hồ sơ, lượt khám, tham chiếu dữ liệu quyền lợi, các dòng dịch vụ đã biết và phiên bản của chúng.

Nếu chưa có dịch vụ, phạm vi là thông tin hành chính đầu vào. Những trường chưa có phải được biểu diễn là thiếu hoặc chưa xác định, không thay bằng giá trị mặc định làm người dùng tưởng đã kiểm tra.

### Bước 3: Gắn bằng chứng và kiểm tra liên kết

Người xử lý kiểm tra:

- Mã nguồn, phiên bản và nguồn gốc bằng chứng có xác định được không?
- Dữ liệu nhận diện trong bằng chứng có đủ để nối vào hồ sơ theo quy trình mô phỏng không?
- Bằng chứng có nhắc đúng phạm vi thời gian và đối tượng đang được hỏi không?
- Có xung đột với bản ghi đang được dùng không?
- Có trường cần người phụ trách đối chiếu làm rõ không?

Chỉ lưu những dữ liệu cần thiết. Một bản tóm tắt phạm vi quyền lợi không cần kéo toàn bộ nội dung kết quả dịch vụ vào màn hình tiếp nhận.

### Bước 4: Ghi mốc ban đầu

Mốc được lưu theo dạng bất biến: mã lần kiểm tra, kết quả đối chiếu, phạm vi, bằng chứng, người xử lý và thời điểm. Nếu có sai sót sau đó, tạo bản ghi sửa hoặc bản thay thế có lý do, không sửa âm thầm mốc đã dùng.

Giao diện cần phân biệt “đã đối chiếu thông tin ban đầu” với “đã có bằng chứng cho từng dòng dịch vụ”. Có thể hiển thị hai dòng thông báo cùng lúc:

> Thông tin hành chính của lượt khám đã được đối chiếu theo bằng chứng EVD-01/v1. Phạm vi hiện tại chỉ gồm LINE-A/v1; dịch vụ phát sinh cần đối chiếu riêng.

### Bước 5: Chuyển phần việc còn mở

Bản bàn giao nên cho biết mã việc, nội dung thiếu, người phụ trách, phạm vi bị ảnh hưởng và kênh cập nhật nội bộ. Không chỉ ghi chung “chờ bảo hiểm” vì người nhận không biết đang chờ phản hồi, đang xác minh danh tính hay đang xử lý phiên bản mâu thuẫn.

## 5. Luồng kiểm tra lại khi dịch vụ phát sinh

### 5.1. Nhận sự kiện và xác định chênh lệch

Một sự kiện thêm dòng dịch vụ cần mang mã sự kiện, mã dòng, phiên bản và lượt khám. Bộ phận đối chiếu so sánh với phạm vi của mốc hiện hành:

- Dòng mới hoàn toàn: tạo phạm vi đối chiếu bổ sung.
- Dòng đã có nhưng thay số lượng hoặc dữ liệu giá giả lập: kiểm tra tác động đến bản phân bổ.
- Chỉ gửi lặp cùng sự kiện, không đổi phiên bản: liên kết vào việc đang có, không tạo bản ghi nghiệp vụ trùng.
- Đã đổi hồ sơ hoặc mã quyền lợi: đánh giá lại liên kết, không chỉ tính lại tiền.
- Dòng đã bị hủy: không coi phản hồi đến muộn là lệnh khôi phục dòng.

Cơ chế chống lặp phải dựa trên định danh ổn định của sự kiện hoặc yêu cầu. Không chỉ dùng mã dịch vụ vì hai dòng dịch vụ khác nhau có thể cùng mã.

### 5.2. Lập lần kiểm tra mới có tham chiếu mốc trước

Lần mới phải chỉ ra:

- Mốc trước đang tham chiếu.
- Lý do kiểm tra lại.
- Các thành phần thay đổi.
- Phạm vi cần kiểm tra và phiên bản đầu vào.
- Bộ bằng chứng được dùng lại, bộ bằng chứng mới cần nhận.
- Các dòng không bị ảnh hưởng.

Điểm quan trọng là hệ thống giải thích được vì sao bản mới khác bản cũ. Chỉ có hai con số trước và sau mà thiếu lý do, bằng chứng và phiên bản thì chưa đủ cho đối chiếu.

### 5.3. Gắn phản hồi đúng yêu cầu

Một phản hồi được nối về mã yêu cầu đã phát sinh ra nó, không tự đưa vào màn hình lượt khám đang mở gần nhất.

Trước khi dùng phản hồi, hệ thống đối chiếu lại xem đầu vào của dòng có đổi trong lúc chờ không. Nếu yêu cầu kiểm tra `LINE-B/v1` nhưng dòng đã sang `LINE-B/v2`, phản hồi được lưu cho yêu cầu cũ và tạo cảnh báo phạm vi không còn khớp. Người dùng không được nhìn thấy phản hồi này như kết quả hiện hành của `v2`.

### 5.4. Tạo mốc mới và bản phân bổ tạm tính mới

Khi đủ bằng chứng hành chính, người có quyền xác nhận hoàn thành bước đối chiếu. Hệ thống tạo mốc mới, gắn phạm vi cụ thể và lưu quan hệ với mốc trước.

Bản phân bổ tạm tính mới phải tham chiếu các lần kiểm tra và phiên bản dòng đã dùng. Một dòng không bị ảnh hưởng có thể tiếp tục dùng mốc trước; dòng mới dùng mốc bổ sung. “Mốc hiện hành” vì thế có thể là một tập tham chiếu theo dòng, không bắt buộc là một cờ chung duy nhất cho cả lượt khám.

### 5.5. Bàn giao chênh lệch, không tự thực hiện giao dịch

Bản bàn giao cho bộ phận đối chiếu viện phí chỉ chứa phần chênh lệch tạm tính và nguyên nhân. Nó không tạo khoản thu thực tế, khoản hoàn thực tế hoặc yêu cầu chi trả ra ngoài.

Nếu đã có nghiệp vụ tài chính ở hệ thống khác, thay đổi bằng chứng phải tạo một việc rà soát có liên kết phù hợp. Không sửa lịch sử thu tiền để làm cho số cũ khớp với bản tạm tính mới.

### 5.6. Sơ đồ đối chiếu bổ sung theo phạm vi

```mermaid
flowchart TD
    A["Mốc tiếp nhận đã lưu cho các dòng đã biết"] --> B["Nhận sự kiện thay đổi dòng dịch vụ"]
    B --> C{"Sự kiện đã được xử lý?"}
    C -->|Có| D["Liên kết công việc đã có, không nhân đôi"]
    C -->|Chưa| E["Chốt dòng bị ảnh hưởng, phiên bản và mốc trước"]
    E --> F{"Bằng chứng khớp yêu cầu, hồ sơ và phạm vi hiện hành?"}
    F -->|Chưa| G["Giữ phần chưa xác định, mở việc làm rõ dữ liệu"]
    G --> H["Nhận dữ liệu bổ sung hoặc thông tin thay đổi"]
    H --> E
    F -->|Có| I["Lưu mốc mới và căn cứ tái sử dụng theo dòng"]
    I --> J["Tạo bản phân bổ nháp mới, giữ các bản cũ"]
    J --> K["Bàn giao chênh lệch hành chính theo quyền hạn"]
    D --> K
```

Nhánh “chưa khớp” chỉ mở công việc làm rõ dữ liệu, không chặn tiếp nhận, dịch vụ hoặc cấp cứu. Khi đầu vào lại đổi trong thời gian chờ, bước E phải chốt phạm vi mới trước khi đánh giá bằng chứng; không gán phản hồi cũ sang phiên bản mới bằng cách đổi nhãn.

## 6. Mô hình dữ liệu và trạng thái phục vụ phân tích

### 6.1. Dữ liệu tối thiểu của một lần kiểm tra

| Nhóm | Trường minh họa | Ý nghĩa |
|---|---|---|
| Định danh | checkId, requestId, triggerEventId | Nhận biết lần kiểm tra, yêu cầu và sự kiện gây ra nó |
| Ngữ cảnh | patientRecordId, encounterId | Chỉ đúng hồ sơ và lượt khám |
| Dữ liệu quyền lợi | coverageRef, coverageVersion | Tham chiếu bản ghi giả lập đã được đối chiếu |
| Phạm vi | lineId, lineVersion, quantity, priceVersion | Đóng băng đầu vào của từng dòng |
| Bằng chứng | evidenceRef, evidenceVersion, sourceRef | Biết chính xác dữ liệu nào làm căn cứ |
| Thời gian | requestedAt, receivedAt, sourceIssuedAt, assessedAt | Tách thời gian yêu cầu, tiếp nhận và đối chiếu |
| Kết quả | evidenceState, scopeState, unresolvedReason | Phân biệt dữ liệu nhận được với phạm vi có thể sử dụng |
| Lịch sử | previousCheckId, supersedesRef, changeReason | Nối lần đầu với lần kiểm tra lại hoặc bản sửa |
| Trách nhiệm | performedBy, reviewedBy, accessPurpose | Ai xử lý và theo mục đích nào |
| Tạm tính | allocationDraftId, allocationVersion | Bản nháp nào đã sử dụng kết quả này |

Các tên trường trên là gợi ý mô hình nội bộ cho bài tập, không phải tên trường bắt buộc của một tiêu chuẩn hoặc hệ thống bảo hiểm có thật.

### 6.2. Không dùng một cột “được/không được” cho mọi ý nghĩa

Có thể tách hai trục trạng thái giả lập:

| Trục | Giá trị minh họa | Cách hiểu |
|---|---|---|
| Tình trạng bằng chứng | Chưa nhận, đã nhận, có xung đột, cần bổ sung | Dữ liệu đầu vào đã có và có nhất quán không |
| Tình trạng phạm vi | Chưa đối chiếu, đã đối chiếu trong phạm vi ghi nhận, cần xem lại, đã được bản mới thay thế | Kết quả hiện đáp ứng phạm vi nào |

Một lần kiểm tra có thể “đã nhận” nhưng phạm vi vẫn “chưa đối chiếu”. Một dòng khác có thể “đã đối chiếu trong phạm vi ghi nhận” nhưng cần xem lại sau khi số lượng thay đổi.

“Không tìm thấy bản ghi phù hợp” phải là một kết quả đối chiếu dữ liệu có phạm vi và lý do. Không chuyển nó thành quyết định bảo hiểm cuối cùng hay tự động quy toàn bộ viện phí cho người bệnh.

### 6.3. Quy tắc bất biến của mô hình thực hành

1. Không có mốc kiểm tra hiện hành nếu không xác định được hồ sơ, lượt khám và phạm vi tương ứng.
2. Kết quả kiểm tra không được bao quát thêm dòng phát sinh chỉ bằng cách sửa một cờ ở cấp lượt khám.
3. Bản ghi đã dùng để lập phân bổ phải truy xuất được bằng chứng và phiên bản đầu vào.
4. Phản hồi đến muộn không được ghi đè mốc mới hơn mà không đối chiếu quan hệ phiên bản.
5. Chưa biết số tiền khác với số tiền bằng không.
6. Bản phân bổ tạm tính không tự ghi nhận thanh toán, hoàn tiền hoặc quyết định chi trả.
7. Việc sửa liên kết hồ sơ phải giữ dấu vết, có người có quyền xác nhận và đánh giá lại các mốc liên quan.
8. Trạng thái đối chiếu hành chính không được sử dụng như quyết định tiếp cận cấp cứu hoặc điều trị.

## 7. Sản phẩm mẫu: có thêm dịch vụ sau tiếp nhận

### 7.1. Dữ liệu giả lập

Cơ sở mô phỏng sử dụng các bản ghi sau:

| Đối tượng | Mã và nội dung |
|---|---|
| Hồ sơ đã nhận diện | HS-GIA-031 |
| Lịch hẹn đang được xử lý | LH-GIA-031 |
| Lượt khám duy nhất của tình huống | LK-GIA-031 |
| Chỉ định hành chính trong bài tập | CD-GIA-031 |
| Dòng đã có lúc tiếp nhận | LINE-A/v1, mã DV-HC-A, số lượng 1, giá giả lập 300.000 đồng |
| Dòng phát sinh sau tiếp nhận | LINE-B/v1, mã DV-HC-B, số lượng 1, giá giả lập 200.000 đồng |
| Bên chi trả mô phỏng | BH-GIA |
| Bên còn lại trong bảng tạm tính | NB-GIA |
| Bằng chứng đầu | EVD-031/v1, chỉ có phạm vi LINE-A/v1 |
| Bằng chứng bổ sung | EVD-031/v2, giữ dữ liệu của A và bổ sung dữ liệu cho B |

Tên dịch vụ không mô tả xét nghiệm, thuốc hoặc can thiệp. Mục đích bài tập chỉ là kiểm tra tính nhất quán của liên kết và bản nháp phân bổ.

Bộ dữ liệu cung cấp trực tiếp các khoản tạm tính:

- Với LINE-A/v1: BH-GIA 180.000 đồng, NB-GIA 120.000 đồng.
- Với LINE-B/v1: chỉ khi EVD-031/v2 đã được đối chiếu đúng phạm vi mới có dữ liệu tạm tính BH-GIA 80.000 đồng, NB-GIA 120.000 đồng.
- EVD-031/v1 không chứa căn cứ tạm tính cho LINE-B/v1.
- Không có bên thứ ba khác trong tình huống; không có thu, hoàn hay nộp hồ sơ thực tế.

Các khoản này là dữ kiện độc lập của bài tập, không dùng để suy ra tỷ lệ chi trả hoặc quy tắc bảo hiểm cho dịch vụ khác.

### 7.2. Mốc đầu tại tiếp nhận

Tại sự kiện T0, nhân viên xác định HS-GIA-031 và mở LK-GIA-031 từ LH-GIA-031. Khi đó chỉ có LINE-A/v1.

Lần kiểm tra CK-031-01 ghi nhận:

- Hồ sơ: HS-GIA-031.
- Lượt khám: LK-GIA-031.
- Phạm vi: LINE-A/v1.
- Bằng chứng: EVD-031/v1.
- Kết quả hành chính: đã đối chiếu trong phạm vi ghi nhận.
- Bản phân bổ nháp PB-031/v1: tổng 300.000 đồng, BH-GIA 180.000 đồng, NB-GIA 120.000 đồng.

Mốc này không nói gì về LINE-B vì dòng B chưa tồn tại trong phạm vi đầu vào.

### 7.3. Dịch vụ phát sinh và khoảng dữ liệu chưa xác định

Tại T1, sự kiện EV-ADD-B tạo LINE-B/v1 trong cùng lượt khám. Hệ thống tạo CK-031-02, tham chiếu CK-031-01 và ghi lý do “bổ sung dòng dịch vụ”.

Trong lúc chưa đối chiếu xong EVD-031/v2, bản nháp PB-031/v2 thể hiện:

| Dòng | Giá giả lập | BH-GIA tạm tính | NB-GIA tạm tính | Phần chưa xác định |
|---|---:|---:|---:|---:|
| LINE-A/v1 | 300.000 | 180.000 | 120.000 | 0 |
| LINE-B/v1 | 200.000 | Chưa xác định | Chưa xác định | 200.000 |
| Tổng phần đã biết và chưa xác định | 500.000 | 180.000 | 120.000 | 200.000 |

Đơn vị: đồng giả lập.

Các cột BH-GIA và NB-GIA ở hàng tổng là tổng phần đã xác định, chưa phải tổng phần cuối cùng của mỗi bên cho toàn lượt. Phần chưa xác định 200.000 đồng không được cộng vào NB-GIA như một nghĩa vụ đã xác nhận.

Phép kiểm tra nội bộ tại thời điểm này là:

```text
500.000 = 180.000 + 120.000 + 200.000
Tổng giá giả lập = phần BH-GIA đã biết + phần NB-GIA đã biết + phần chưa xác định
```

### 7.4. Đối chiếu lại bằng phiên bản bổ sung

Tại T2, EVD-031/v2 được nhận. Nhân viên kiểm tra phản hồi khớp CK-031-02, HS-GIA-031, LK-GIA-031 và LINE-B/v1; dữ liệu của LINE-A/v1 trong bộ mô phỏng không thay đổi.

CK-031-02 lưu cả tham chiếu mốc trước và bằng chứng bổ sung. Bản nháp PB-031/v3 trở thành bản tạm tính hiện hành:

| Dòng | Giá giả lập | BH-GIA tạm tính | NB-GIA tạm tính | Phần chưa xác định |
|---|---:|---:|---:|---:|
| LINE-A/v1 | 300.000 | 180.000 | 120.000 | 0 |
| LINE-B/v1 | 200.000 | 80.000 | 120.000 | 0 |
| Tổng | 500.000 | 260.000 | 240.000 | 0 |

Đơn vị: đồng giả lập.

Kiểm tra lại phép cộng:

```text
LINE-A: 300.000 = 180.000 + 120.000
LINE-B: 200.000 =  80.000 + 120.000
Tổng:   500.000 = 260.000 + 240.000
```

Thay đổi từ PB-031/v2 sang PB-031/v3 là chuyển 200.000 đồng từ phần chưa xác định sang hai khoản tạm tính đã có dữ liệu. Không có khoản tiền nào được thu hoặc chi từ phép chuyển này.

### 7.5. Chuỗi lưu vết cần giữ

```text
LH-GIA-031
  -> LK-GIA-031 gắn với HS-GIA-031
     -> LINE-A/v1
        -> CK-031-01 dùng EVD-031/v1
        -> PB-031/v1
     -> EV-ADD-B tạo LINE-B/v1
        -> CK-031-02 tham chiếu CK-031-01
        -> PB-031/v2: B còn 200.000 chưa xác định
        -> nhận và đối chiếu EVD-031/v2
        -> PB-031/v3: A 300.000, B 200.000 đã có phân bổ tạm tính
```

EVD-031/v1, CK-031-01 và PB-031/v1 không bị xóa. Khi xem PB-031/v3, người có quyền phải lần ngược được về phạm vi đầu tiên và hiểu lý do phát sinh CK-031-02.

### 7.6. Những lựa chọn thiết kế và lý do

1. **Đối chiếu theo dòng và phiên bản:** CK-031-01 chỉ bao quát A, CK-031-02 bổ sung B. Cách này giữ được phần A không đổi và chỉ rõ vì sao chưa có dữ liệu cho B tại T1.
2. **Tách số chưa biết khỏi số bằng không:** PB-031/v2 giữ 200.000 đồng ở cột chưa xác định, thay vì gán cho NB-GIA. Nhờ đó tổng vẫn kiểm được mà không tạo nghĩa vụ giả định.
3. **Giữ các bản nháp và bằng chứng cũ:** PB-031/v3 có thể truy lại v2 và v1 cùng CK, EVD đã dùng. Người rà soát giải thích được chênh lệch bằng dữ kiện, thay vì chỉ thấy con số cuối.
4. **Tách bản nháp với hành động bên ngoài:** Đầu ra là bộ bản ghi và tiêu chí nghiệm thu dưới đây, không phải lệnh thu, hoàn hoặc yêu cầu chi trả. Vai trò đối chiếu chỉ xác nhận phạm vi dữ liệu được giao.

### 7.7. Bộ tiêu chí nghiệm thu đầu-cuối

| Mã | Given: dữ kiện đã có | When: sự kiện | Then: đầu ra phải kiểm chứng được |
|---|---|---|---|
| AC-01 | HS-GIA-031, LH-GIA-031; chỉ có A/v1 và EVD-031/v1 | Tạo mốc tiếp nhận | CK-031-01 gắn LK-GIA-031 và A/v1; PB-031/v1 có 300.000 = 180.000 + 120.000 đồng; không ghi B trong phạm vi |
| AC-02 | Đã có CK-031-01 | Nhận EV-ADD-B lần đầu, chưa đủ bằng chứng cho B | Tạo một CK-031-02 tham chiếu mốc trước; PB-031/v2 giữ A, ghi B còn 200.000 đồng chưa xác định |
| AC-03 | EV-ADD-B đã được xử lý trong cùng phạm vi | Nhận lại đúng mã sự kiện và phiên bản | Liên kết lần nhận lặp với việc đã có; vẫn một B/v1 và một CK-031-02, không nhân đôi tổng giá giả lập |
| AC-04 | A và B vẫn ở v1; EVD-031/v2 khớp CK-031-02 và phạm vi | Vai trò được giao hoàn thành đối chiếu | PB-031/v3 có 500.000 = 260.000 + 240.000 đồng; lưu căn cứ theo dòng, người thực hiện và lý do; không sửa PB-031/v1 hoặc v2 |
| AC-05 | Nhánh độc lập: B đã sang v2, yêu cầu cũ hỏi B/v1 | Phản hồi cho B/v1 đến muộn | Lưu phản hồi với yêu cầu cũ, đánh dấu chưa khớp phạm vi hiện hành và mở việc cho B/v2; không suy ra số tiền v2 hoặc cộng nhánh này vào tổng chính |
| AC-06 | Vai trò tiếp nhận chỉ có quyền xem tóm tắt hành chính | Xem CK-031-02 hoặc gặp trạng thái chờ đối chiếu | Chỉ hiện dữ liệu được cấp; không lộ nội dung kết quả dịch vụ, không tạo giao dịch hoặc quyết định từ chối tiếp cận dịch vụ hay cấp cứu |

Bộ sản phẩm gồm các mốc CK, phiên bản PB, chuỗi bằng chứng và sáu tiêu chí trên. Các nhánh ngoại lệ dưới đây mở rộng điều kiện kiểm chứng, không tự bổ sung quy tắc bảo hiểm ngoài dữ kiện giả lập.

## 8. Các nhánh ngoại lệ cần mô hình hóa

### 8.1. Hai lịch hẹn có dấu hiệu trùng

Giả sử LH-GIA-031B có cùng hồ sơ và thông tin gần giống LH-GIA-031. Màn hình tiếp nhận hiển thị nghi trùng để người phụ trách đối chiếu. Dữ liệu hai lịch được giữ, không tự xóa một lịch và không tự sinh hai lượt khám.

Nếu xác nhận chỉ một lượt LK-GIA-031, việc kiểm tra quyền lợi gắn với lượt đó. Sự kiện gửi lặp từ lịch còn lại không được tạo thêm một bản phân bổ cho cùng dòng dịch vụ.

### 8.2. Phát hiện hồ sơ trùng sau mốc đầu

Nếu xuất hiện HS-GIA-031B nghi cùng người, bằng chứng đang gắn HS-GIA-031 không được tự chuyển sang hồ sơ mới. Công việc nhận diện và gộp hồ sơ cần người có quyền xác nhận, giữ mã nguồn cũ, quan hệ chuyển tiếp và lý do.

Sau một quyết định gộp hợp lệ trong mô phỏng, các lần kiểm tra liên quan được đánh giá lại theo liên kết hồ sơ mới. Dù mốc hiện hành thay đổi, lịch sử phải cho biết CK-031-01 từng được lập dưới mã nào. Nếu chưa xác nhận được là cùng người, chưa có căn cứ hợp nhất dữ liệu.

### 8.3. Bằng chứng không đến hoặc không đủ phạm vi

CK-031-02 vẫn ghi việc đang chờ dữ liệu cho B. Phần tạm tính của A không bị làm mất chỉ vì B còn thiếu thông tin. Người theo dõi có thể thấy rõ việc chờ nào, người phụ trách và nguồn dữ liệu cần làm rõ.

Không có quy tắc nào trong bài cho phép biến việc chờ này thành từ chối dịch vụ, xác nhận người bệnh phải tự trả toàn bộ hoặc kết luận cuối cùng về bảo hiểm.

### 8.4. Phản hồi đến muộn sau khi dòng đã đổi phiên bản

Trong một nhánh độc lập, nếu B đổi thành LINE-B/v2 trước khi nhận phản hồi cho LINE-B/v1, dữ liệu phản hồi chỉ gắn với CK-031-02 của v1. Hệ thống đánh dấu kết quả chưa khớp phiên bản hiện hành và tạo công việc đối chiếu cho v2.

Giá hoặc số lượng của v2 chưa được cung cấp trong nhánh này, vì vậy không tự suy ra số tiền mới và không cộng nhánh này vào tổng 500.000 đồng của tình huống chính.

### 8.5. Hủy dòng đã có ghi nhận thu ở hệ thống khác

Nếu một dòng bị hủy và hệ thống liên quan đã có ghi nhận thu, phạm vi kiểm tra phải lưu được phiên bản trước hủy và sự kiện hủy. Bản phân bổ mới chỉ thể hiện tác động tạm tính của việc hủy trong ngữ cảnh được cung cấp.

Không xóa lần kiểm tra cũ, không tự khôi phục dòng do phản hồi đến muộn và không tự phát sinh hoàn tiền. Việc hủy dịch vụ và rà soát khoản đã thu là các công việc có tham chiếu riêng, nằm ngoài thao tác kiểm tra bằng chứng của bài.

### 8.6. Kết quả dịch vụ được điều chỉnh

Một kết quả giả lập `KQ-GIA-01/v2` phải giữ quan hệ với `KQ-GIA-01/v1`, người sửa và lý do sửa. Bản sửa kết quả không tự sinh thêm dòng dịch vụ và không tự chứng minh cần đổi phân bổ quyền lợi.

Chỉ khi có thay đổi hành chính liên quan đã được xác định, chẳng hạn phiên bản dòng dịch vụ được sửa trong quy trình riêng, mới tạo việc đánh giá tác động đến phạm vi kiểm tra. Người làm đối chiếu quyền lợi không sử dụng nội dung kết quả để đưa ra nhận định chuyên môn y tế.

## 9. Quyền truy cập và bàn giao giữa các vai trò

Bảng dưới là đề xuất phân quyền cho hệ thống giả lập, cần được xác định riêng khi phân tích một cơ sở thực tế.

| Vai trò giả lập | Phạm vi cần xem | Hành động được mô hình hóa | Giới hạn |
|---|---|---|---|
| Tiếp nhận | Nhận diện hồ sơ, lượt khám, tóm tắt bằng chứng liên quan | Tạo mốc đầu, ghi nhận thiếu dữ liệu, chuyển việc | Không tự gộp hồ sơ hoặc sửa nội dung nguồn |
| Nhân viên đối chiếu quyền lợi | Yêu cầu, bằng chứng và phạm vi được giao | Đối chiếu phiên bản, ghi kết quả hành chính, đề xuất bản sửa | Không ra quyết định điều trị, không xác nhận chi trả thực tế |
| Điều phối dịch vụ | Dòng dịch vụ và trạng thái công việc liên quan | Ghi sự kiện thêm, đổi hoặc hủy theo quyền hạn | Không sửa bằng chứng để làm cho dòng có vẻ đã được đối chiếu |
| Bộ phận đối chiếu viện phí | Bản phân bổ nháp, dòng và căn cứ cần thiết | Xem chênh lệch, mở việc rà soát | Không coi bản nháp là khoản đã thu hoặc đã được chi trả |
| Người rà soát được phân công | Lịch sử, lý do và phạm vi sửa | Xác nhận bản sửa hành chính theo quy trình mô phỏng | Không xóa dấu vết bản cũ |
| Người kiểm tra dấu vết | Các sự kiện thuộc phạm vi được cấp | Đọc và đối chiếu lịch sử | Không sửa dữ liệu nghiệp vụ đã ghi |

Quyền xem nội dung chi tiết của kết quả dịch vụ cần tách khỏi quyền xem trạng thái hoàn thành dịch vụ. Nhu cầu đối chiếu một mã dòng và phiên bản không tự tạo quyền đọc toàn bộ hồ sơ.

Mỗi lần mở hoặc thay đổi dữ liệu nhạy cảm trong mô hình cần gắn người thực hiện, thời điểm, mục đích và phạm vi. Thông báo bàn giao chỉ nên chứa mã công việc và phần thông tin cần thiết, không sao chép cả hồ sơ vào các kênh trao đổi rộng hơn.

Một bản bàn giao đủ dùng cho CK-031-02 có thể ghi:

```text
Công việc: CK-031-02
Lý do: bổ sung LINE-B/v1 cho LK-GIA-031
Mốc trước: CK-031-01, chỉ bao quát LINE-A/v1
Còn thiếu: đối chiếu EVD-031/v2 cho LINE-B/v1
Tạm tính hiện tại: B có 200.000 đồng chưa xác định phân bổ
Phụ trách: vai trò đối chiếu quyền lợi của lượt khám
Không phát sinh: quyết định tiếp cận dịch vụ, giao dịch thu hoặc hoàn
```

## 10. Lỗi thường gặp và cách sửa

| Cách mô tả dễ gây lỗi | Hậu quả | Cách mô tả rõ hơn |
|---|---|---|
| “Người bệnh đã kiểm tra bảo hiểm” | Không biết cho lượt nào, dòng nào, thời điểm nào | Nêu hồ sơ, lượt khám, phạm vi dòng, bằng chứng và mã lần kiểm tra |
| Chỉ có trạng thái “đạt/không đạt” | Lẫn thiếu dữ liệu, xung đột và quyết định chi trả | Tách tình trạng bằng chứng khỏi tình trạng đối chiếu phạm vi |
| Cho phản hồi mới nhất theo giờ nhận ghi đè dữ liệu | Phản hồi phiên bản cũ đến muộn làm mất bản đang dùng | Kiểm tra phiên bản, yêu cầu nguồn và quan hệ thay thế |
| Dùng kết quả của lượt khám trước | Phạm vi thời gian hoặc đối tượng không khớp | Lập mốc cho lượt hiện tại và ghi rõ căn cứ tái sử dụng nếu có |
| Tự áp phần chưa biết cho người bệnh | Biến dữ liệu thiếu thành nghĩa vụ giả định | Giữ cột chưa xác định và mở việc đối chiếu |
| Coi sửa kết quả là một dịch vụ mới | Tạo dòng tạm tính trùng | Tách phiên bản kết quả với phiên bản dòng dịch vụ |
| Xóa mốc đầu sau lần kiểm tra lại | Không giải thích được nguồn gốc chênh lệch | Giữ mốc đầu, mốc bổ sung và bản phân bổ theo phiên bản |
| Gắn cờ chờ đối chiếu với chặn điều trị | Vượt khỏi phạm vi hành chính của bài | Giới hạn cờ ở công việc làm rõ dữ liệu và không dùng cho quyết định lâm sàng |
| Dùng bản nháp để tự thu hoặc hoàn | Lẫn mô hình kiểm tra với giao dịch thực tế | Tách bản phân bổ tạm tính khỏi sổ giao dịch và quy trình tài chính riêng |

## 11. Gợi ý kiểm chứng bằng dữ liệu mô phỏng

Khi trao đổi với đội xây dựng hệ thống, nên kiểm chứng hành vi trên cùng một chuỗi đối tượng thay vì chỉ chụp một màn hình cuối cùng:

1. Mở LK-GIA-031 và lập CK-031-01 chỉ cho A. Đọc lại phạm vi để xác nhận không có B.
2. Thêm B bằng EV-ADD-B. Xác nhận hệ thống tạo một việc đối chiếu bổ sung và giữ được kết quả của A.
3. Gửi lặp EV-ADD-B. Xác nhận không có dòng hoặc lần kiểm tra nghiệp vụ bị nhân đôi.
4. Quan sát bản nháp trong lúc thiếu bằng chứng cho B. Phần 200.000 đồng phải nằm ở cột chưa xác định.
5. Gắn EVD-031/v2 vào đúng yêu cầu. Đọc lại bảng có tổng 500.000 đồng, BH-GIA 260.000 đồng và NB-GIA 240.000 đồng, đều là tạm tính.
6. Mở lại mốc đầu. Xác nhận EVD-031/v1 và PB-031/v1 vẫn còn, không bị thay nội dung.
7. Dùng nhánh phản hồi cũ đến muộn để kiểm tra rằng bản cũ không tự ghi đè phạm vi hiện hành.
8. Dùng vai trò chỉ xem trạng thái dòng dịch vụ. Xác nhận vai trò đó không thấy nội dung kết quả hoặc thông tin hồ sơ ngoài phạm vi được cấp.
9. Kiểm tra các sự kiện trong bài không tạo yêu cầu chi trả, khoản thu hay khoản hoàn thực tế.

Những kiểm chứng này chỉ phục vụ mô hình dữ liệu và vận hành giả lập. Chúng không phải hướng dẫn áp dụng quy định bảo hiểm hoặc xác định trách nhiệm thực tế cho một người bệnh.

## Bài thực hành

Bốn bài dưới đây độc lập với nhau và với bộ số tiền ở sản phẩm mẫu. Chỉ dùng dữ kiện cung cấp, không tra quyền lợi hoặc quy định bảo hiểm thực tế.

### Bài 1. Chốt phạm vi tại tiếp nhận

**Đầu vào:** HS-TAP-101 đã được nhận diện; LH-TAP-101 mở LK-TAP-101; chỉ định CD-TAP-101 có DONG-X/v1. Bằng chứng E-TAP-101/v1 từ NGUON-GIA-1 chỉ nhắc HS-TAP-101, LK-TAP-101 và DONG-X/v1. Một dòng DONG-Y/v1 được thêm sau đó, chưa có bằng chứng. Không có dữ liệu số tiền.

**Yêu cầu đầu ra:** Lập một bản ghi mốc đầu gồm mã CK tự đặt, hồ sơ, lượt khám, chỉ định/dòng, bằng chứng/nguồn, trạng thái phạm vi và người phụ trách theo vai trò. Ghi riêng phần cần đối chiếu bổ sung cho Y; nêu vì sao lịch hẹn không thay được lượt khám. Không tự điền số tiền.

### Bài 2. Phản hồi cũ và sự kiện lặp

**Đầu vào:** CK-TAP-202 hỏi Z/v1 trong LK-TAP-202. Sau đó sự kiện EV-Z-2 thay dòng thành Z/v2 và tạo công việc CK-TAP-203; EV-Z-2 được gửi lại cùng mã, cùng nội dung. Tiếp theo phản hồi E-Z/v1 đến, ghi rõ trả lời CK-TAP-202 cho Z/v1. Bằng chứng cho Z/v2 chưa có; không có số tiền được cung cấp.

**Yêu cầu đầu ra:** Viết ba dòng xử lý tương ứng lần thay phiên bản, lần gửi lặp, lần nhận phản hồi cũ. Mỗi dòng phải nêu bản ghi được tạo/giữ, phạm vi hiện hành và hành động bị cấm. Cho biết CK nào còn cần dữ liệu, không dùng thứ tự nhận làm thứ tự phiên bản.

### Bài 3. Đối chiếu phần chưa xác định

**Đầu vào:** Hai dòng giả lập độc lập M/v1 có giá 420.000 đồng và N/v1 có giá 150.000 đồng. Bằng chứng E-M/v1 đã được đối chiếu cho M: BH-TAP 250.000, NB-TAP 170.000 đồng. N chưa có căn cứ phân bổ. Sau đó E-N/v1 khớp yêu cầu cho N cung cấp trực tiếp BH-TAP 60.000, NB-TAP 90.000 đồng. Không có bên khác, không có thu hoặc hoàn.

**Yêu cầu đầu ra:** Lập hai bảng nháp trước/sau khi đối chiếu E-N/v1, có cột phần chưa xác định, tổng theo cột và phép kiểm tra toàn bảng. Mô tả dữ kiện phải truy lại được khi chuyển bản, đồng thời giải thích vì sao không suy ra tỷ lệ cho dòng khác.

### Bài 4. Đặc tả các nhánh ngoại lệ có phân quyền

**Đầu vào:** Bộ mô phỏng có HS-TAP-404 gắn LK-TAP-404, D/v1, CK-TAP-404 và E-D/v1. Vai trò TN chỉ được xem tóm tắt hành chính; vai trò RS được rà soát liên kết hồ sơ và lịch sử, vai trò DC được đối chiếu bằng chứng đã giao. Xét bốn nhánh độc lập, không cộng dồn: (a) xuất hiện HS-TAP-404B nghi trùng, chưa được RS xác nhận; (b) D bị hủy và hệ thống khác có tham chiếu khoản đã thu THU-GIA-404, không cho số tiền; (c) KQ-TAP-404/v2 sửa v1 nhưng không đổi dòng D; (d) TN yêu cầu mở nội dung kết quả chi tiết trong lúc CK đang chờ dữ liệu.

**Yêu cầu đầu ra:** Viết bốn tiêu chí Given–When–Then, mỗi tiêu chí nêu người có quyền, dữ kiện cần giữ và tác động hành chính được phép. Kèm mẫu bàn giao tối đa sáu trường cho nhánh (b). Không gộp hồ sơ khi chưa xác nhận, không tự hoàn tiền, không diễn giải kết quả y tế và không dùng cờ chờ để chặn tiếp cận dịch vụ/cấp cứu.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Ví dụ bản ghi: `CK-TAP-101-01; HS-TAP-101; LK-TAP-101; CD-TAP-101/DONG-X/v1; E-TAP-101/v1; NGUON-GIA-1; đã đối chiếu trong phạm vi X/v1; phụ trách: vai trò đối chiếu được giao`. Lưu LH-TAP-101 như nguồn mở lượt. DONG-Y/v1 cần một việc bổ sung có liên kết mốc đầu và trạng thái chưa đối chiếu. Lịch hẹn chỉ là kế hoạch nên không chứng minh ngữ cảnh thực hiện của lượt; dữ liệu không cho tiền nên không có căn cứ tạm tính số tiền, kể cả bằng không.

**Bài 2.**

| Sự kiện | Xử lý và phạm vi | Không được làm |
|---|---|---|
| Z chuyển v1 sang v2 | Giữ CK-TAP-202 cho v1; tạo CK-TAP-203 cho v2 theo EV-Z-2, ghi lý do và mốc trước | Đổi nhãn CK-TAP-202 để giả như đã hỏi v2 |
| EV-Z-2 gửi lặp | Liên kết lần nhận vào CK-TAP-203; phạm vi hiện hành vẫn Z/v2 | Tạo dòng hoặc CK nghiệp vụ mới cho cùng sự kiện |
| E-Z/v1 đến muộn | Lưu với CK-TAP-202 và Z/v1; CK-TAP-203 tiếp tục chờ dữ liệu v2 | Ghi đè kết quả hiện hành của v2 bằng phản hồi cũ |

Phiên bản gắn với yêu cầu quyết định phạm vi sử dụng; thời điểm nhận sau không khiến dữ liệu cho v1 thành bằng chứng cho v2.

**Bài 3.** Đơn vị: đồng giả lập. Các tổng BH/NB ở bảng trước chỉ là phần đã biết.

| Bản | Dòng | Giá | BH-TAP | NB-TAP | Chưa xác định |
|---|---|---:|---:|---:|---:|
| Trước | M/v1 | 420.000 | 250.000 | 170.000 | 0 |
| Trước | N/v1 | 150.000 | Chưa xác định | Chưa xác định | 150.000 |
| Trước | Tổng | 570.000 | 250.000 | 170.000 | 150.000 |
| Sau | M/v1 | 420.000 | 250.000 | 170.000 | 0 |
| Sau | N/v1 | 150.000 | 60.000 | 90.000 | 0 |
| Sau | Tổng | 570.000 | 310.000 | 260.000 | 0 |

Hai bản bảng được biểu diễn chung để đối chiếu: trước `570.000 = 250.000 + 170.000 + 150.000`; sau `570.000 = 310.000 + 260.000 + 0`. Bản sau giữ bản trước và tham chiếu CK/bằng chứng theo dòng, gồm E-M/v1 được dùng lại và E-N/v1 mới đối chiếu; lưu người, thời điểm, phạm vi và lý do đổi. Đây là chuyển phần chưa xác định thành khoản tạm tính theo dữ kiện đã cho, không phải giao dịch hay tỷ lệ áp dụng cho dịch vụ khác.

**Bài 4.** Ví dụ tiêu chí chấp nhận:

- **(a)** Given HS-TAP-404B chỉ nghi trùng, When DC gặp bằng chứng liên kết không rõ, Then DC mở việc cho RS theo quyền, giữ riêng hai mã và lịch sử CK/E, không tự gộp hoặc chuyển bằng chứng. Chỉ RS trong quyền được giao rà soát và ghi nhận kết luận liên kết, vì giống tên chưa xác nhận là cùng người.
- **(b)** Given D bị hủy và có THU-GIA-404, When DC đánh giá ảnh hưởng hành chính, Then lưu sự kiện hủy, phiên bản trước hủy, CK/E đã dùng và mở việc rà soát liên quan khoản thu theo vai trò được cấp; không phục hồi D từ phản hồi muộn hoặc tự tạo khoản hoàn. Bằng chứng đối chiếu không phải lệnh giao dịch.
- **(c)** Given KQ-TAP-404/v2 thay v1 mà D không đổi, When người được quyền quản lý kết quả ghi bản sửa, Then giữ v1, quan hệ thay thế, người sửa và lý do; DC không tự thêm D hoặc đổi phân bổ, vì phiên bản kết quả khác phiên bản dòng dịch vụ. DC chỉ xem metadata tối thiểu được cấp.
- **(d)** Given TN không có quyền nội dung kết quả và CK đang chờ, When TN mở chi tiết, Then từ chối phần nội dung ngoài quyền, giữ tóm tắt hành chính được phép và ghi dấu vết truy cập; không dùng việc từ chối truy cập dữ liệu hoặc trạng thái CK làm quyết định chặn dịch vụ/cấp cứu. Quyền xem dữ liệu và quyết định cung cấp chăm sóc là hai phạm vi khác nhau.

Mẫu bàn giao nhánh (b) gồm sáu trường: `mã việc rà soát`; `ngữ cảnh LK-TAP-404/D và phiên bản trước hủy`; `sự kiện/lý do hủy`; `căn cứ CK-TAP-404/E-D/v1`; `tham chiếu THU-GIA-404`; `vai trò phụ trách và trạng thái đang rà soát, chưa có giao dịch phát sinh`. Mẫu chỉ dẫn người có quyền đến dữ liệu nguồn, không sao chép toàn bộ hồ sơ hoặc bịa số tiền hoàn.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cùng hồ sơ và cùng mã dịch vụ vẫn chưa đủ để tái sử dụng một kết quả đối chiếu?
2. “Đã nhận bằng chứng” khác “đã đối chiếu trong phạm vi ghi nhận” ở điểm nào?
3. Tại sao bản nhận sau cùng không đương nhiên là bản được dùng hiện hành?
4. Nếu A không đổi nhưng B thiếu bằng chứng, có cần xóa kết quả của A không? Vì sao?
5. Điều gì sai khi thay ô “chưa xác định” bằng 0 hoặc tự cộng vào phần NB?
6. Có thể suy ra quyết định chi trả hoặc quyền tiếp cận cấp cứu từ trạng thái CK không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Còn phải khớp lượt khám, dòng cụ thể, phiên bản, thời điểm/phạm vi mà bằng chứng đề cập và yêu cầu nguồn. Hai dòng cùng mã dịch vụ có thể là hai đối tượng, nên chỉ trùng mã không đủ chứng minh tái sử dụng.
2. “Đã nhận” chỉ xác nhận dữ liệu đã đến; đối chiếu phạm vi cần kiểm tra liên kết, xung đột và đối tượng/phiên bản phù hợp. Vì vậy bằng chứng có thể đã nhận nhưng chưa dùng được cho dòng hiện hành.
3. Phản hồi cũ có thể đến muộn. Phải kiểm tra phiên bản được hỏi và quan hệ thay thế, thay vì dùng thứ tự nhận làm căn cứ ghi đè.
4. Không. Giữ mốc của A nếu căn cứ và phạm vi không đổi; chỉ B có công việc bổ sung và phần chưa xác định. Xóa A sẽ làm mất thông tin còn dùng được và dấu vết giải thích bản nháp.
5. Số 0 khẳng định đã biết không có phần tương ứng; chưa xác định là thiếu dữ liệu. Gán cho NB biến khoảng trống thành nghĩa vụ giả định, nên phải giữ riêng và mở việc làm rõ.
6. Không. CK chỉ mô tả công việc đối chiếu hành chính trong bài; không phải quyết định bảo hiểm thực tế, xác nhận thanh toán hoặc tiêu chí chặn chăm sóc/cấp cứu. Khi thiếu dữ liệu, đầu ra là việc cần làm rõ, không phải quyết định với người bệnh.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi mốc đầu ghi hồ sơ và lượt khám riêng, không dùng mã lịch hẹn thay lượt khám.
- [ ] Phạm vi ghi danh sách dòng và phiên bản; chưa có dòng được ghi rõ, không mặc định “tất cả”.
- [ ] Bằng chứng có nguồn, phiên bản, yêu cầu tương ứng và các thời điểm cần đối chiếu.
- [ ] Mốc bổ sung ghi lý do, sự kiện khởi phát, mốc trước và các dòng không bị ảnh hưởng.
- [ ] Kiểm chứng sự kiện gửi lặp không tạo thêm dòng hoặc lần kiểm tra nghiệp vụ trùng.
- [ ] Phản hồi cũ đến muộn được giữ ở yêu cầu cũ, không tự thay phạm vi hiện hành.
- [ ] Bảng nháp khớp tổng theo dòng/toàn lượt; phần chưa xác định không biến thành 0 hay phần NB.
- [ ] Từ bản nháp mới truy lại được CK, bằng chứng và bản nháp cũ; sửa liên kết có người được quyền xác nhận.
- [ ] Hủy dòng hoặc sửa kết quả giữ lịch sử, không tự phục hồi dòng, tạo dịch vụ mới, thu hoặc hoàn.
- [ ] Vai trò chỉ xem trạng thái không xem nội dung kết quả ngoài quyền; bàn giao dùng dữ liệu tối thiểu và có dấu vết.
- [ ] Các trạng thái chờ/xung đột chỉ mở việc hành chính; không quyết định quyền lợi thật hoặc chặn tiếp nhận, dịch vụ hay cấp cứu.
- [ ] Toàn bộ mã, bằng chứng và tiền là giả lập; không có yêu cầu chi trả, giao dịch hoặc tư vấn y tế, tài chính, pháp lý thực tế.

## 12. Kết luận

Kiểm tra tại tiếp nhận tạo mốc hành chính ban đầu. Kiểm tra lại khi dịch vụ phát sinh đánh giá chênh lệch so với mốc đó và chỉ cập nhật những phần có căn cứ.

Một thiết kế rõ ràng phải giữ được chuỗi hồ sơ → lượt khám → dòng dịch vụ và phiên bản → bằng chứng → lần kiểm tra → bản phân bổ tạm tính. Khi dữ liệu thiếu, hệ thống thể hiện phần chưa xác định; khi dữ liệu đổi, hệ thống giữ lịch sử và lý do. Toàn bộ chuỗi này phục vụ đối chiếu nghiệp vụ, không thay thế quyết định bảo hiểm thực tế, giao dịch tài chính hoặc quyết định chuyên môn y tế.

## Tài liệu tham khảo

Các nguồn dưới đây là đặc tả HL7 FHIR R4 (4.0.1), dùng để tra mô hình thông tin. Các mã CK/PB/EVD, trục trạng thái và tiêu chí thiết kế trong bài là quy ước nội bộ giả lập, không phải ánh xạ FHIR đã chứng nhận. Những nguồn này không xác định quyền lợi hay thủ tục bảo hiểm tại Việt Nam.

1. [HL7 FHIR R4 — CoverageEligibilityRequest](https://hl7.org/fhir/R4/coverageeligibilityrequest.html): Tra phần Scope and Usage, Boundaries and Relationships và cấu trúc yêu cầu để phân biệt thông tin hỏi về phạm vi quyền lợi với nghiệp vụ yêu cầu xét chi trả; bài chỉ tham khảo quan hệ dữ liệu, không hướng dẫn gửi yêu cầu ra ngoài.
2. [HL7 FHIR R4 — CoverageEligibilityResponse](https://hl7.org/fhir/R4/coverageeligibilityresponse.html): Tra liên kết phản hồi với yêu cầu và phạm vi thông tin trả lời; hỗ trợ phân biệt bằng chứng đối chiếu với phản hồi xét chi trả, không coi một phản hồi là cam kết thanh toán.
3. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): Tra cách mô tả hoạt động tạo/sửa một phiên bản, nguồn dữ liệu và bên tham gia; dùng để rà soát chuỗi nguồn gốc của mốc và bản nháp, không thay cho phân quyền.
4. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): Tra vai trò nhật ký sự kiện an toàn, người tham gia và đối tượng liên quan; dùng để phân biệt dấu vết truy cập với nguồn gốc tạo bản ghi và giới hạn quyền đọc nhật ký.
