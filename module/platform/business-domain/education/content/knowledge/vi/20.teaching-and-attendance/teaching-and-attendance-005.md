# Đính chính chuyên cần sau khi giảng viên xác nhận

> **Trọng tâm bài học:** Phân tích một đính chính chuyên cần từ bản ghi đã xác nhận đến kết quả học vụ liên quan, luôn xác định đúng buổi học và lần đăng ký. **Nguyên tắc cốt lõi:** Chỉ thay dữ kiện có căn cứ theo đúng thẩm quyền và phiên bản chính sách, giữ lịch sử trước/sau và không coi việc sửa nguồn là đã hoàn tất mọi quyết định dự thi.

## Mục tiêu học tập

- Phân biệt đính chính dữ kiện tham gia, chấp thuận vắng có phép và quyết định miễn điều kiện chuyên cần.
- Xác định phạm vi bản ghi cần sửa bằng cơ sở, kỳ học, lớp học phần, buổi học, lần đăng ký và phiên bản nguồn.
- Thiết kế vòng đời hồ sơ với xác minh, phê duyệt, áp dụng và đối soát theo chương trình của khóa và phiên bản chính sách.
- Tính lại tử số, mẫu số và kết luận chuyên cần từ dữ liệu hiệu lực, kể cả buổi hủy hoặc buổi bù.
- Xử lý xung đột phiên bản, tác vụ lặp và tác động đến danh sách thi đã khóa mà không tự sửa lần thi hoặc điểm.

## 1. Bài toán: sửa đúng sự thật mà không xóa mất lịch sử

Giảng viên đã xác nhận bảng chuyên cần, nhưng một sinh viên bị ghi nhầm vắng mặt, dữ liệu điểm danh chưa đồng bộ hoặc một buổi học bị hủy vẫn được tính vào mẫu số. Khi đó, hệ thống cần cho phép sửa sai mà vẫn trả lời được:

- Ai đã xác nhận dữ liệu ban đầu, vào lúc nào?
- Dòng nào sai, căn cứ nào cho thấy phải sửa và người nào có thẩm quyền quyết định?
- Kết quả chuyên cần trước và sau đính chính khác nhau thế nào?
- Danh sách đủ điều kiện dự thi hoặc kết quả đánh giá đã dùng phiên bản dữ liệu nào?
- Nếu có hai yêu cầu sửa cùng một dòng, yêu cầu nào còn hợp lệ?

Đính chính không phải là mở lại toàn bộ bảng điểm danh để mọi người sửa tùy ý. Đây là một thay đổi có phạm vi, có căn cứ, có phê duyệt khi chính sách yêu cầu và có khả năng truy vết.

> Các tên cơ sở, mã chính sách, thời hạn và ngưỡng trong bài đều là dữ liệu giả định để học. Không coi chúng là quy định chung của các trường. Khi phân tích một hệ thống thật, phải lấy đúng chính sách của cơ sở đào tạo, phiên bản áp dụng và các quyết định ngoại lệ có thẩm quyền.

## 2. Xác định đúng đối tượng cần đính chính

### 2.1. Không dùng mã học phần làm khóa duy nhất

| Đối tượng | Ý nghĩa trong nghiệp vụ đính chính |
|---|---|
| Học phần | Đơn vị kiến thức trong chương trình, ví dụ CS210. Bản thân học phần không có một bảng chuyên cần dùng chung cho mọi lần học. |
| Lớp học phần | Lần tổ chức giảng dạy cụ thể của học phần trong một kỳ học, có lịch, giảng viên và danh sách học. |
| Kỳ học | Bối cảnh thời gian học vụ để xác định lớp, lịch, mốc khóa dữ liệu và chính sách liên quan. |
| Lần đăng ký học phần | Quan hệ học tập cụ thể của sinh viên với học phần/lớp học phần. Học lại hoặc đăng ký lại phải có định danh riêng. |
| Buổi học | Một lần giảng dạy thực tế hoặc dự kiến của lớp, có trạng thái tổ chức, thời lượng và phiên bản lịch. |
| Bản ghi chuyên cần | Kết quả tham gia của một lần đăng ký tại một buổi học. |
| Lần thi | Một lần tham dự đánh giá cụ thể. Chuyên cần có thể ảnh hưởng điều kiện dự thi, nhưng không đồng nhất với lần thi. |

Định danh nghiệp vụ tối thiểu của một dòng thường cần:

```text
Cơ sở đào tạo
+ Kỳ học
+ Lớp học phần
+ Buổi học
+ Lần đăng ký học phần của sinh viên
```

Nếu một buổi có điểm danh theo ca hoặc phân đoạn, phải thêm định danh ca/phân đoạn theo chính sách của cơ sở. Không tự gộp hai lượt quét vào một kết quả “có mặt” nếu quy tắc cần kiểm tra thời gian tham gia.

**Ví dụ:** sinh viên A học lại CS210 trong kỳ HK2-2027. Yêu cầu sửa chuyên cần của lớp CS210-01 ở HK1-2027 không được làm tăng tỷ lệ tham gia của lần đăng ký học lại ở HK2-2027.

### 2.2. Ba loại thay đổi dễ bị nhầm

| Tình huống | Cách phân loại |
|---|---|
| Sinh viên thực sự dự học nhưng bị ghi vắng do nhập nhầm | Đính chính dữ kiện chuyên cần. |
| Sinh viên thực sự vắng, có đơn xin phép hợp lệ | Cập nhật lý do/đơn được chấp thuận hoặc xử lý ngoại lệ theo chính sách; không tự đổi sự thật thành có mặt. |
| Buổi học bị hủy nhưng vẫn được tính là một buổi phải tham gia | Sửa dữ kiện tổ chức buổi học và tính lại phạm vi bị ảnh hưởng; không tạo hàng loạt bản ghi có mặt giả. |

Một yêu cầu có thể làm phát sinh nhiều nghiệp vụ liên quan. Ví dụ, giảng viên xác nhận đã dạy bù thì cần đối chiếu buổi gốc, buổi bù và quy tắc tính thời lượng; chỉ sửa chữ “vắng” thành “có mặt” có thể vẫn cho kết quả sai.

## 3. Gắn đính chính với cơ sở và phiên bản chính sách

### 3.1. Hồ sơ chính sách phải trả lời điều gì?

Trước khi thiết kế chức năng, cần chốt các quyết định riêng cho cơ sở đào tạo:

| Nhóm quyết định | Nội dung cần xác định |
|---|---|
| Phạm vi áp dụng | Cơ sở, đơn vị đào tạo, hệ/chương trình, khóa tuyển sinh, kỳ học, loại lớp và loại hoạt động. |
| Chương trình áp dụng | Phiên bản chương trình của khóa và các quy tắc chuyên cần có liên quan đến học phần. |
| Cách đo chuyên cần | Theo buổi, tiết, phút hay hoạt động; xử lý đi muộn, về sớm và học trực tuyến. |
| Buổi được tính | Buổi thực tế đã tổ chức, buổi hủy, buổi bù, buổi thay thế và cách chống tính hai lần. |
| Cửa sổ đính chính | Mốc bắt đầu, thời hạn, múi giờ, cách tính ngày và trường hợp xử lý muộn. |
| Thẩm quyền | Người đề nghị, người xác minh, người duyệt và người được phép áp dụng dữ liệu. |
| Bằng chứng | Loại bằng chứng được chấp nhận, mức kiểm tra và cách xử lý mâu thuẫn. |
| Khóa học vụ | Quy trình khi đã chốt điều kiện dự thi, công bố điểm hoặc hoàn tất kết quả học phần. |
| Ngoại lệ | Ai được quyết định, phải ghi lý do gì và ngoại lệ thay đổi dữ kiện hay chỉ thay đổi quyết định học vụ. |
| Lưu trữ | Thời hạn giữ lịch sử, bằng chứng, quyền xem và cách xử lý dữ liệu cá nhân. |

Không áp dụng ngầm “quy định mới nhất” cho mọi hồ sơ cũ. Hệ thống phải xác định chính sách có hiệu lực cho đối tượng và thời điểm liên quan. Nếu có quyết định cho phép áp dụng hồi tố, cần lưu rõ quyết định và phạm vi hồi tố.

Cũng không mặc định toàn bộ quy trình chỉ có một mã chính sách. Quy tắc tính chuyên cần có thể theo chương trình của khóa, trong khi thẩm quyền xử lý hồ sơ hiện tại theo một quy trình hành chính mới. Khi có sự tách biệt này, lưu cả hai phiên bản và căn cứ chuyển tiếp.

### 3.2. Bộ quy tắc giả định dùng trong bài

Cơ sở đào tạo **Minh Hải** có chương trình **QTPM-2027.1**, áp dụng cho khóa **K2027**. Với lớp **CS210-01**, kỳ **HK1-2027**, bài sử dụng:

- Chính sách tính chuyên cần **CC-MH-2027.1**: tính bằng phút tham gia hợp lệ trên tổng phút của các buổi thuộc phạm vi phải tham gia, đã được tổ chức hợp lệ.
- Điều kiện chuyên cần để được xét dự thi: đạt ít nhất **80%**, so sánh bằng số liệu gốc, không dựa vào tỷ lệ đã làm tròn trên màn hình.
- Phút tham gia hợp lệ của một người trong một buổi không âm và không lớn hơn thời lượng được tính của buổi đó.
- Vắng có phép vẫn là thời gian không tham gia trong phép tính này. Việc được chấp thuận lý do và việc được miễn điều kiện là hai quyết định khác nhau.
- Quy trình đính chính **DC-MH-2027.1**: trong vòng **7 ngày lịch kể từ thời điểm giảng viên xác nhận**, giảng viên xác minh nội dung và cán bộ học vụ được phân quyền phê duyệt.
- Hồ sơ ngoài cửa sổ hoặc ảnh hưởng một kết quả đã khóa phải qua người có thẩm quyền xử lý muộn theo DC-MH-2027.1, không được bỏ qua kiểm soát.
- Đơn vị này dùng múi giờ **Asia/Ho_Chi_Minh** cho mốc xử lý trong ví dụ. Thời điểm xác nhận và hạn cụ thể được hiển thị trong hồ sơ.

Đây là một cấu hình học tập, không phải thiết kế bắt buộc cho mọi trường. Một cơ sở khác có thể cho giảng viên tự đính chính trong thời hạn nhất định hoặc tách duyệt theo mức ảnh hưởng.

## 4. Hồ sơ đính chính gồm những gì?

### 4.1. Nội dung trước và sau phải đủ rõ

Một yêu cầu không nên chỉ chứa “xin sửa chuyên cần”. Nó cần biểu diễn được thay đổi đề nghị:

| Nhóm dữ liệu | Ví dụ hoặc yêu cầu |
|---|---|
| Định danh | Mã yêu cầu, cơ sở, lớp, buổi, lần đăng ký, sinh viên. |
| Phiên bản nguồn | Phiên bản dòng và phiên bản bảng mà người đề nghị đã xem. |
| Trạng thái gốc | Vắng, 0 phút; bảng được xác nhận lúc nào, bởi ai. |
| Nội dung đề nghị | Có mặt, 150 phút, hoặc sửa thời lượng từ 150 xuống 60 phút. |
| Lý do | Nhập nhầm, thiếu đồng bộ, nhầm người, sai lịch, xác minh thời gian thực tế. |
| Căn cứ | Tài liệu/biên bản và tham chiếu bằng chứng phù hợp với chính sách. |
| Thời điểm nghiệp vụ | Ngày giờ buổi học mà dữ kiện mô tả. |
| Thời điểm ghi nhận | Ngày giờ nộp, xác minh, duyệt và áp dụng đính chính. |
| Chính sách áp dụng | Phiên bản tính chuyên cần, quy trình đính chính và quyết định ngoại lệ nếu có. |
| Đánh giá tác động | Chênh lệch phút, kết quả trước/sau và các đầu ra học vụ cần cập nhật. |
| Quyết định | Người quyết định, lý do, kết quả duyệt hoặc từ chối. |
| Thực thi | Phiên bản mới, mã lần áp dụng, tình trạng cập nhật các đầu ra liên quan. |

**Thời điểm nghiệp vụ khác thời điểm ghi nhận.** Sửa ngày 20 cho buổi học ngày 10 vẫn phải lưu cả hai. Không thay ngày ghi nhận thành ngày 10 để làm cho hồ sơ có vẻ được xử lý đúng hạn.

### 4.2. Giữ lịch sử, không chỉ lưu giá trị mới nhất

Giả sử bản ghi R có phiên bản 12:

```text
R/v12: vắng, 0 phút
Giảng viên xác nhận bảng B/v3
        ↓
Yêu cầu DC-0042 đề nghị: có mặt, 150 phút
        ↓
Xác minh và phê duyệt hợp lệ
        ↓
R/v13: có mặt, 150 phút
Tham chiếu DC-0042 và R/v12
Bảng có phiên bản hiệu lực mới; B/v3 vẫn tra cứu được
```

Có thể trình bày màn hình chính bằng kết quả hiện hành, nhưng phải xem lại được trước/sau, người thực hiện và căn cứ. Xác nhận cũ là một sự kiện lịch sử, không bị xóa. Việc phiên bản mới có cần giảng viên xác nhận lại hay được quyết định duyệt đính chính thay thế phải do chính sách quy định.

Không nên dùng một cờ duy nhất “đã xác nhận” để che lấp việc dữ liệu đã thay đổi sau xác nhận. Người xem cần biết bảng hiện tại là bản nào, có đính chính nào và có còn tác vụ chờ xử lý hay không.

### 4.3. Bằng chứng hỗ trợ quyết định, không tự động là sự thật

Ví dụ bằng chứng có thể là biên bản giảng viên, nhật ký hoạt động của lớp hoặc dữ liệu điểm danh. Mỗi loại có giới hạn:

- Một lần quét vào không chứng minh người học tham gia trọn buổi.
- Một lần đăng nhập lớp trực tuyến không mặc nhiên tương đương đủ thời lượng.
- Ảnh chụp không rõ thời điểm hoặc không rõ lớp chưa đủ để gắn với buổi đang xét.
- Hai nguồn ghi khác nhau cần được đối chiếu, không tự ưu tiên nguồn có lợi hơn cho tỷ lệ chuyên cần.

Người xác minh phải kết luận dữ kiện cụ thể, chẳng hạn “tham gia 120 phút”, thay vì chỉ ghi “đồng ý đơn”. Chỉ thu thập thông tin cần thiết; không đưa tài liệu sức khỏe hay dữ liệu riêng tư vào thông báo chung của lớp.

## 5. Trạng thái yêu cầu và trạng thái dữ liệu là hai chuyện khác nhau

### 5.1. Vòng đời tham khảo của một yêu cầu

```mermaid
flowchart TD
    A["Nháp"] --> B["Đã gửi"]
    B --> C["Kiểm tra phạm vi, thời hạn và mốc khóa"]
    C --> D["Xác minh dữ kiện và tính trước tác động"]
    D --> E{"Đủ căn cứ?"}
    E -->|Chưa đủ| F["Chờ bổ sung"]
    F --> D
    E -->|Đủ| G["Phê duyệt theo thẩm quyền"]
    G -->|Từ chối| H["Lưu lý do và thông báo"]
    G -->|Chấp thuận| I["Đã duyệt, chờ áp dụng"]
    I --> J{"Phiên bản nguồn còn khớp?"}
    J -->|Không| K["Chờ xử lý xung đột"]
    K --> D
    J -->|Có| L["Áp dụng một lần và tạo phiên bản mới"]
    L --> M["Tính lại và đối soát các đầu ra"]
    M --> N{"Còn đầu ra chờ xử lý?"}
    N -->|Có| O["Giao xử lý phần còn chờ, không áp dụng lại nguồn"]
    O --> M
    N -->|Không| P["Hoàn tất và thông báo kết quả"]
```

Hồ sơ quá hạn hoặc ảnh hưởng kết quả đã khóa được phân tuyến đến đúng thẩm quyền ngay khi kiểm tra phạm vi; sơ đồ không cho phép bỏ qua phê duyệt ở các nhánh đó. Vòng lặp từ xung đột quay về xác minh có nghĩa là phải đánh giá lại nội dung và quyết định, không tái sử dụng mù quyết định trên phiên bản cũ.

Các nhánh khác gồm **từ chối**, **người đề nghị rút yêu cầu** hoặc **không còn hợp lệ do dữ liệu nguồn đã thay đổi**. Chính sách cần quy định điều kiện chuyển trạng thái, không chỉ liệt kê nhãn.

| Trạng thái | Điều gì đã xảy ra? | Điều gì chưa được suy ra? |
|---|---|---|
| Đã gửi | Hệ thống đã tiếp nhận yêu cầu. | Chưa có kết luận rằng dữ liệu gốc sai. |
| Đã xác minh | Người có trách nhiệm đã kết luận về dữ kiện. | Chưa chắc đã có quyết định duyệt theo thẩm quyền. |
| Đã duyệt, chờ áp dụng | Quyết định có hiệu lực theo phạm vi đã duyệt. | Dữ liệu chuyên cần chưa chắc đã được cập nhật thành công. |
| Đã áp dụng | Phiên bản mới đã được ghi vào nguồn chuyên cần. | Các danh sách, báo cáo hoặc kết quả ở hệ thống khác có thể còn chờ cập nhật. |
| Đã đối soát | Các đầu ra thuộc phạm vi tác động đã được kiểm tra. | Không có nghĩa được phép sửa điểm hoặc hủy lần thi ngoài phạm vi. |

“Đã duyệt nhưng áp dụng lỗi” phải nhìn thấy được và có người xử lý. Không báo với sinh viên là “đã sửa xong” nếu mới có quyết định.

### 5.2. Ai được làm gì?

Trong cấu hình Minh Hải của bài:

- **Sinh viên:** gửi đề nghị và xem tiến độ của hồ sơ thuộc mình; không tự sửa bản ghi đã xác nhận.
- **Giảng viên phụ trách buổi/lớp:** xác minh việc tham gia và thời lượng, nêu căn cứ.
- **Cán bộ học vụ được phân quyền:** kiểm tra phạm vi chính sách và phê duyệt hồ sơ trong thẩm quyền.
- **Người xử lý muộn theo chính sách:** quyết định với hồ sơ quá hạn hoặc ảnh hưởng kết quả đã khóa.
- **Hệ thống:** kiểm tra tính hợp lệ, ghi phiên bản và tính lại đúng phạm vi; không tự suy ra một ngoại lệ học vụ chưa được phê duyệt.

Nếu giảng viên đã chuyển công tác, không thay người xác minh bằng bất kỳ tài khoản quản trị nào. Cần cơ chế phân công thay thế có căn cứ, lưu người được ủy quyền và phạm vi ủy quyền.

Quyền xem bằng chứng không nhất thiết trùng quyền xem bảng chuyên cần. Một cán bộ cần xem tỷ lệ để lập danh sách thi chưa chắc cần xem toàn bộ tài liệu riêng tư trong hồ sơ.

## 6. Quy trình từ khi nhận đơn đến khi hoàn tất

### Bước 1: Xác định phạm vi và chống sửa nhầm

Kiểm tra đồng thời:

1. Đúng cơ sở, lớp học phần, buổi học và lần đăng ký.
2. Sinh viên có thuộc phạm vi tham gia buổi đó theo lịch sử đăng ký/chuyển lớp không.
3. Bản ghi đã được xác nhận hay chưa; nếu chưa, có thể thuộc quy trình sửa điểm danh thông thường.
4. Yêu cầu nhắm đến phiên bản nguồn nào.
5. Người đề nghị có quyền nộp cho đối tượng đó không.
6. Có yêu cầu khác cùng bản ghi đang xử lý không.

Không chỉ tra danh sách lớp hiện tại. Sinh viên đã chuyển lớp hoặc rút học phần vẫn có thể có một bản ghi lịch sử cần đính chính, nhưng sửa lịch sử không đồng nghĩa khôi phục đăng ký đang không còn hiệu lực.

### Bước 2: Kiểm tra thời hạn và mốc khóa

Tính thời hạn từ sự kiện mà chính sách quy định. Trong ví dụ, đó là **thời điểm giảng viên xác nhận**, không phải ngày sinh viên mở trang xem.

Tách ba câu hỏi:

- Hồ sơ có được nộp trong cửa sổ thông thường không?
- Kết quả dự thi/đánh giá liên quan đã khóa chưa?
- Người đang xử lý có thẩm quyền với trường hợp này không?

Quá hạn không đồng nghĩa dữ liệu sai được phép giữ nguyên mãi. Nó có thể chuyển sang luồng xử lý muộn có kiểm soát. Tuy nhiên, người không có thẩm quyền không được sửa trực tiếp chỉ vì thấy lý do có vẻ hợp lý.

### Bước 3: Xác minh nội dung cần thay đổi

Đối chiếu bằng chứng với đúng buổi, đúng người, đúng loại hoạt động và lịch tổ chức thực tế. Phân biệt:

- Sai kết quả điểm danh của một người.
- Sai thời lượng hoặc trạng thái tổ chức của cả buổi.
- Sai liên kết giữa người học và lớp.
- Vắng có lý do nhưng dữ kiện điểm danh không sai.

Nếu lỗi thuộc buổi học, phải mở phạm vi đánh giá tác động phù hợp. Không duyệt yêu cầu sửa của riêng một sinh viên để che lỗi mẫu số đang ảnh hưởng toàn lớp.

### Bước 4: Tính trước tác động để người duyệt hiểu quyết định

Bản xem trước cần thể hiện:

- Giá trị nguồn và giá trị đề nghị.
- Tử số, mẫu số, tỷ lệ trước và sau.
- Phiên bản chính sách dùng để tính.
- Điều kiện chuyên cần thay đổi hay giữ nguyên.
- Đầu ra nào đã khóa, đang chờ hoặc cần quyết định bổ sung.
- Phạm vi người học bị ảnh hưởng nếu sửa dữ liệu buổi học.

Nếu có nhiều điều kiện dự thi, chỉ kết luận về phần được tính lại. Đạt chuyên cần không bảo đảm đủ mọi điều kiện khác.

### Bước 5: Phê duyệt đúng nội dung, đúng phiên bản

Người duyệt phải biết mình đang duyệt thay đổi nào. Ví dụ:

```text
Duyệt R/v12: 0 phút → 150 phút
Theo CC-MH-2027.1 và DC-MH-2027.1
Áp dụng cho lần đăng ký REG-A7-01
Không duyệt sửa điểm thành phần hoặc khôi phục đăng ký
```

Nếu sau đó nội dung đề nghị đổi thành 120 phút, quyết định duyệt 150 phút không tự áp dụng cho nội dung mới. Tương tự, thay đổi nguồn sau khi xem trước phải được kiểm tra lại trước khi áp dụng.

### Bước 6: Áp dụng một lần và ghi nhận đầy đủ

Tại thời điểm áp dụng, kiểm tra lại phiên bản nguồn, trạng thái yêu cầu và thẩm quyền còn hiệu lực. Yêu cầu đã áp dụng không được cộng thêm lần thứ hai do người dùng nhấn lại hoặc hệ thống gửi lại tác vụ.

Một lần áp dụng phải tạo được liên kết giữa:

- Quyết định duyệt.
- Phiên bản cũ và mới.
- Lý do, người thực hiện, thời điểm áp dụng.
- Tác vụ cập nhật các kết quả liên quan.

Nếu quá trình lỗi trước khi ghi xong nguồn, không được để bản ghi ở trạng thái nửa cũ nửa mới. Nếu nguồn đã ghi xong nhưng cập nhật danh sách thi lỗi, giữ rõ trạng thái “nguồn đã cập nhật, danh sách thi chờ đối soát”, không chạy lại thao tác cộng phút.

### Bước 7: Đối soát và thông báo kết quả

Đối soát ít nhất dữ liệu nguồn, tổng hợp chuyên cần và những đầu ra được xác định trong đánh giá tác động. Thông báo cho người học cần nêu:

- Hồ sơ được chấp thuận hay từ chối.
- Nội dung thực sự đã thay đổi.
- Kết quả chuyên cần hiện tại.
- Kết quả học vụ nào còn chờ quyết định, nếu có.
- Kênh tiếp tục xử lý theo chính sách của cơ sở.

Nếu từ chối do chưa đủ căn cứ, ghi đúng lý do. Không dùng nhãn “không hợp lệ” chung cho cả sai lớp, hết thẩm quyền và thiếu bằng chứng.

## 7. Tính lại chuyên cần và kiểm soát tác động dây chuyền

### 7.1. Tính từ dữ liệu nguồn, không cộng trừ vào con số hiển thị

Với quy tắc giả định CC-MH-2027.1:

```text
Tỷ lệ chuyên cần
= Tổng phút tham gia hợp lệ trong phạm vi
  / Tổng phút phải tham gia được tính trong phạm vi

Đạt ngưỡng 80%
⇔ 5 × Tổng phút tham gia hợp lệ
   ≥ 4 × Tổng phút phải tham gia được tính
```

Biểu thức so sánh trên tránh việc lấy số phần trăm đã làm tròn làm căn cứ. Một tỷ lệ hiển thị “80%” sau khi làm tròn vẫn có thể nhỏ hơn ngưỡng thực tế.

Nếu mẫu số bằng 0, không trả về 0% hoặc 100% như một kết luận học vụ. Cần trạng thái chưa đủ dữ liệu/không áp dụng theo cấu hình và có xử lý riêng.

Khi sửa, tính lại từ các bản ghi hiệu lực thuộc đúng phạm vi. Đừng chỉ lấy “tổng đang hiển thị + 150”, vì tổng hiện tại có thể đã bao gồm một đính chính khác hoặc một thay đổi về buổi bù.

### 7.2. Tác động không dừng ở một ô điểm danh

| Đầu ra có thể bị ảnh hưởng | Cách xử lý cần làm rõ |
|---|---|
| Bảng chuyên cần của lớp | Hiển thị phiên bản hiện hành và dấu vết đính chính. |
| Tổng hợp chuyên cần của lần đăng ký | Tính lại theo chính sách và phạm vi buổi tương ứng. |
| Cảnh báo học tập | Cập nhật hoặc ghi nhận cảnh báo đã được giải quyết; không xóa lịch sử gửi trước đó. |
| Danh sách đủ điều kiện dự thi | Làm mới nếu còn mở; nếu đã khóa thì qua luồng xem xét theo thẩm quyền. |
| Điểm thành phần từ chuyên cần | Chỉ tính lại nếu công thức có dùng dữ liệu này; điểm đã khóa cần quy trình điều chỉnh tương ứng. |
| Kết quả học phần đã hoàn tất | Xác định tác động và mở hồ sơ xử lý liên quan, không âm thầm thay đổi kết quả cuối. |
| Báo cáo đã chốt | Giữ dấu vết phiên bản/số liệu tại thời điểm chốt và quy trình phát hành bản điều chỉnh. |

Không mặc định đính chính chuyên cần làm đổi học phí, hoàn học phí, công nhận tín chỉ hay điều kiện tốt nghiệp. Chỉ mở rộng tác động khi chính sách hoặc quan hệ dữ liệu thực tế của cơ sở có quy định.

Cũng không chạy lại điều kiện tiên quyết hoặc tranh suất đăng ký chỉ vì sửa một buổi chuyên cần. Đó là các quyết định của nghiệp vụ đăng ký, trừ khi phát hiện phải mở riêng hồ sơ sửa một quyết định đăng ký sai.

### 7.3. Kết quả đã được sử dụng cần có dấu vết phiên bản

Danh sách thi L1 có thể đã được tạo từ tổng hợp chuyên cần V8. Khi đính chính tạo V9:

- Lưu được L1 từng dùng V8.
- Xác định sinh viên nào có kết luận khác giữa V8 và V9.
- Có người chịu trách nhiệm xử lý danh sách đã khóa.
- Cho thấy rõ trạng thái hiện tại: đủ điều kiện theo dữ liệu mới, đang chờ cập nhật danh sách hay đang chờ quyết định ngoại lệ.

Không tự tạo lại lần thi, hủy bài thi đã làm hoặc sửa điểm thi. Đính chính sự thật về chuyên cần và quyết định xử lý một lần thi đã diễn ra là hai nghiệp vụ có thẩm quyền khác nhau.

## 8. Sản phẩm mẫu: hồ sơ đính chính đầu-cuối và các nhánh đối chiếu

Các tình huống dưới đây độc lập, không cộng dồn số liệu giữa các ca. Mỗi ca có tổng thời lượng được tính là **1.500 phút**, gồm **10 buổi, mỗi buổi 150 phút**, trừ khi nêu thay đổi khác.

### Ca A: Ghi nhầm vắng, đính chính làm đạt ngưỡng

Sinh viên A thuộc lần đăng ký REG-A7-01 ở CS210-01, theo chương trình QTPM-2027.1. Bảng đã xác nhận ghi:

- Có mặt đủ 7 buổi: 1.050 phút.
- Vắng các buổi B03, B05, B09: 0 phút mỗi buổi.
- Yêu cầu DC-A sửa B05 từ 0 thành 150 phút do giảng viên nhập nhầm.
- Hồ sơ trong hạn, có xác minh và được duyệt theo DC-MH-2027.1.
- Danh sách dự thi chưa khóa.

Kết quả:

| Chỉ tiêu | Trước | Sau |
|---|---:|---:|
| Phút tham gia hợp lệ | 1.050 | 1.200 |
| Phút phải tham gia | 1.500 | 1.500 |
| Tỷ lệ | 70% | 80% |
| Điều kiện chuyên cần | Chưa đạt | Đạt |

Thay đổi không phải là “cộng thưởng 150 phút”. Đây là thay thế kết quả sai của B05 bằng dữ kiện đúng, sau đó tính lại.

Hệ thống có thể cập nhật điều kiện chuyên cần trong danh sách còn mở. Chỉ khi các điều kiện khác cũng đạt mới kết luận sinh viên đủ điều kiện dự thi toàn diện.

**Sản phẩm đầu ra hoàn chỉnh cho Ca A.** Quy ước bổ sung của riêng ca này: dòng B05 của REG-A7-01 đang ở R-A/v12, bảng đã xác nhận là B-A/v3, tổng hợp trước sửa là V8. Đây là mã minh họa của hồ sơ, không phải định dạng lưu trữ bắt buộc.

| Thành phần hồ sơ DC-A sau hoàn tất | Giá trị/kết quả cần lưu |
|---|---|
| Phạm vi | Minh Hải; K2027; QTPM-2027.1; HK1-2027; CS210-01; B05; REG-A7-01. |
| Nguồn được xét | R-A/v12 ghi vắng, 0 phút; giữ nguyên sự kiện giảng viên xác nhận B-A/v3. |
| Đề nghị và căn cứ | Sửa thành tham gia 150 phút; biên bản giảng viên phụ trách xác minh nhập nhầm, gắn tham chiếu vào DC-A; hồ sơ trong hạn. |
| Quyết định | Cán bộ học vụ được phân quyền duyệt đúng thay đổi 0 → 150 phút trên R-A/v12; lưu người, thời điểm và lý do duyệt; dùng CC-MH-2027.1 và DC-MH-2027.1. |
| Áp dụng nguồn | Tạo R-A/v13 liên kết R-A/v12 và DC-A, bảng hiện hành B-A/v4; ghi một lần áp dụng AP-A duy nhất. |
| Tính lại | V9 = 1.200/1.500 phút = 80%; kết luận đạt riêng điều kiện chuyên cần; V8 = 1.050/1.500 vẫn tra cứu được. |
| Đầu ra liên quan | Danh sách dự thi còn mở được làm mới phần chuyên cần và tham chiếu V9; không tạo lần thi mới, không đổi điểm. |
| Đối soát và đóng hồ sơ | Đối chiếu R-A/v13, B-A/v4, V9 và phần chuyên cần trong danh sách; DC-A chuyển đã đối soát sau khi tất cả đầu ra thuộc phạm vi khớp. |
| Thông báo cho người học | “DC-A đã hoàn tất: B05 được sửa từ 0 thành 150 phút; chuyên cần là 1.200/1.500 phút, đạt ngưỡng 80%. Phần chuyên cần trong danh sách còn mở đã cập nhật; quyền dự thi còn phụ thuộc các điều kiện khác.” |

Trong hồ sơ thực tế, các trường người thực hiện, thời điểm và tham chiếu bằng chứng phải có giá trị cụ thể trước khi đóng; bảng trên quy định nội dung bắt buộc chứ không thay thế việc điền hồ sơ thật.

**Tiêu chí chấp nhận của sản phẩm mẫu:**

| Mã | Cho trước | Khi | Thì |
|---|---|---|---|
| A1 | R-A/v12, xác minh 150 phút, đúng thẩm quyền và đúng phạm vi | Duyệt rồi áp dụng DC-A | Sinh đúng một R-A/v13 và AP-A; lưu trước/sau, căn cứ, người và thời điểm. |
| A2 | Nguồn đã áp dụng, danh sách còn mở | Hoàn tất tính lại và đối soát | V9 là 1.200/1.500; phần chuyên cần dùng V9; không kết luận thay các điều kiện dự thi khác. |
| A3 | AP-A đã hoàn tất | Nhận lại yêu cầu áp dụng DC-A | Trả kết quả đã áp dụng; không sinh thêm thay đổi và không cộng thêm 150 phút. |
| A4 | R-A đã đổi sang phiên bản khác trước khi áp dụng DC-A | Kiểm tra điều kiện thực hiện | Chặn áp dụng trên v12; chuyển xác minh/tính tác động và duyệt lại nếu vẫn cần, không ghi đè dữ liệu mới. |

**Ba điểm phân tích thiết kế:**

1. **Gắn với lần đăng ký và phiên bản nguồn:** tránh sửa sang lần học lại cùng mã CS210, đồng thời phát hiện quyết định không còn khớp dữ kiện hiện hành.
2. **Lưu riêng quyết định và lần áp dụng:** cho phép phân biệt “đã được duyệt” với “đã sửa nguồn”, chống tác vụ gửi lại tạo tác động kép.
3. **Đối soát từng đầu ra thay vì đóng ngay sau sửa:** danh sách thi có thể cập nhật chậm hoặc lỗi, nên người học cần biết phần nào đã xong và phần nào còn chờ.

**Nhánh ngoại lệ của cùng ca:** nếu R-A/v13 và V9 đã ghi thành công nhưng cập nhật danh sách lỗi, giữ DC-A ở “đã áp dụng, chờ đối soát danh sách”. Người phụ trách thử lại riêng tác vụ cập nhật danh sách bằng V9; không cộng phút vào nguồn lần nữa và chưa dùng thông báo “đã hoàn tất” ở bảng trên. Hai ca B/C sau đây là các dữ kiện độc lập để so sánh, không nối tiếp số liệu của Ca A.

### Ca B: Có phép không đồng nghĩa có mặt

Sinh viên B đang có 1.080 phút tham gia. B05 bị ghi vắng 0 phút. Sinh viên nộp hai nội dung:

1. Đề nghị công nhận đã tham gia 120 phút của B05.
2. Giải trình 30 phút vắng còn lại có lý do được chấp thuận.

Giảng viên xác minh 120 phút có mặt là đúng. Theo CC-MH-2027.1:

```text
Phút tham gia sau sửa = 1.080 + 120 = 1.200
Tỷ lệ = 1.200 / 1.500 = 80%
30 phút có phép không được cộng vào phút tham gia
```

Hồ sơ có thể lưu “vắng có phép 30 phút”, nhưng không ghi “có mặt đủ 150 phút”. Nếu chỉ có đơn xin phép mà không có kết luận về 120 phút tham gia, không đủ cơ sở để tự tăng tử số.

### Ca C: Đính chính giảm tỷ lệ sau khi đã khóa danh sách thi

Sinh viên C có 1.230 phút, tương ứng 82%. B05 đang ghi đủ 150 phút, nhưng xác minh cho thấy thực tế chỉ tham gia 60 phút.

```text
Chênh lệch = 60 - 150 = -90 phút
Phút tham gia đúng = 1.230 - 90 = 1.140
Tỷ lệ đúng = 1.140 / 1.500 = 76%
```

Danh sách thi đã khóa trước khi có hồ sơ. Không được từ chối đính chính chỉ vì nó làm kết quả xấu đi; cũng không tự hủy lần thi.

Cách xử lý theo cấu hình giả định:

1. Chuyển hồ sơ đến người có thẩm quyền với kết quả đã khóa.
2. Thể hiện rõ dữ liệu trước/sau và danh sách thi đã dùng phiên bản cũ.
3. Khi được duyệt, áp dụng dữ kiện chuyên cần đúng.
4. Gắn trạng thái cần xem xét lại điều kiện dự thi và giao người xử lý theo chính sách.
5. Lưu quyết định về lần thi/kết quả học vụ thành hồ sơ liên quan, không trộn vào thao tác sửa phút chuyên cần.

Nếu điểm đã được công bố, việc điều chỉnh điểm hoặc xử lý lần thi còn cần quy trình tương ứng. Thông báo cho sinh viên phải tách “đã sửa chuyên cần” khỏi “đã có quyết định cuối cùng về kết quả thi”.

## 9. Các ngoại lệ cần phân tích riêng

### 9.1. Hai người cùng sửa một bản ghi

Cả DC-01 và DC-02 đều xem R/v12. DC-01 được áp dụng trước, tạo R/v13. Khi áp dụng DC-02:

- Không ghi đè R/v13 bằng dữ liệu được duyệt dựa trên R/v12.
- Hiển thị xung đột và nội dung hiện hành.
- Yêu cầu xác minh/đánh giá tác động lại nếu vẫn cần sửa.
- Nếu hai yêu cầu trùng hẳn nội dung, liên kết hoặc đóng yêu cầu dư theo quy tắc, không cộng hai lần.

Mục tiêu là không để quyết định hợp lệ tại thời điểm xem trước trở thành một thay đổi sai tại thời điểm thực hiện.

### 9.2. Buổi bị hủy và buổi học bù

Khi B04 bị hủy, cần xác định nó có còn nằm trong mẫu số không. Khi học bù B04-BU:

- Phải biết buổi bù thay thế buổi gốc hay là hoạt động bổ sung.
- Không tính cả hai chỉ vì cùng tồn tại trong lịch.
- Không tự chuyển tất cả kết quả có mặt của buổi gốc sang buổi bù.
- Kiểm tra phạm vi sinh viên phải tham gia theo chính sách.

Sửa một buổi 150 phút có thể thay đổi mẫu số của cả lớp, khác hoàn toàn sửa 150 phút tham gia của một người.

### 9.3. Chuyển lớp hoặc lịch thay đổi

Nếu sinh viên chuyển từ CS210-01 sang CS210-02, phải dựa vào mốc hiệu lực chuyển lớp để xác định buổi cần tính và khả năng chuyển kết quả chuyên cần theo chính sách.

Một đính chính không được tạo hai bản ghi được tính cho cùng một nghĩa vụ học tập. Ngược lại, không xóa dữ kiện lịch sử của lớp cũ chỉ vì danh sách hiện tại không còn sinh viên đó.

Nếu bằng chứng đặt sinh viên ở hai buổi trùng thời gian, cần xác minh phạm vi thực tế và lịch đã thay đổi hay chưa. Không công nhận đủ thời lượng cả hai chỉ để giải quyết đơn nhanh.

### 9.4. Học lại, học cải thiện và công nhận tín chỉ

- Học lại/học cải thiện: chuyên cần gắn với từng lần đăng ký; không lấy phút của lần trước bù cho lần sau nếu không có chính sách riêng.
- Công nhận tín chỉ: không tạo các buổi “có mặt” giả để hợp thức hóa học phần được công nhận.
- Miễn một số hoạt động: lưu căn cứ miễn và áp dụng cách tính riêng mà cơ sở phê duyệt, không đổi dữ kiện vắng thành có mặt.
- Lần thi bổ sung: xác định chính sách xét điều kiện cho chính lần thi đó, không mặc nhiên lấy kết luận của lần thi trước.

### 9.5. Phải sửa tiếp một đính chính đã áp dụng

Không xóa hồ sơ cũ hay sửa lại nội dung quyết định đã ký duyệt. Tạo yêu cầu mới tham chiếu lần đính chính trước, xác minh lại và sinh phiên bản tiếp theo.

“Hoàn tác” cũng là một thay đổi nghiệp vụ mới. Dữ liệu xung quanh có thể đã khác, nên không được đơn giản khôi phục toàn bộ bảng cũ rồi làm mất các thay đổi hợp lệ khác.

## 10. Các quy tắc bất biến và tiêu chí nghiệm thu

### 10.1. Quy tắc cần luôn giữ

1. Mỗi đính chính nhắm đúng bản ghi, lần đăng ký và phiên bản nguồn.
2. Không thay sự thật về tham gia bằng quyết định cho phép vắng hoặc miễn điều kiện.
3. Chỉ người có thẩm quyền theo đúng cơ sở/phạm vi chính sách mới được quyết định.
4. Chưa được duyệt theo yêu cầu của chính sách thì chưa đổi dữ liệu hiệu lực.
5. Một yêu cầu được áp dụng tối đa một lần; gửi lại không được nhân đôi tác động.
6. Không mất giá trị cũ, người xác nhận cũ và liên kết căn cứ.
7. Tính lại từ dữ kiện hiệu lực, không tính từ tỷ lệ đã làm tròn.
8. Phân biệt hoàn tất ở nguồn với hoàn tất cập nhật đầu ra.
9. Không tự sửa đăng ký, lần thi hoặc điểm đã khóa ngoài phạm vi được duyệt.
10. Quyết định và kết quả phải giải thích lại được bằng phiên bản chính sách đã lưu.

### 10.2. Bộ tình huống kiểm thử nghiệp vụ

| Điều kiện/Thao tác | Kết quả cần quan sát |
|---|---|
| Sinh viên gửi đơn cho lần đăng ký của người khác | Từ chối quyền truy cập/thao tác; không tiết lộ hồ sơ người khác. |
| Đơn thiếu buổi hoặc chỉ có mã học phần | Không cho gửi như một yêu cầu sửa dòng đã xác định. |
| Người duyệt không có phạm vi lớp hoặc loại hồ sơ | Không cho duyệt; không đổi dữ liệu nguồn. |
| Đơn chỉ chứng minh vắng có phép | Không tự đổi thành có mặt. |
| Phút đề nghị lớn hơn thời lượng buổi | Báo không hợp lệ theo quy tắc, không tự cắt số rồi áp dụng. |
| Tỷ lệ làm tròn hiện 80% nhưng giá trị gốc dưới 80% | Kết luận chuyên cần chưa đạt theo CC-MH-2027.1. |
| Phiên bản nguồn đã đổi sau khi duyệt | Chặn áp dụng trên dữ liệu cũ và chuyển xử lý xung đột. |
| Nhấn áp dụng hai lần hoặc nhận lại cùng tác vụ | Chỉ có một phiên bản thay đổi và một tác động thực tế. |
| Cập nhật nguồn thành công, danh sách thi cập nhật lỗi | Thể hiện phần đã xong/phần còn chờ; thử lại không cộng phút lần nữa. |
| Đơn làm giảm chuyên cần sau khóa danh sách | Chuyển đúng thẩm quyền và ghi tác động, không âm thầm hủy lần thi. |
| Sửa thời lượng của một buổi | Tính lại toàn bộ đối tượng thực sự bị ảnh hưởng, không chỉ người nộp đơn. |
| Sinh viên học lại cùng mã học phần | Không thay đổi chuyên cần của lần đăng ký khác. |
| Bảng không có buổi nào được tính | Không chia cho 0 hoặc kết luận tự động đạt. |
| Người xem tổng hợp không có quyền xem bằng chứng | Vẫn xem được kết quả cần thiết nhưng không mở được tài liệu hạn chế. |

Với sửa theo lô, phải chỉ rõ từng dòng được duyệt và cách xử lý thành công/thất bại. Không để nút “sửa cả lớp” âm thầm thay đổi các sinh viên ngoài danh sách người duyệt đã kiểm tra.

## Lỗi thường gặp và cách sửa

| Cách làm sai / biểu hiện | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chỉ dùng sinh viên + mã CS210 để tìm dòng cần sửa. | Nhầm lần đăng ký học lại hoặc nhầm lớp ở kỳ khác; tỷ lệ của lần học không liên quan bị đổi. | Sai: sửa mọi bản ghi CS210 của A. Đúng: kiểm tra cơ sở + kỳ + lớp + buổi + lần đăng ký + phiên bản nguồn trước khi duyệt. |
| Đổi vắng có phép thành đủ 150 phút có mặt. | Trộn chấp thuận lý do với dữ kiện tham gia; có thể làm người chưa đạt chuyên cần thành đạt. | Sai: giấy phép vắng ⇒ 150 phút. Đúng: chỉ ghi phút được xác minh; lưu riêng lý do được chấp thuận và quyết định miễn nếu có. |
| Xét đạt dựa vào tỷ lệ đã làm tròn 80%. | 1.199/1.500 phút có thể hiển thị 80% nhưng thực tế thấp hơn ngưỡng. | So sánh 5 × 1.199 = 5.995 với 4 × 1.500 = 6.000; kết luận chưa đạt theo CC-MH-2027.1, không dùng nhãn hiển thị làm căn cứ. |
| Duyệt 0 → 150 phút trên v12 rồi ghi đè v13. | Dữ kiện đã thay đổi sau khi duyệt, nên quyết định không còn khớp nguồn; mất thay đổi hợp lệ của người khác. | Chặn áp dụng khi phiên bản không khớp; đối chiếu nguồn mới, xác minh và duyệt lại nội dung còn cần sửa. |
| Thử lại cả thao tác sửa nguồn khi danh sách thi cập nhật lỗi. | Nhầm trạng thái đầu ra với trạng thái nguồn, làm cộng phút hoặc tạo phiên bản thừa. | Tra mã lần áp dụng; nếu nguồn đã thành công thì chỉ thử lại đầu ra còn chờ, giữ nguyên tổng chuyên cần đã tính đúng. |
| Xóa buổi hủy khỏi mẫu số nhưng giữ phút có mặt đã ghi cho buổi đó. | Tử số và mẫu số không cùng phạm vi, có thể tạo tỷ lệ vượt 100% hoặc sai kết luận. | Tính lại cả hai từ các buổi hiệu lực; buổi hủy không được tính thì phút của buổi đó cũng không đóng góp; buổi bù được xét riêng. |
| Báo “đủ điều kiện thi” ngay khi chuyên cần được sửa đạt. | Các điều kiện khác hoặc danh sách thi đã khóa chưa được giải quyết; người học nhận kỳ vọng sai. | Thông báo riêng kết quả chuyên cần, trạng thái danh sách và phần còn chờ; chuyển quyết định về lần thi/điểm cho đúng quy trình, kể cả khi có phúc khảo liên quan. |

## Bài thực hành

Các bài dưới đây độc lập, không cộng dồn dữ kiện giữa bài tập hoặc với các ca minh họa. Nếu không ghi khác, dùng cấu hình Minh Hải, K2027, QTPM-2027.1, CC-MH-2027.1 và DC-MH-2027.1 ở mục 3.

### Bài 1 — Chọn đúng lần học cần sửa

Sinh viên E có hai lần đăng ký CS210, mỗi lần đều có một buổi mang mã cục bộ B05:

| Lần đăng ký | Kỳ học | Lớp học phần | B05 hiện tại |
|---|---|---|---|
| REG-E-01 | HK1-2027 | CS210-01 | v2: 0 phút |
| REG-E-02 | HK2-2027 | CS210-02 | v1: 90 phút |

Đơn DC-E ghi rõ “B05 của CS210-01, HK1-2027 tại Minh Hải, cần sửa thành 120 phút”; chưa áp dụng thay đổi nào. Yêu cầu đầu ra: (1) lập bộ định danh dòng cần xác minh, bao gồm phiên bản nguồn; (2) nêu bản ghi phải giữ nguyên và lý do; (3) xác định có thể tự ghi nhận 120 phút chỉ từ đơn hay chưa. Không cần tính tổng chuyên cần vì đề chưa cung cấp các buổi còn lại.

### Bài 2 — Sửa phạm vi buổi hủy và buổi bù

Lớp có 10 buổi, mỗi buổi 150 phút. REG-F-01 hiện có 1.080/1.500 phút; B04 ghi vắng 0 phút. Xác minh B04 thực tế bị hủy và chính sách không tính buổi hủy. Tất cả dữ kiện còn lại không thay đổi; việc sửa trạng thái B04 đã được đúng thẩm quyền duyệt.

Yêu cầu đầu ra: (1) tính tổng phút và kết luận sau khi loại B04; (2) xác định phạm vi người học cần tính lại; (3) xét nhánh tiếp theo: một buổi B04-BU thay thế, thời lượng 150 phút, sau đó đã tổ chức hợp lệ và nằm trong nghĩa vụ của REG-F-01; F vắng buổi bù. Tính lại tỷ lệ và giải thích vì sao không được chuyển dữ kiện tham gia từ buổi gốc hoặc tính cả hai buổi.

### Bài 3 — Xung đột và gửi lại tác vụ

REG-G-01 có 10 buổi hợp lệ, mỗi buổi 150 phút. DC-G đã được duyệt sửa B05 từ v6: 0 phút thành 120 phút; tổng lúc duyệt là 1.080/1.500 phút. Trước lúc áp dụng DC-G, một đính chính khác hợp lệ đã tạo v7: 60 phút; tổng hiện hành là 1.140/1.500 phút. Sau đối chiếu, giảng viên vẫn xác minh đúng là 120 phút; người có thẩm quyền duyệt lại đúng thay đổi từ v7.

Yêu cầu đầu ra: lập bảng ba bước gồm (1) xử lý lần áp dụng DC-G dựa trên v6; (2) giá trị và tổng sau khi thực hiện quyết định mới trên v7, giả sử không có thay đổi khác; (3) kết quả khi nhận lại cùng tác vụ đã thực hiện ở bước 2. Nêu rõ phiên bản cuối, chênh lệch thực sự và số lần tác động của quyết định mới.

### Bài 4 — Tổng hợp: xác minh khác đề nghị và danh sách đã khóa

Tại Minh Hải, sinh viên D thuộc K2027, chương trình QTPM-2027.1, lớp CS210-01, kỳ HK1-2027, lần đăng ký REG-D-01. Áp dụng CC-MH-2027.1 và DC-MH-2027.1 đã nêu ở mục 3.

Dữ kiện:

- Có 10 buổi, mỗi buổi 150 phút, tất cả đã tổ chức hợp lệ.
- Chuyên cần hiện tại của D là 1.080/1.500 phút.
- B05 phiên bản 4 đang ghi 0 phút.
- Yêu cầu DC-D đề nghị sửa B05 thành 150 phút.
- Giảng viên xác minh D tham gia 120 phút, 30 phút còn lại vắng có phép.
- Hồ sơ được nộp trong cửa sổ thông thường.
- Người duyệt đang xem bản đề nghị 150 phút, chưa có quyết định.
- Danh sách dự thi đã khóa, dựa trên dữ liệu chuyên cần cũ.
- Một tác vụ khác có thể sửa B05 trong lúc hồ sơ đang được xử lý.

Hãy xác định:

1. Nội dung nào có thể được duyệt dựa trên xác minh hiện có?
2. Tỷ lệ sau sửa là bao nhiêu? Điều kiện chuyên cần đổi thế nào?
3. Hồ sơ cần qua luồng nào vì danh sách thi đã khóa?
4. Nếu B05 đã chuyển sang phiên bản 5 trước lúc áp dụng thì làm gì?
5. Thông báo kết quả nào đủ rõ mà không hứa vượt quá phạm vi?

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4 sau khi tự giải</summary>

**Bài 1.** Dòng cần xác minh có bộ định danh Minh Hải + HK1-2027 + CS210-01 + B05 + REG-E-01, phiên bản v2. REG-E-02/B05/v1 ở HK2-2027 phải giữ nguyên 90 phút vì đó là lần đăng ký và lần tổ chức lớp khác. Đơn là đề nghị, chưa phải kết luận xác minh hoặc quyết định duyệt; chưa được tự ghi 120 phút vào nguồn. Hai dòng cùng mã học phần và mã buổi cục bộ không tạo thành một dòng dùng chung.

**Bài 2.** Sau loại B04, mẫu số là 1.500 − 150 = 1.350 phút; tử số vẫn 1.080 vì B04 trước đó đóng góp 0 phút. Tỷ lệ 1.080/1.350 = 80%, đạt riêng chuyên cần. Phải tính lại mọi lần đăng ký thuộc phạm vi nghĩa vụ của B04, vì sửa trạng thái buổi tác động mẫu số chứ không chỉ hồ sơ của F. Ở nhánh buổi bù đã tổ chức, B04 vẫn bị loại, B04-BU đóng góp 150 phút phải tham gia và 0 phút tham gia của F: 1.080/1.500 = 72%, chưa đạt. Tính cả gốc lẫn bù sẽ lặp một nghĩa vụ; tự chuyển “có mặt” hoặc tự miễn buổi bù sẽ ghi sai dữ kiện.

**Bài 3.**

| Bước | Xử lý và kết quả |
|---|---|
| 1. Áp dụng quyết định trên v6 | Chặn do nguồn đang là v7; chưa tạo phiên bản mới hoặc thay tổng 1.140/1.500. Quyết định cũ không còn khớp giá trị 0 phút. |
| 2. Áp dụng quyết định mới trên v7 | Đúng thay đổi là 60 → 120, chênh lệch +60 phút. Tạo v8; tính lại ra 1.200/1.500 = 80%, đạt chuyên cần, không phải 1.260/1.500. Lưu liên kết phiên bản/duyệt lại và một mã lần áp dụng. |
| 3. Nhận lại tác vụ bước 2 | Trả kết quả đã áp dụng của cùng mã lần áp dụng; giữ v8 và 1.200/1.500, không tạo v9 hoặc cộng thêm phút. Quyết định mới tác động nguồn đúng một lần. |

**Bài 4.** Đối chiếu theo năm yêu cầu của đề:

**4.1. Điều chỉnh đề nghị về đúng dữ kiện đã xác minh.** Không duyệt 150 phút khi chỉ xác minh được 120 phút. Cập nhật nội dung đề nghị thành 120 phút và đưa đúng phiên bản/nội dung qua bước duyệt. Lưu riêng 30 phút vắng có phép; không cộng vào tử số.

**4.2. Tính từ dữ liệu nguồn:**

```text
Trước: 1.080 / 1.500 = 72%
Sau:  (1.080 + 120) / 1.500 = 80%
```

Theo chính sách giả định, D chuyển từ chưa đạt sang đạt điều kiện chuyên cần. Chưa đủ dữ kiện để kết luận tất cả điều kiện dự thi đều đạt.

**4.3. Chuyển đến thẩm quyền xử lý kết quả đã khóa.** Trong hạn nộp đơn không làm mất yêu cầu xử lý riêng với danh sách thi đã khóa. Cần lưu danh sách cũ dùng phiên bản nào và có quyết định về việc cập nhật/xem xét danh sách.

**4.4. Không áp dụng mù trên phiên bản 4.** Đọc trạng thái hiện hành trong luồng nghiệp vụ, đối chiếu phiên bản 5 và xác định yêu cầu còn cần thiết không. Nếu còn, xác minh tác động và lấy quyết định phù hợp với dữ liệu mới trước khi áp dụng.

**4.5. Ví dụ thông báo sau khi nguồn đã được áp dụng nhưng danh sách thi còn chờ:**

> Hồ sơ DC-D đã được chấp thuận: B05 được sửa từ 0 thành 120 phút tham gia, 30 phút còn lại ghi nhận vắng có phép. Chuyên cần hiện tại là 1.200/1.500 phút, đạt ngưỡng 80% theo CC-MH-2027.1. Việc cập nhật danh sách dự thi đã khóa đang chờ xử lý theo DC-MH-2027.1; đây chưa phải xác nhận cuối cùng về quyền dự thi.

Thông báo chỉ được dùng khi các bước tương ứng thực sự đã hoàn tất. Nếu mới duyệt, phải nói rõ chưa áp dụng dữ liệu.

</details>

## Câu hỏi tự kiểm tra

1. Tại sao phải lưu cả sự kiện giảng viên xác nhận ban đầu và quyết định đính chính, thay vì thay tên người xác nhận bằng người sửa cuối?
2. “Đã xác minh”, “đã duyệt” và “đã áp dụng” khác nhau ở cam kết nào đối với dữ liệu hiệu lực?
3. Một lượt quét thẻ có đủ chứng minh tham gia trọn buổi không? Cần bổ sung kết luận gì trước khi quyết định số phút?
4. Có được tự áp dụng chính sách chuyên cần mới nhất khi xử lý yêu cầu cho một lần đăng ký cũ không? Khi nào phải lưu hai phiên bản chính sách khác loại?
5. Nếu không có buổi nào thuộc mẫu số, vì sao không được tự gán 100% và kết luận đạt chuyên cần?
6. Đính chính chuyên cần có tự làm thay đổi lần thi, kết quả phúc khảo hoặc công nhận tín chỉ không? Nêu ranh giới xử lý.

<details>
<summary>Mở đáp án câu hỏi tự kiểm tra 1–6</summary>

1. Xác nhận ban đầu chứng minh dữ liệu nào đã được sử dụng tại thời điểm đó; quyết định sau giải thích vì sao dữ liệu thay đổi. Thay tên người xác nhận làm mất trách nhiệm lịch sử và khả năng đối chiếu danh sách thi đã dùng bản cũ.
2. Đã xác minh là có kết luận về dữ kiện; đã duyệt là có quyết định theo thẩm quyền cho đúng nội dung; đã áp dụng mới có phiên bản nguồn mới ghi thành công. Tách ba mốc giúp tránh báo “đã sửa” khi mới duyệt hoặc khi tác vụ ghi nguồn thất bại.
3. Không mặc nhiên đủ: lượt quét chỉ phản ánh một sự kiện ghi nhận, không bao phủ toàn bộ thời gian tham gia. Người xác minh cần đối chiếu đúng người, buổi, lịch và nguồn bổ sung để kết luận thời lượng cụ thể theo chính sách.
4. Không tự thay thế: phải tra phạm vi cơ sở, chương trình của khóa và hiệu lực/chuyển tiếp. Nếu cách tính chuyên cần của lần học cũ vẫn áp dụng nhưng thẩm quyền xử lý hồ sơ theo quy trình hành chính hiện tại, lưu cả phiên bản tính và phiên bản quy trình để giải thích quyết định.
5. Mẫu số 0 không tạo được tỷ lệ chuyên cần có nghĩa. Cần trạng thái chưa đủ dữ liệu/không áp dụng và quy tắc xử lý phù hợp; gán 100% sẽ biến việc chưa xác định nghĩa vụ thành kết luận đạt không có căn cứ.
6. Không tự động. Đính chính có thể tạo thông tin cần xem xét lại điều kiện, nhưng quyết định về lần thi/điểm hoặc phúc khảo thuộc hồ sơ và thẩm quyền tương ứng. Công nhận tín chỉ là quyết định ghi nhận kết quả học tập riêng, không phải tạo phút có mặt giả; các liên kết tác động phải được mở và theo dõi rõ.

</details>

## Checklist nghiệm thu

- [ ] Tra được đúng cơ sở, kỳ học, lớp học phần, buổi, lần đăng ký và phiên bản nguồn; thử cùng mã học phần ở lần học lại không làm đổi nhầm dữ liệu.
- [ ] Lưu đúng chương trình của khóa, phiên bản tính chuyên cần, quy trình đính chính và căn cứ ngoại lệ/chuyển tiếp nếu áp dụng.
- [ ] Kiểm tra thời hạn từ sự kiện xác nhận và múi giờ quy định; hồ sơ quá hạn hoặc ảnh hưởng kết quả khóa được chuyển đúng thẩm quyền.
- [ ] Bằng chứng và kết luận xác minh chỉ rõ phút tham gia; vắng có phép/miễn điều kiện được lưu tách, không tự tăng phút có mặt.
- [ ] Người duyệt có quyền trên đúng phạm vi và nhìn thấy chính xác giá trị trước/sau, phiên bản, tác động cùng đầu ra đã khóa.
- [ ] Kiểm tra 0 ≤ phút tham gia ≤ thời lượng được tính; phép so sánh ngưỡng dùng số gốc và mẫu số 0 có trạng thái riêng.
- [ ] Buổi hủy, buổi bù, chuyển lớp và trùng lịch được đối chiếu theo lịch sử hiệu lực; không nhân đôi nghĩa vụ hay công nhận thời lượng mâu thuẫn.
- [ ] Xung đột phiên bản chặn ghi đè; thử nhận lại cùng tác vụ không tạo thay đổi nguồn hoặc cộng phút thêm.
- [ ] Tra được giá trị cũ/mới, xác nhận cũ, quyết định, người, thời điểm, căn cứ và mã lần áp dụng mà không sửa xóa lịch sử.
- [ ] Đối soát riêng nguồn, tổng hợp và danh sách/báo cáo liên quan; cập nhật lỗi một đầu ra không khiến áp dụng lại nguồn.
- [ ] Thông báo tách kết quả chuyên cần khỏi quyền dự thi hoặc quyết định điểm; không tự sửa lần thi, phúc khảo, đăng ký hay công nhận tín chỉ ngoài phạm vi.
- [ ] Kiểm tra quyền xem bằng chứng và thông báo: người chỉ cần tổng hợp không mở được tài liệu riêng tư, sinh viên không xem hồ sơ người khác.

## Kết luận

Đính chính chuyên cần sau xác nhận là quy trình bảo vệ tính đúng và tính giải thích được của hồ sơ học tập. Phân tích tốt phải giữ được cả dữ kiện ban đầu, căn cứ sửa, thẩm quyền, phiên bản chính sách và tác động thực tế.

Câu hỏi chốt không chỉ là **“đã sửa ô điểm danh chưa?”**, mà còn là **“sửa đúng lần học nào, theo quyền nào, tính lại những gì và kết quả nào vẫn đang chờ quyết định?”**

## Tài liệu tham khảo

Các nguồn sau dùng để đối chiếu cách quản lý chuyên cần và sửa hồ sơ trong từng phạm vi của nguồn, không thay thế quy định của cơ sở triển khai. Ngưỡng 80%, thời hạn 7 ngày và quy trình Minh Hải vẫn là giả định riêng của bài; các kiểm soát phiên bản/đối soát là thiết kế phân tích được đề xuất, không phải khẳng định mọi nguồn bắt buộc cùng một quy trình.

1. **University College London — How to use RegisterUCL.** Tra cách ghi nhận chuyên cần cho sự kiện giảng dạy và hướng dẫn sửa thủ công khi dữ liệu điểm danh cần điều chỉnh; dùng như ví dụ vận hành của một cơ sở. [Tài liệu chính thức UCL](https://www.ucl.ac.uk/staff/task/how-use-registerucl).
2. **UCL Academic Manual — Section 3: UCL Student Attendance Policy.** Tra phạm vi chính sách chuyên cần, yêu cầu theo chương trình và sự phân biệt giữa ghi nhận tham gia với xử lý vắng mặt; không suy rộng ngưỡng hoặc thủ tục của UCL thành quy định tại Việt Nam. [Chính sách chuyên cần UCL](https://www.ucl.ac.uk/study/current-students/academic-manual/chapters/chapter-3-registration-framework-taught-programmes/section-3-ucl-student-attendance-policy).
3. **U.S. Department of Education — FERPA, 34 CFR Part 99, Subpart C (§§99.20–99.22).** Tra trình tự đề nghị sửa hồ sơ giáo dục được cho là sai, phản hồi và xem xét tranh chấp; đây là nguồn so sánh của Hoa Kỳ trong phạm vi FERPA, không phải căn cứ áp dụng tự động cho trường Việt Nam. [Văn bản chính thức và mục sửa hồ sơ](https://studentprivacy.ed.gov/ferpa).
