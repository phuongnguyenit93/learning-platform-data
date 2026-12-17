# Mã học phần và định danh khi đổi tên

> **Trọng tâm bài học:** Phân biệt định danh ổn định, mã tra cứu và phiên bản học phần để một lần đổi tên không làm sai lịch sử học tập. **Nguyên tắc cốt lõi:** Chỉ kết luận giá trị học vụ sau khi đối chiếu đúng cơ sở đào tạo, chương trình áp dụng cho khóa và phiên bản chính sách; tên hoặc mã giống nhau không thay thế được căn cứ công nhận.

## Mục tiêu học tập

- Phân biệt học phần, phiên bản học phần, lớp học phần, kỳ học, lần đăng ký và lần thi trong một hồ sơ đổi mã.
- Phân loại đổi tên/mã, thêm phiên bản, thay thế và hợp nhất bản ghi dựa trên quyết định chuyên môn.
- Thiết kế lịch sử mã/tên có phạm vi và hiệu lực để tra cứu được cả hiện tại lẫn quá khứ.
- Kiểm chứng tiên quyết, học lại và tích lũy theo chương trình của từng khóa mà không nhân đôi tín chỉ.
- Xây dựng tiêu chí nghiệm thu cho trùng lịch, suất cuối, danh sách chờ, phúc khảo và công nhận khi mã thay đổi.

## 1. Vấn đề nghiệp vụ: tên thay đổi nhưng kết quả học tập không được mất dấu

Một học phần có thể đổi tên để diễn đạt rõ nội dung, đổi mã theo quy ước mới, có bản mô tả mới hoặc được thay thế bằng một học phần khác. Những thay đổi này không có cùng ý nghĩa học vụ. Nếu hệ thống dùng chuỗi tên hoặc mã đang hiển thị làm định danh duy nhất, một lần chỉnh danh mục có thể vô tình làm sai bảng điểm, điều kiện tiên quyết, tiến độ chương trình và quyền đăng ký của sinh viên.

Ví dụ, sinh viên đã đạt học phần “Cơ sở dữ liệu” mã `CSDL201`. Nhà trường sau đó dùng tên “Cơ sở dữ liệu quan hệ” và mã `DBS201`. Hệ thống cần trả lời được:

- Đây vẫn là học phần cũ được đổi tên, hay là một học phần mới?
- Kết quả đã đạt có còn đáp ứng chương trình của khóa sinh viên đó không?
- Bảng điểm cấp trước khi đổi tên có cần thay đổi không?
- Khi đăng ký mã mới, sinh viên đang học lại cùng học phần hay học thêm học phần khác?
- Điều kiện tiên quyết đang tham chiếu học phần nào, thuộc phiên bản chương trình nào?

Mục tiêu của bài là xác định ranh giới giữa **định danh học phần**, **mã dùng trong nghiệp vụ** và **thông tin có phiên bản**, từ đó phân tích đúng việc đổi tên, đổi mã và thay thế học phần trong miền quản lý đào tạo `BUSINESS_DOMAIN_EDUCATION`.

> Các mã, cơ sở đào tạo và chính sách trong bài đều là tình huống giả định để học. Không xem chúng là quy định chung áp dụng cho mọi trường. Với hệ thống thực tế, mọi kết luận học vụ phải truy được về cơ sở đào tạo, chương trình áp dụng cho khóa và phiên bản chính sách có hiệu lực.

## 2. Phân biệt những đối tượng dễ bị gộp nhầm

### 2.1. Học phần không phải lớp học phần

| Đối tượng | Ý nghĩa trong quản lý đào tạo | Ví dụ giả định | Điều không nên dùng để định danh nó |
|---|---|---|---|
| Học phần | Đơn vị học tập trong danh mục, có mục tiêu, nội dung và đặc điểm học vụ | Học phần có định danh `HP-0042` | Tên hiển thị có thể sửa |
| Phiên bản học phần | Mô tả học phần được phê duyệt để áp dụng trong một phạm vi và thời gian xác định | `HP-0042/V1` và `HP-0042/V2` | Chỉ số thứ tự phiên bản không kèm học phần |
| Mã học phần | Nhãn nghiệp vụ dùng để tra cứu, trao đổi, in ấn hoặc nhập liệu | `CSDL201`, sau đó `DBS201` | Mã không kèm phạm vi cơ sở đào tạo |
| Lớp học phần | Một lần tổ chức giảng dạy học phần trong một kỳ, có sức chứa và lịch | `LHP-2027-DB-01`, gắn `HP-0042/V1` | Tên học phần hoặc mã học phần đơn lẻ |
| Kỳ học | Khoảng thời gian học vụ theo lịch của cơ sở đào tạo | `KY-2027-1` | Cụm “học kỳ 1” không có năm hoặc hệ đào tạo |
| Lần đăng ký | Một bản ghi sinh viên đăng ký một lớp học phần, có trạng thái và lịch sử | `DK-8101` của sinh viên `SV-A` | Cặp sinh viên + tên học phần |
| Lần thi | Một sự kiện hoặc lượt đánh giá của sinh viên theo quy trình thi | `THI-9201`, gắn lần đăng ký và đợt thi | Mã học phần hoặc số lần học |
| Chương trình áp dụng | Phiên bản yêu cầu đào tạo gắn với đối tượng, khóa và quyết định áp dụng | `CNTT-2026/V1` áp dụng khóa 2026 | Chương trình mới nhất trong danh mục |

Sinh viên có thể có hai lần đăng ký cùng một học phần do học lại. Trong một lần đăng ký có thể có các lần thi hoặc đánh giá khác nhau theo chính sách. Việc đổi tên học phần không tạo thêm lần đăng ký hay biến lần thi cũ thành lần thi của lớp mới.

### 2.2. Ba lớp thông tin cần tách

1. **Định danh ổn định:** dùng để nhận biết đối tượng học phần trong hệ thống. Ví dụ `HP-0042` không mang ý nghĩa “3 tín chỉ” hay “khoa Công nghệ thông tin”, nên không phải thay chỉ vì các thuộc tính đó đổi.
2. **Mã và tên nghiệp vụ:** dùng cho con người. Chúng có thể có lịch sử, ngôn ngữ, phạm vi sử dụng và thời điểm hiệu lực.
3. **Đặc điểm học vụ có phiên bản:** số tín chỉ, chuẩn đầu ra, cấu trúc lý thuyết/thực hành, hình thức đánh giá hoặc thông tin khác theo cách quản trị của trường. Việc thay đổi có thể cần phiên bản mới hoặc học phần mới; không quyết định chỉ bằng việc mã có thay đổi hay không.

Một tên khác không nhất thiết là học phần khác. Ngược lại, hai học phần trùng tên không nhất thiết là một. Mã khác cũng không tự chứng minh có quan hệ thay thế hoặc công nhận tín chỉ.

## 3. Định danh nào phải ổn định, mã nào được thay đổi?

### 3.1. Định danh nội bộ của học phần

Định danh nội bộ được tạo khi học phần được ghi nhận hợp lệ trong danh mục. Hệ thống dùng nó để liên kết các phiên bản, tên, mã và lịch sử thay đổi. Khi chỉ sửa tên mà không thay đối tượng học vụ, định danh này được giữ nguyên.

Trong bài, `HP-0042` là ký hiệu dễ đọc cho định danh ổn định, không phải đề xuất bắt buộc về định dạng kỹ thuật. Hệ thống có thể dùng định dạng khác, miễn là đảm bảo:

- Không sửa định danh để “đồng bộ” với tên hoặc mã mới.
- Không cấp cùng định danh cho hai học phần khác nhau trong cùng phạm vi quản lý.
- Không dùng định danh đã ngừng hoạt động để tạo một học phần khác.
- Không xóa dấu vết của học phần đã có lớp, đăng ký, kết quả hoặc công nhận tín chỉ.

Định danh ổn định giúp theo dõi lịch sử nhưng **không tự quyết định giá trị học vụ của mọi phiên bản**. Nếu hai phiên bản khác nhau về số tín chỉ hoặc chuẩn đầu ra, vẫn phải kiểm tra quy tắc áp dụng cho từng chương trình và khóa.

### 3.2. Mã học phần là khóa tra cứu có phạm vi

Mã thường thể hiện quy ước của cơ sở đào tạo, nhưng không nên suy ra mọi thuộc tính từ hình thức mã. Ký tự `2` trong `DBS201` không đương nhiên có nghĩa học kỳ 2, năm thứ hai hoặc 2 tín chỉ nếu trường không định nghĩa như vậy.

Cần chốt tối thiểu những câu hỏi sau với đơn vị quản lý danh mục:

| Câu hỏi | Quyết định phải ghi nhận |
|---|---|
| Mã duy nhất ở cấp nào? | Toàn trường, từng cơ sở, từng hệ đào tạo hay một phạm vi khác |
| Phân biệt chữ hoa/chữ thường không? | Quy tắc nhập và đối chiếu mã |
| Có giữ số 0 đầu mã không? | Mã là chuỗi nghiệp vụ, tránh chuyển sang số làm mất dữ liệu |
| Mã cũ còn dùng để tìm kiếm không? | Khoảng hiệu lực và cách hiển thị kết quả lịch sử |
| Có cho phép tái sử dụng mã đã ngừng dùng không? | Nếu có, cách phân giải theo thời điểm và đối tượng; phương án an toàn hơn thường là không tái sử dụng |
| Khi chuyển dữ liệu giữa các trường thì mã có đủ không? | Thêm định danh cơ sở và thông tin đối chiếu; không mặc định hai mã giống nhau là một |

Trong ví dụ xuyên suốt, trường giả định `GD-A` quy định mã không được tái sử dụng cho học phần khác, kể cả khi đã ngừng cấp. Đây là lựa chọn quản trị của ví dụ, không phải quy định học vụ toàn ngành.

### 3.3. Tên hiển thị không phải khóa nhận diện

Một học phần có thể có tên tiếng Việt, tên tiếng Anh, tên viết tắt và tên được dùng ở một thời điểm trước. Cần chỉ rõ đâu là tên chính thức trên từng loại tài liệu, đâu là tên hỗ trợ tìm kiếm.

- Sửa lỗi chính tả không được làm sinh viên mất liên kết với kết quả cũ.
- Bổ sung bản dịch không tạo thêm học phần hoặc thêm tín chỉ.
- Đổi tên khoa phụ trách không tự đổi định danh học phần.
- Tìm theo tên cũ có thể dẫn đến học phần hiện tại, nhưng phải cho người dùng thấy tên cũ và hiệu lực của nó.

## 4. Phân loại thay đổi trước khi cập nhật danh mục

Không bắt đầu từ thao tác “sửa dòng học phần”. Trước hết phải xác định điều gì thực sự thay đổi và quyết định nào của cơ sở đào tạo cho phép thay đổi đó.

| Tình huống | Cách biểu diễn có thể phù hợp | Điều phải kiểm chứng |
|---|---|---|
| Sửa lỗi gõ tên, không đổi ý nghĩa học vụ | Giữ định danh; lưu lịch sử chỉnh sửa | Cách xử lý tài liệu đã phát hành và quyền sửa lỗi |
| Đổi tên hoặc đổi mã để thống nhất cách gọi | Giữ định danh; thêm bản ghi tên/mã theo hiệu lực | Quyết định xác nhận vẫn là cùng học phần, phạm vi áp dụng |
| Cập nhật nội dung hoặc cách đánh giá nhưng vẫn được quản lý là cùng học phần | Giữ định danh, thêm phiên bản học phần | Mức thay đổi, khóa áp dụng, cách dùng kết quả phiên bản trước |
| Thay đổi đáng kể về chuẩn đầu ra hoặc cấu trúc học tập | Có thể cần học phần mới | Quyết định chuyên môn và quy tắc chuyển tiếp, không chỉ phần trăm nội dung |
| Tách một học phần thành hai hoặc gộp nhiều học phần thành một | Tạo các đối tượng cần thiết và quan hệ chuyển tiếp | Công nhận đủ/thiếu tín chỉ, điều kiện kết hợp, chống tính hai lần |
| Phát hiện hai bản ghi thực ra là cùng một học phần | Quy trình hợp nhất bản ghi có kiểm soát | Chứng cứ, bản ghi đích, bảo toàn tham chiếu và lịch sử |
| Hai học phần khác nhau có tên giống nhau | Giữ định danh riêng | Phân biệt theo chương trình, đơn vị, bậc đào tạo hoặc đặc điểm học vụ |

Không có một ngưỡng thay đổi nội dung duy nhất dùng cho mọi cơ sở. Trường cần định nghĩa thẩm quyền xác định “cùng học phần”, điều kiện tạo phiên bản mới và trường hợp phải tạo học phần mới. Người phân tích không được tự tuyên bố tương đương chỉ vì tên gần giống hoặc cùng số tín chỉ.

### 4.1. Đổi tên khác với thay thế

**Đổi tên:** `HP-0042` vẫn là đối tượng cũ; thông tin tên hoặc mã có lịch sử mới.

**Thay thế:** `HP-0099` là đối tượng khác, được cho phép đáp ứng một yêu cầu mà trước đây dùng `HP-0042` trong một phạm vi xác định. Phải lưu quan hệ và chính sách chuyển tiếp, không sửa mọi tham chiếu cũ sang học phần mới.

Ví dụ, “Hệ quản trị dữ liệu” 4 tín chỉ không tự trở thành “Cơ sở dữ liệu” 3 tín chỉ chỉ vì nhà trường ngừng mở học phần cũ. Khi cho sinh viên khóa cũ học học phần mới, cần quyết định rõ: dùng kết quả nào, công nhận bao nhiêu tín chỉ, có nội dung bổ sung không và cách tính điểm theo chương trình của khóa đó.

### 4.2. Các quan hệ cần đặt tên chính xác

| Quan hệ | Ý nghĩa | Không được suy diễn |
|---|---|---|
| Mã cũ hoặc bí danh | Cách gọi khác của cùng một học phần | Không phải một học phần khác đã được công nhận tương đương |
| Thay thế | Một học phần được dùng thay một học phần khác theo quyết định | Không mặc nhiên có hiệu lực ngược chiều |
| Tương đương | Được công nhận đáp ứng yêu cầu theo phạm vi phê duyệt | Không mặc nhiên có hiệu lực ở mọi chương trình, khóa hoặc thời điểm |
| Công nhận tín chỉ | Quyết định áp dụng kết quả học tập vào hồ sơ của một sinh viên hoặc nhóm được quy định | Không tự phát sinh từ trùng tên hay trùng mã |
| Học phần không được tích lũy đồng thời | Hai kết quả không được cộng tín chỉ trùng theo chính sách | Không đồng nghĩa hai bản ghi phải hợp nhất |
| Đồng tổ chức giảng dạy | Các nhóm người học có thể học chung hoạt động hoặc lịch | Không chứng minh chúng có cùng định danh và cùng yêu cầu học vụ |

Với quan hệ tương đương hoặc thay thế, cần làm rõ chiều áp dụng. Nếu `A` đáp ứng yêu cầu của `B` và `B` đáp ứng yêu cầu của `C`, không được tự suy ra `A` đáp ứng `C` khi chính sách chưa quy định tính bắc cầu.

## 5. Quản lý hiệu lực: biết thông tin nào đúng cho ai và khi nào

### 5.1. Không chỉ lưu “tên hiện tại”

Một lịch sử mã hoặc tên cần đủ dữ kiện để phân giải, chẳng hạn:

| Thông tin | Mục đích |
|---|---|
| Cơ sở đào tạo và phạm vi danh mục | Phân biệt các mã trùng nhau ở các nơi khác nhau |
| Định danh học phần | Nối lịch sử về đúng đối tượng |
| Mã/tên và ngôn ngữ | Xác định nội dung hiển thị hoặc đối chiếu |
| Vai trò của tên/mã | Chính thức, cũ, viết tắt, hỗ trợ tìm kiếm |
| Thời điểm bắt đầu và kết thúc hiệu lực | Tra cứu theo thời điểm nghiệp vụ |
| Quyết định phê duyệt và phiên bản chính sách | Giải thích cơ sở của thay đổi |
| Thời điểm ghi nhận, người ghi nhận, lý do | Phân biệt thay đổi có hiệu lực với thời điểm nhập hệ thống |

Khoảng hiệu lực nên được quy ước rõ. Nếu chọn dạng `[từ ngày, trước ngày kết thúc)`, bản ghi cũ kết thúc tại `2027-08-01`, bản ghi mới bắt đầu tại `2027-08-01`, thì không có một ngày vừa áp dụng cả hai mã chính thức trong cùng phạm vi. Cơ sở cho phép nhiều mã chính thức đồng thời phải mô tả rõ phạm vi của từng mã, không giải quyết bằng việc chọn ngẫu nhiên bản ghi đầu tiên.

### 5.2. Ngày hiệu lực khác ngày nhập dữ liệu

Giả sử quyết định đổi tên có hiệu lực ngày 01/08/2027 nhưng được nhập hệ thống ngày 10/08/2027:

- **Hiệu lực nghiệp vụ** trả lời tên nào được phép áp dụng cho giao dịch tại ngày 05/08/2027.
- **Thời điểm ghi nhận** trả lời tại ngày 06/08/2027 hệ thống đã biết quyết định đó hay chưa.

Hai mốc khác nhau đặc biệt quan trọng khi giải thích vì sao chứng từ đã phát hành có tên cũ, hoặc khi nhập bổ sung quyết định có hiệu lực trước thời điểm nhập. Hệ thống không được âm thầm sửa lịch sử giao dịch để giả như đã biết thông tin từ trước.

Nếu không hỗ trợ tái dựng mọi trạng thái quá khứ, vẫn phải giữ dấu vết quyết định, lịch sử thay đổi và bản tài liệu đã phát hành đủ để kiểm tra. Không hứa khả năng tái dựng mà dữ liệu không cung cấp.

### 5.3. Chương trình theo khóa là mốc đối chiếu học vụ

Danh mục hiện hành không thay thế chương trình áp dụng cho sinh viên. Một sinh viên khóa 2026 có thể tiếp tục phải đáp ứng `CNTT-2026/V1` trong khi sinh viên khóa 2027 dùng `CNTT-2027/V1`.

Khi kiểm tra tiên quyết hoặc xét tích lũy, cần đồng thời biết:

1. Sinh viên thuộc chương trình và khóa nào; có quyết định chuyển chương trình hay không.
2. Yêu cầu học phần đang được xét trong phiên bản chương trình nào.
3. Kết quả đã đạt gắn với học phần, phiên bản và lần đăng ký nào.
4. Có quan hệ chuyển tiếp hoặc quyết định công nhận nào được phép áp dụng.
5. Phiên bản chính sách quy định ngưỡng đạt, cách dùng kết quả học lại và chống tính trùng.

Không tra cứu tên mới nhất rồi kết luận sinh viên đã hoặc chưa đủ điều kiện.

## 6. Mô hình dữ liệu nghiệp vụ tối thiểu

Đây là mô hình khái niệm để thảo luận với đơn vị đào tạo, không bắt buộc mọi hệ thống phải tổ chức thành đúng các bảng này.

```mermaid
flowchart TD
    CS["Cơ sở đào tạo"] -->|quản lý| HP["Học phần có định danh ổn định"]
    HP -->|có| PB["Phiên bản học phần được phê duyệt"]
    HP -->|có| MT["Lịch sử mã và tên theo phạm vi, hiệu lực"]
    PB -->|được tổ chức qua| LHP["Lớp học phần"]
    KY["Kỳ học"] -->|xác định thời gian của| LHP
    LHP -->|tiếp nhận| DK["Lần đăng ký của sinh viên"]
    DK -->|có| THI["Lần thi hoặc đánh giá"]
    THI -->|tạo| KQ["Kết quả có dấu vết"]
    CT["Chương trình áp dụng theo khóa"] -->|định nghĩa| YC["Yêu cầu học phần và tiên quyết"]
    YC -->|tham chiếu| PB
    QD["Quy tắc chuyển tiếp hoặc quyết định công nhận"] -->|cho phép dùng kết quả trong phạm vi| YC
    KQ -->|được đối chiếu với| YC
```

Mũi tên biểu diễn quan hệ nghiệp vụ, không phải thứ tự xử lý hay số lượng bản ghi bắt buộc. Lớp phải gắn phiên bản học phần và kỳ học cụ thể; mã/tên chỉ giúp tìm đối tượng, không thay liên kết này.

### 6.1. Tham chiếu và bản chụp phải có vai trò khác nhau

- **Tham chiếu định danh** phục vụ liên kết, kiểm tra học vụ và tìm đủ lịch sử của đối tượng.
- **Bản chụp thông tin đã dùng** phục vụ việc chứng minh giao dịch hoặc tài liệu đã hiển thị gì tại thời điểm phát sinh/phát hành.

Ví dụ, một dòng kết quả học tập có tham chiếu đến `HP-0042/V1` và lần đăng ký `DK-8101`. Khi phát hành bảng điểm, hệ thống lưu tên/mã đã in cùng phiên bản mẫu và dấu vết phát hành theo yêu cầu lưu trữ của trường. Sau này đổi tên không được khiến bản bảng điểm đã cấp tự biến thành một văn bản khác.

Trường có thể cho phép cấp lại bảng điểm với tên mới, giữ tên cũ hoặc ghi chú cả hai. Đó là chính sách phát hành tài liệu, cần có căn cứ và ghi rõ loại bản cấp lại. Không được mặc định mọi tài liệu lịch sử đều phải dùng tên mới, cũng không mặc định không bao giờ được sửa lỗi trên tài liệu cũ.

### 6.2. Những ràng buộc đáng kiểm tra

- Một bản ghi lịch sử mã/tên phải gắn đúng học phần và cơ sở đào tạo.
- Trong phạm vi quy định duy nhất, một mã tại một thời điểm phải phân giải được một cách xác định.
- Không có hai tên chính thức cùng ngôn ngữ chồng hiệu lực trong cùng phạm vi, trừ khi chính sách cho phép và có quy tắc chọn rõ ràng.
- Lớp đã mở phải giữ được phiên bản học phần được phê duyệt khi mở; việc đổi danh mục không tự đổi phiên bản của lớp.
- Không xóa phiên bản đã được lớp, chương trình hoặc kết quả học tập tham chiếu.
- Ngừng cho mở lớp mới không đồng nghĩa xóa học phần khỏi lịch sử hoặc từ chối mọi hồ sơ phúc khảo còn được phép.
- Một quyết định thay thế hoặc công nhận phải chỉ rõ phạm vi áp dụng; không chỉ là cờ `equivalent = true` trên cặp mã.

## 7. Sản phẩm mẫu: đổi tên và đổi mã tại trường GD-A

### 7.1. Dữ kiện

Trường giả định `GD-A` có các dữ kiện sau:

| Nội dung | Dữ kiện học tập |
|---|---|
| Học phần | `HP-0042`, phiên bản `V1`, 3 tín chỉ |
| Tên và mã trước thay đổi | “Cơ sở dữ liệu”, `CSDL201` |
| Quyết định danh mục | `QD-DM-27`: từ 01/08/2027 dùng “Cơ sở dữ liệu quan hệ”, `DBS201` |
| Bản chất thay đổi | Quyết định xác nhận chỉ đổi tên/mã; giữ `HP-0042/V1`, số tín chỉ và chuẩn đầu ra |
| Lịch sử mã | Mã cũ hết hiệu lực cấp mới nhưng vẫn được tra cứu; không được cấp cho học phần khác |
| Chương trình khóa 2026 | `CNTT-2026/V1`, yêu cầu học phần `HP-0042/V1` |
| Chương trình khóa 2027 | `CNTT-2027/V1`, cũng sử dụng `HP-0042/V1`, hiển thị mã mới |
| Chính sách học vụ | `HV-GDA/2027.1`, dùng trong các nhánh giả định được nêu dưới đây |
| Sinh viên An | Khóa 2026, đã đạt `HP-0042/V1` qua `DK-8101`, tên/mã lúc học là tên/mã cũ |

Để tách ranh giới, trường còn có `HP-0099` “Hệ quản trị dữ liệu”, 4 tín chỉ. Đây là học phần khác và **chưa có quyết định** cho phép dùng thay `HP-0042` trong `CNTT-2026/V1`.

### 7.2. Kết quả mong đợi sau ngày đổi mã

1. Tìm `CSDL201` cho thấy `HP-0042` cùng thông báo mã cũ và mã hiện hành `DBS201`.
2. Tìm `DBS201` cũng dẫn đến `HP-0042`, không tạo một đối tượng thứ hai.
3. Kết quả của An vẫn liên kết `HP-0042/V1`, đáp ứng đúng yêu cầu đã nêu trong chương trình khóa 2026.
4. Không tạo quyết định công nhận tín chỉ mới chỉ vì đổi mã. Không cộng thêm 3 tín chỉ vào phần tích lũy của An.
5. Nếu An muốn đăng ký `DBS201`, hệ thống nhận ra đó là học lại cùng học phần; cho phép hay không và cách tính kết quả theo `HV-GDA/2027.1`, không dựa vào việc chuỗi mã khác nhau.
6. Đạt `HP-0099` chưa đủ căn cứ để đánh dấu đã hoàn thành yêu cầu `HP-0042`. Cần quyết định có thẩm quyền hoặc quy tắc được phê duyệt áp dụng cho chương trình của An.

### 7.3. Kiểm tra điều kiện tiên quyết

Trong ví dụ, yêu cầu đăng ký học phần `HP-0080` của `CNTT-2026/V1` là đã đạt `HP-0042/V1`. Chính sách `HV-GDA/2027.1` cho phép dùng kết quả đã đạt trước ngày đổi mã khi định danh và phiên bản không thay đổi.

- An đã đạt theo mã cũ: điều kiện được đáp ứng, vì kết quả gắn đúng học phần/phiên bản.
- Bình chỉ có kết quả `HP-0099`: chưa đáp ứng theo dữ kiện đã cho; không so tên để cho qua.
- Chi có tên học phần viết tay giống tên mới nhưng hồ sơ chuyển tín chỉ chưa được phê duyệt: chưa được dùng tên đó làm bằng chứng đã đạt.

Nếu sau này trường ban hành quan hệ thay thế, phải xét phạm vi chương trình, khóa, thời gian và điều kiện của quan hệ mới. Không sửa các kết luận quá khứ một cách âm thầm.

### 7.4. Hồ sơ đầu ra hoàn chỉnh cho quyết định QD-DM-27

Từ đầu vào mục 7.1, đơn vị đào tạo lập hồ sơ thay đổi dưới đây. Đây là đặc tả nghiệp vụ của **một lần đổi tên/mã**, không phải lệnh cập nhật mọi hồ sơ học tập.

| Thành phần đầu ra | Nội dung được chốt |
|---|---|
| Phân loại và căn cứ | Chỉ đổi tên/mã theo `QD-DM-27`, cơ sở `GD-A`, hiệu lực từ 01/08/2027 |
| Định danh và đặc điểm | Giữ `HP-0042/V1`, 3 tín chỉ, chuẩn đầu ra không đổi; không sinh học phần hoặc phiên bản mới |
| Bản ghi mã/tên cũ | `CSDL201` / “Cơ sở dữ liệu”; kết thúc hiệu lực chính thức tại 01/08/2027 theo quy ước khoảng nửa mở; vẫn giữ để tra cứu lịch sử |
| Bản ghi mã/tên mới | `DBS201` / “Cơ sở dữ liệu quan hệ”; bắt đầu hiệu lực chính thức 01/08/2027, chưa có ngày kết thúc được phê duyệt |
| Bảo toàn lịch sử | Lưu quyết định, phạm vi, thời điểm và người ghi nhận; không tự điền ngày bắt đầu của mã cũ nếu hồ sơ nguồn chưa cung cấp |
| Tham chiếu chương trình | `CNTT-2026/V1` và `CNTT-2027/V1` tiếp tục yêu cầu `HP-0042/V1`; khác cách hiển thị không tạo hai yêu cầu |
| Tham chiếu kết quả của An | Giữ `DK-8101` và kết quả `HP-0042/V1`; đóng góp 3 tín chỉ cho yêu cầu này như trước, không thêm 3 tín chỉ do mã mới |
| Hồ sơ lớp đang mở | Giữ định danh lớp, kỳ, phiên bản, sức chứa và danh sách chờ; thay cách tra cứu không sinh lớp thứ hai |
| Quan hệ công nhận | Không tạo quan hệ mới từ `HP-0099` sang `HP-0042`; giữ trạng thái chưa có căn cứ áp dụng cho `CNTT-2026/V1` |
| Tài liệu đã phát hành | Giữ bản bảng điểm cũ; nếu cần cấp lại thì mở xử lý theo chính sách tài liệu riêng, không sửa bản đã cấp |

Khi hồ sơ này được ghi nhận, đối chiếu đầu-cuối bằng bảng quyết định sau; các tiêu chí chi tiết ở mục 10 là bộ nghiệm thu bổ sung.

| Đầu vào kiểm chứng | Bước đối chiếu | Đầu ra cần lưu/quan sát |
|---|---|---|
| Tra danh mục tại 31/07/2027 và 01/08/2027 | Phân giải trong `GD-A` theo ngày hiệu lực | Cùng `HP-0042/V1`; ngày đầu dùng mã/tên cũ, ngày sau dùng mã/tên mới, không chồng hiệu lực chính thức |
| Tìm mã cũ sau ngày đổi | Tra lịch sử mã, rồi lấy mã hiện hành | Một kết quả `HP-0042`, có nhãn mã cũ và mã hiện hành; không tạo học phần mới |
| An đăng ký `HP-0080` | Dùng `CNTT-2026/V1`, kết quả `DK-8101` và `HV-GDA/2027.1` | Tiên quyết `HP-0042/V1` đạt; lưu căn cứ kiểm tra, không tạo công nhận mới |
| An chọn một lớp `DBS201` để học lại | Phân giải về `HP-0042/V1`, tìm lần học cũ | Nhận diện học lại; chỉ tạo lần đăng ký mới nếu thỏa chính sách, không sửa `DK-8101` thành lần học mới |
| Bình dùng kết quả `HP-0099` | Tra căn cứ công nhận cho yêu cầu `HP-0042` của khóa 2026 | Chưa đáp ứng theo dữ kiện hiện có; ghi lý do thiếu quyết định, không đổi điểm hay mã kết quả để cho qua |

### 7.5. Vì sao chọn thiết kế này và xử lý ngoại lệ

1. **Giữ định danh, tách lịch sử hiển thị:** Cả hai mã cùng trỏ về một đối tượng nên tra cứu không làm nhân đôi lớp, kết quả hoặc khoản tích lũy. Hiệu lực nửa mở làm rõ ngay ngày chuyển mã thay vì để người dùng chọn tùy ý.
2. **Giữ phiên bản và chương trình theo khóa:** Quyết định chỉ đổi tên/mã nên không có căn cứ tạo `V2` hay chuyển An sang `CNTT-2027/V1`. Kiểm tra đúng chương trình tránh kết luận sai rằng An thiếu một học phần mới.
3. **Tách bằng chứng học tập khỏi tên hiện hành:** Tham chiếu `DK-8101` phục vụ học vụ, bản bảng điểm đã phát hành phục vụ chứng minh tài liệu. Đổi nhãn không được viết lại bài thi, điểm hoặc nội dung bản đã cấp.
4. **Ngoại lệ thiếu căn cứ:** Với `HP-0099`, kết quả là “chưa đáp ứng yêu cầu theo hồ sơ hiện có”, không phải kết luận vĩnh viễn không tương đương. Chỉ đánh giá lại khi có quyết định hợp lệ đúng phạm vi; quyết định đó không được âm thầm làm thay đổi kết luận đã phát hành trước đây.

## 8. Đổi tên không được phá vỡ các quy trình liên quan

### 8.1. Trùng lịch, tranh suất cuối và danh sách chờ

Mã học phần phục vụ tra cứu, còn sức chứa và lịch thuộc lớp học phần hoặc nhóm hoạt động được tổ chức. Giả sử `LHP-2027-DB-01` tổ chức `HP-0042/V1`, còn 1 chỗ và chỉ có một sức chứa chung dù được tìm thấy bằng cả mã cũ lẫn mã mới.

- Hai màn hình tìm bằng hai mã phải dẫn tới cùng lớp và cùng số chỗ.
- Hai sinh viên tranh chỗ cuối phải được xét trên cùng bản ghi lớp; không tạo hai bộ đếm chỗ theo mã.
- Khi chấp nhận đăng ký, cần cập nhật chỗ theo một quy tắc nhất quán để không vượt sức chứa. Quy tắc ưu tiên và thời điểm xác lập thành công phải do trường quy định.
- Danh sách chờ gắn lớp và người đăng ký, không tách thành hàng chờ “mã cũ” và “mã mới”.
- Đổi tên không xóa cảnh báo trùng lịch. Đối chiếu lịch từ lớp và các hoạt động bắt buộc theo chính sách của trường, không từ tên học phần.

Nếu trường cho một hoạt động giảng dạy phục vụ nhiều lớp/mã thực sự khác nhau, phải mô tả sức chứa chung và hạn mức riêng nếu có. Không thể suy ra cách chia suất chỉ từ việc chúng học chung phòng.

### 8.2. Học lại và các lần thi

Trong nhánh ví dụ, `HV-GDA/2027.1` quy định việc nhận diện học lại dựa trên định danh học phần và các quan hệ học vụ đã được phê duyệt, không dựa trên tên hiển thị. Cách chọn kết quả dùng để tích lũy là một quy tắc riêng cần được trường xác nhận.

Nếu An được phép học lại vào kỳ sau:

- Tạo lần đăng ký mới gắn lớp mới và kỳ mới.
- Giữ lần đăng ký cũ, kết quả cũ và dấu vết cách tính tích lũy.
- Các lần thi mới liên kết lần đăng ký mới theo mô hình thi của trường.
- Không biến lần thi cũ thành một lần thi mới bằng cách sửa mã.

Số lần đăng ký không đồng nhất số lần thi. Một sinh viên có thể có nhiều lần thi hoặc đánh giá được phép trong một lần học; trường cần quy định chính xác phạm vi đếm, đặc biệt khi giới hạn học lại, thi lại hoặc tính học phí.

### 8.3. Phúc khảo

Yêu cầu phúc khảo phải xác định đúng kết quả, lần thi hoặc thành phần đánh giá thuộc phạm vi được phép phúc khảo. Tên và mã học phần là thông tin hỗ trợ nhận biết.

Sau khi đổi tên, người tiếp nhận vẫn phải tìm được hồ sơ bằng mã cũ, nhưng không được ghép nhầm với bài thi ở lần học mới. Thời hạn, đối tượng và thẩm quyền phúc khảo lấy từ chính sách của `GD-A` áp dụng cho đợt đánh giá tương ứng, không tự chuyển sang chính sách mới nhất chỉ vì danh mục đã đổi tên.

### 8.4. Học phí và xét tốt nghiệp

- **Học phí:** đổi tên không tự tạo thêm khoản phải thu. Khoản thu cần liên kết đúng lần đăng ký, đối tượng tính phí và biểu phí được áp dụng. Nếu học lại hoặc đổi số tín chỉ ảnh hưởng phí, phải có căn cứ riêng.
- **Xét tốt nghiệp:** tính hoàn thành trên chương trình áp dụng theo khóa và các quyết định công nhận hợp lệ. Cùng một kết quả học phần không được cộng thêm lần nữa chỉ vì có hai mã trong lịch sử.
- **Công nhận tín chỉ:** nếu nhận dữ liệu từ trường khác, mã phải kèm nguồn và bằng chứng. Trùng `DBS201` ở hai trường không chứng minh nội dung tương đương hay tự cho phép tích lũy.

## 9. Quy trình thay đổi danh mục có thể kiểm soát

### Bước 1: Xác định bản chất và phạm vi

Nêu rõ đây là sửa lỗi, đổi tên, đổi mã, thêm phiên bản, tạo học phần mới hay hợp nhất bản ghi trùng. Xác định cơ sở đào tạo, bậc/hệ đào tạo, ngôn ngữ, chương trình, khóa và thời điểm chịu tác động.

### Bước 2: Có căn cứ phê duyệt

Lưu quyết định, người có thẩm quyền, ngày hiệu lực và nội dung chuyển tiếp. Hồ sơ cần nói rõ có giữ định danh, phiên bản học phần và giá trị kết quả cũ hay không. Nếu chưa có quyết định về chuyển tiếp, đánh dấu phần chưa xác định; không mặc định công nhận để hoàn thành thao tác.

### Bước 3: Xem tác động lên hồ sơ đang sống

Đối chiếu các lớp đã mở, lần đăng ký, danh sách chờ, quy tắc tiên quyết, chương trình theo khóa, hồ sơ chuyển tín chỉ, kết quả, tài liệu đã phát hành và tích hợp đang dùng mã. Đây là kiểm tra tác động của thay đổi đã được giao, không phải quyền sửa toàn bộ những hồ sơ đó.

### Bước 4: Ghi thay đổi mà không mất lịch sử

Thêm thông tin mã/tên hoặc phiên bản đúng loại. Kết thúc hiệu lực cũ theo quy ước thay vì ghi đè không dấu vết. Nếu hiệu lực hồi tố được phê duyệt, lưu rõ thời điểm ghi nhận và cách xử lý tài liệu, giao dịch chịu ảnh hưởng.

### Bước 5: Công bố đúng bối cảnh sử dụng

Màn hình danh mục hiện tại có thể dùng tên mới; màn hình lịch sử phải cho biết tên đã dùng. Hệ thống nhận dữ liệu ngoài cần có cách tra mã cũ. Nếu gửi thông báo cho sinh viên hoặc giảng viên, nội dung phải phân biệt “đổi tên/mã” với “thay học phần”.

### Bước 6: Kiểm chứng sau thay đổi

Đối chiếu số lượng học phần, lớp, đăng ký và kết quả trước/sau để đảm bảo không nhân đôi. Kiểm tra các nhánh tiên quyết, học lại, trùng lịch, suất cuối, danh sách chờ, phúc khảo và tích lũy liên quan. Không chỉ xác nhận màn hình đã hiện tên mới.

Nếu phát hiện cập nhật sai, thực hiện điều chỉnh có truy vết và đánh giá các giao dịch đã phát sinh trong thời gian sai. Không xóa lịch sử hoặc đặt lại toàn bộ dữ liệu liên quan về trạng thái trước thay đổi mà bỏ qua giao dịch mới.

## 10. Tiêu chí chấp nhận cho bài toán đổi tên/mã

Các tiêu chí dưới đây áp dụng cho đúng dữ kiện `GD-A`, `QD-DM-27` và `HV-GDA/2027.1` trong bài.

| Mã | Tình huống | Kết quả cần quan sát |
|---|---|---|
| AC-01 | Sau 01/08/2027, tra mã cũ `CSDL201` | Thấy đúng `HP-0042`, mã hiện hành và thông tin mã cũ; không có học phần mới được sinh ra |
| AC-02 | Tra danh mục tại thời điểm trước ngày hiệu lực | Trả tên/mã hiệu lực ở thời điểm được hỏi, không chỉ tên hiện tại |
| AC-03 | Xét tiên quyết `HP-0080` cho An theo `CNTT-2026/V1` | Kết quả đã đạt `HP-0042/V1` được nhận diện dù mang mã cũ |
| AC-04 | An đăng ký mã mới khi đã có kết quả mã cũ | Nhận diện cùng học phần, đi vào kiểm tra học lại của chính sách; không coi là tích lũy độc lập |
| AC-05 | Hai người cùng đăng ký chỗ cuối từ hai cách tìm mã | Tổng đăng ký thành công không vượt sức chứa; xử lý phần còn lại theo quy tắc chờ/ưu tiên của trường |
| AC-06 | Đổi tên trong lúc đã có người chờ | Giữ nguyên lớp và vị trí chờ theo chính sách, không tạo hàng chờ mới |
| AC-07 | Một hồ sơ phúc khảo dùng mã cũ | Tìm được đúng lần thi/kết quả; quyền và thời hạn phúc khảo không bị đổi bởi tên mới |
| AC-08 | Sinh viên có kết quả `HP-0099` yêu cầu công nhận `HP-0042` | Không tự công nhận khi chưa có căn cứ áp dụng cho chương trình đó |
| AC-09 | Tạo học phần khác với mã cũ đã ngừng cấp | Bị từ chối theo quy tắc không tái sử dụng mã của `GD-A` |
| AC-10 | Xét tín chỉ tích lũy sau đổi tên | Một kết quả không được cộng hai lần do có cả mã cũ và mã mới |
| AC-11 | Xem bản bảng điểm đã phát hành trước đổi tên | Giữ được bản đã phát hành và dấu vết; cấp lại, nếu có, theo chính sách tài liệu |
| AC-12 | Tra mã `DBS201` từ cơ sở khác | Không ghép vào `GD-A/HP-0042` chỉ vì trùng chuỗi mã |

Khi triển khai ở một trường khác, phải thay các giả định bằng chính sách được phê duyệt của trường đó. Đặc biệt, AC-04 không quy định sinh viên luôn được học lại và AC-05 không tự chọn quy tắc ai đến trước được phục vụ trước.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Dùng tên làm khóa liên kết | Tên có thể sửa hoặc dịch; sửa một dấu khiến hồ sơ không còn khớp | Sai: nối kết quả bằng “Cơ sở dữ liệu”. Đúng: nối `HP-0042/V1`, lưu tên làm thông tin hiển thị/lịch sử |
| Dùng mã không kèm phạm vi | Mã trùng giữa hai cơ sở hoặc hai thời kỳ làm ghép sai học phần | Sai: coi mọi `DBS201` là một. Đúng: phân giải theo cơ sở, phạm vi và hiệu lực; hồ sơ ngoài trường cần chứng cứ riêng |
| Cứ đổi mã là tạo học phần mới | Nhầm nhãn với đối tượng làm nhân đôi yêu cầu chương trình, tín chỉ và quyền đăng ký | Với `QD-DM-27`, giữ `HP-0042/V1`, thêm lịch sử mã; đối chiếu số học phần/kết quả trước và sau |
| Cùng định danh nghĩa là mọi phiên bản tương đương | Bỏ qua thay đổi tín chỉ, chuẩn đầu ra và chuyển tiếp dẫn đến công nhận sai | Sai: tự nhận mọi `V2` cho yêu cầu `V1`. Đúng: kiểm tra phiên bản và quyết định áp dụng cho khóa trước khi dùng kết quả |
| Ghi đè tên/mã trên mọi hồ sơ cũ | Không tách danh mục hiện hành với thông tin đã phát hành nên không giải thích được bảng điểm, lớp cũ và chứng từ | Giữ tham chiếu ổn định, lịch sử tên/mã và bản tài liệu đã cấp; cấp lại có dấu vết theo chính sách tài liệu |
| Chuyển mọi sinh viên sang chương trình mới nhất | Đồng nhất danh mục với chương trình theo khóa làm sai yêu cầu tốt nghiệp | Sai: An khóa 2026 tự dùng `CNTT-2027/V1`. Đúng: dùng `CNTT-2026/V1` trừ khi có quyết định chuyển chương trình |
| Suy thay thế là hai chiều hoặc bắc cầu | Cờ tương đương thiếu phạm vi làm công nhận vượt thẩm quyền | Lưu chiều, chương trình, khóa, hiệu lực và điều kiện; quan hệ A đáp ứng B không tự cho phép B đáp ứng A hay A đáp ứng C |
| Ngừng mở lớp là xóa học phần | Nhầm trạng thái hoạt động với yêu cầu lưu trữ khiến mất hồ sơ phúc khảo và căn cứ xác minh văn bằng | Chặn mở lớp mới theo trạng thái nhưng giữ học phần/phiên bản đã được tham chiếu và hồ sơ lịch sử |
| Tìm đúng tên là chọn đúng lần học/lần thi | Một sinh viên có thể học lại và có nhiều lần thi; chọn dòng mới nhất làm phúc khảo nhầm | Xác nhận sinh viên, lần đăng ký, lớp, kỳ, phiên bản học phần và lần thi/thành phần đánh giá; không định vị chỉ bằng tên hiện tại |

## Bài thực hành

Bốn bài dưới đây **độc lập**, không cộng dồn dữ kiện. Chính sách bổ sung ghi trong từng bài chỉ áp dụng cho nhánh đó, không thay dữ kiện sản phẩm mẫu ở mục 7.

### Bài 1. Lập lịch sử hiệu lực và giải thích dữ liệu đến muộn

**Đầu vào:** Tại `GD-A`, `QD-DM-27` có hiệu lực 01/08/2027 nhưng được nhập ngày 10/08/2027. Trước đó hệ thống chỉ biết mã `CSDL201` cho `HP-0042/V1`. Có bảng điểm được phát hành ngày 06/08/2027 mang mã cũ; chính sách tài liệu giả định `TL-GDA/2027.1` yêu cầu giữ bản đã cấp, việc cấp lại phải có hồ sơ riêng.

**Đầu ra:** Lập hai dòng lịch sử mã theo quy ước nửa mở; trả lời tra cứu hiệu lực cho 31/07 và 05/08 sau khi đã ghi nhận quyết định. Tách riêng kết luận “hệ thống đã biết gì ngày 06/08” và cách xử lý bản bảng điểm đó. Không tự bịa ngày bắt đầu mã cũ.

### Bài 2. Phân giải một tập hồ sơ nhập danh mục

**Đầu vào:** Sau 01/08/2027, áp dụng đúng `QD-DM-27` tại `GD-A`. Chương trình `CNTT-2026/V1` yêu cầu `HP-0042/V1`; một tệp có bốn dòng sau:

| Dòng | Nguồn và nội dung |
|---|---|
| R1 | `GD-A`, mã `CSDL201`, `HP-0042/V1`, 3 tín chỉ, tên cũ |
| R2 | `GD-A`, mã `DBS201`, `HP-0042/V1`, 3 tín chỉ, tên mới |
| R3 | `GD-A`, mã `DBS201`, `HP-0042/V2`, 4 tín chỉ; không kèm quyết định phiên bản |
| R4 | `GD-B`, mã `DBS201`, định danh nguồn `EXT-77`, 3 tín chỉ; chưa có quyết định công nhận |

**Đầu ra:** Với mỗi dòng, ghi định danh đích có thể khẳng định, vai trò mã và hành động xử lý. Nêu số học phần `GD-A` được xác nhận từ R1–R2; giải thích vì sao chưa thể dùng R3–R4 để thay yêu cầu của khóa 2026. Không sửa kết quả học tập để hợp thức hóa dòng nhập.

### Bài 3. Kiểm chứng sức chứa chung sau đổi mã

**Đầu vào:** Lớp `LHP-2027-DB-01` của `GD-A`, kỳ `KY-2027-1`, tổ chức `HP-0042/V1`, sức chứa 30, đã có 29 đăng ký xác nhận. Lớp học thứ Hai 09:00–11:00. Ba sinh viên A, B, C đều thuộc `CNTT-2027/V1`, đã thỏa tiên quyết và chưa học học phần này. Riêng A đã có lớp bắt buộc thứ Hai 08:00–10:00 cùng các tuần học.

Chính sách giả định riêng `DK-GDA/2027.2` quy định: kiểm tra trùng lịch trước cấp chỗ; người trùng lịch bị từ chối và không vào hàng chờ; các yêu cầu hợp lệ được quyết định tuần tự trên cùng lớp; khi đầy thì chờ theo thứ tự hợp lệ; gửi lại cùng mã yêu cầu không sinh giao dịch mới. Thứ tự được xác lập là `REQ-A` tìm bằng mã cũ, `REQ-B` tìm bằng mã mới, `REQ-C` tìm bằng mã cũ, rồi gửi lại `REQ-C` bằng mã mới. Ban đầu chưa có người chờ.

**Đầu ra:** Lập bảng bốn yêu cầu với trạng thái, lý do, số chỗ đã xác nhận và vị trí chờ. Viết hai tiêu chí Given–When–Then chứng minh đổi mã không chia đôi sức chứa hoặc bỏ qua trùng lịch.

### Bài 4. Gắn quyết định công nhận và phúc khảo đúng hồ sơ

**Đầu vào:** Nhánh độc lập tại `GD-A`: Dũng thuộc `CNTT-2026/V1`, có yêu cầu `HP-0042/V1` 3 tín chỉ. Hai lần đăng ký cũ của Dũng là `DK-9001` (thi `THI-A`, kết quả chưa đạt) và `DK-9002` (thi `THI-B`, kết quả chưa đạt), cùng học phần nhưng khác lớp/kỳ. Dũng đề nghị phúc khảo **`THI-A`**; bộ phận tiếp nhận đã xác nhận hồ sơ nằm trong thời hạn/đối tượng theo `PK-GDA/2026.2` của đợt thi đó.

Quyết định riêng `QD-CN-08`, theo `CN-GDA/2027.1`, công nhận kết quả đã đạt `EXT-77` từ `GD-B` (4 tín chỉ ở nguồn) để đáp ứng đúng yêu cầu 3 tín chỉ trên của Dũng. Quyết định công nhận đã có hiệu lực trước ngày đổi mã và còn hiệu lực ở cả hai thời điểm đối chiếu. Quyết định không áp dụng cho người khác; mỗi yêu cầu chỉ tích lũy tối đa số tín chỉ được công nhận, không cộng trùng các bằng chứng. Mã hiển thị của `HP-0042` vừa đổi theo `QD-DM-27`. Sinh viên Hạnh cùng khóa nộp bản sao quyết định của Dũng nhưng chưa có quyết định cho mình.

**Đầu ra:** Lập bộ kết luận gồm: liên kết nguồn–quyết định–yêu cầu chương trình; số tín chỉ được tính trước/sau đổi mã; đích hồ sơ phúc khảo; dữ liệu phải bảo toàn; cách xử lý đề nghị của Hạnh. Không tự dự đoán điểm sau phúc khảo, tạo lần thi/lần đăng ký giả cho công nhận hoặc chuyển chính sách phúc khảo sang bản mới nhất.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Bài 1:** Dòng cũ là `GD-A/HP-0042`, `CSDL201`, kết thúc hiệu lực chính thức tại 01/08/2027; ngày bắt đầu giữ theo hồ sơ nguồn, chưa biết thì không tự điền. Dòng mới là cùng học phần, `DBS201`, từ 01/08/2027, chưa có ngày kết thúc được phê duyệt; lưu ngày ghi nhận 10/08 và `QD-DM-27`. Sau khi cập nhật, tra ngày 31/07 trả mã cũ, 05/08 trả mã mới. Tại 06/08 hệ thống chưa ghi nhận quyết định, nên có thể giải thích bản đã phát hành bằng dấu vết thời điểm ghi nhận; không được giả rằng hệ thống đã biết từ 01/08. Giữ nguyên bản bảng điểm theo `TL-GDA/2027.1`; nhu cầu cấp lại mở hồ sơ riêng, vì hiệu lực danh mục không tự sửa tài liệu đã cấp.
2. **Bài 2:** R1 và R2 cùng đích `GD-A/HP-0042/V1`; R1 là lịch sử mã/tên cũ, R2 là mã/tên hiện hành. Hai dòng xác nhận **một** học phần của `GD-A`, không phải hai học phần hay hai yêu cầu chương trình. R3 khai cùng định danh gốc nhưng chưa đủ căn cứ xác nhận `V2`/4 tín chỉ; đưa vào đối soát quyết định chuyên môn, không cho ghi đè `V1` hoặc tự dùng cho khóa 2026. R4 giữ nguồn `GD-B/EXT-77`, không ghép vào `GD-A/HP-0042` chỉ do trùng mã; cần hồ sơ công nhận đúng phạm vi. Không tự hợp nhất R3–R4 vào R2, vì thay đổi đặc điểm và công nhận là hai loại quyết định khác đổi tên.
3. **Bài 3:** Bảng kết quả theo `DK-GDA/2027.2`:

   | Yêu cầu | Kết quả và lý do | Đã xác nhận | Hàng chờ |
   |---|---|---|---|
   | `REQ-A` | Từ chối do trùng lịch 09:00–10:00; không giữ chỗ | 29 | Rỗng |
   | `REQ-B` | Xác nhận chỗ cuối; không trùng lịch | 30 | Rỗng |
   | `REQ-C` | Chờ do lớp đã đầy | 30 | C ở vị trí 1 |
   | Gửi lại `REQ-C` | Trả kết quả đã có, không tạo đăng ký/chờ thứ hai | 30 | C vẫn vị trí 1 |

   **AC-a:** Given lớp còn một chỗ và A trùng lịch đã nêu, When A tìm bằng mã cũ rồi đăng ký, Then yêu cầu bị từ chối, số xác nhận vẫn 29 và A không có trong hàng chờ. **AC-b:** Given B đã chiếm chỗ cuối của cùng lớp, When C gửi `REQ-C` bằng mã cũ rồi gửi lại bằng mã mới, Then chỉ có một mục chờ cho C ở vị trí 1 và số xác nhận vẫn 30. Kết quả phụ thuộc lớp, lịch và quy tắc xử lý yêu cầu, không phụ thuộc chuỗi mã đã tìm.
4. **Bài 4:** Liên kết công nhận là `GD-B/EXT-77` → `QD-CN-08` → Dũng / `CNTT-2026/V1` / yêu cầu `HP-0042/V1`. Tính **3 tín chỉ**, không phải 4 hoặc 3 + 4; trước và sau đổi mã đều là 3 vì mã không đổi quyết định hay yêu cầu chương trình. Hồ sơ phúc khảo đích là Dũng / `DK-9001` / `THI-A`, kiểm tra lớp/kỳ và dùng `PK-GDA/2026.2`; không chuyển sang `DK-9002`/`THI-B` chỉ vì dòng đó mới hơn. Giữ cả hai lần học, lần thi, kết quả cũ, quyết định công nhận và tên/mã từng dùng; kết quả phúc khảo nếu có cập nhật đúng hồ sơ với dấu vết, sau đó xét tích lũy lại theo quy tắc chống trùng. Không tạo lần đăng ký/lần thi giả từ quyết định công nhận. Hạnh chưa được công nhận dựa vào quyết định cá nhân của Dũng; tiếp nhận hồ sơ riêng để xét theo thẩm quyền, không mở rộng phạm vi tự động.

</details>

## Câu hỏi tự kiểm tra

Giữ nguyên dữ kiện trường `GD-A` ở mục 7. Xét **độc lập** các tình huống sau; không cộng dồn thay đổi giữa các câu:

1. Đơn vị nhập liệu đề nghị tạo một học phần mới cho `DBS201` vì không muốn sửa hồ sơ có mã `CSDL201`. Em giữ hay tạo định danh mới? Vì sao?
2. Sinh viên An đã đạt `CSDL201` và màn hình tích lũy sau đổi mã báo thêm một học phần bắt buộc chưa hoàn thành là `DBS201`. Cần đối chiếu những tham chiếu nào?
3. Một đơn vị khác đề nghị dùng lại mã `CSDL201` cho học phần “Khai phá dữ liệu”. Theo dữ kiện của trường, xử lý thế nào?
4. Một đề xuất mới đổi “Cơ sở dữ liệu” từ 3 thành 4 tín chỉ nhưng chưa có quyết định xác định đó là phiên bản mới hay học phần thay thế. Có được xử lý như đổi tên đơn thuần không? Thiếu thông tin gì?
5. Hai người đăng ký `LHP-2027-DB-01` còn một chỗ: người thứ nhất tìm bằng mã cũ, người thứ hai bằng mã mới. Có được coi là hai lớp hoặc hai quỹ chỗ không?
6. Hồ sơ chuyển tín chỉ từ trường `GD-B` ghi mã `DBS201`, 3 tín chỉ. Có thể tự động đánh dấu hoàn thành `HP-0042` cho sinh viên `GD-A` không?
7. Sinh viên xin phúc khảo kết quả của `DK-8101`, nhưng nhân viên tìm thấy một lần đăng ký mới cùng tên hiện tại. Những định danh nào cần xác nhận trước khi mở hồ sơ xử lý?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. Giữ `HP-0042/V1` theo `QD-DM-27`; thêm lịch sử mã/tên. Tạo đối tượng thứ hai sẽ gây sai nhận diện và không giải quyết đúng nhu cầu giữ lịch sử.
2. Đối chiếu chương trình `CNTT-2026/V1`, yêu cầu `HP-0042/V1`, kết quả của `DK-8101` và ánh xạ mã cũ/mới. Không sửa điểm để chữa lỗi tham chiếu danh mục.
3. Từ chối tái sử dụng theo chính sách mã của `GD-A`; cấp mã khác qua quy trình danh mục phù hợp.
4. Không. Cần quyết định chuyên môn về định danh/phiên bản, chuẩn đầu ra, khóa và thời gian áp dụng, xử lý kết quả cũ, số tín chỉ được công nhận và yêu cầu chuyển tiếp.
5. Không. Cùng một lớp, một nguồn sức chứa trong dữ kiện đã cho. Quy tắc xử lý cạnh tranh và chờ lấy từ chính sách trường.
6. Không. Cần xác nhận nguồn, học phần thực tế, kết quả và quyết định công nhận theo chương trình của sinh viên; mã và số tín chỉ giống nhau chưa đủ.
7. Xác nhận sinh viên, lần đăng ký `DK-8101`, lớp, kỳ, phiên bản học phần, lần thi/thành phần kết quả được yêu cầu phúc khảo và chính sách áp dụng. Không chọn chỉ theo tên mới.

</details>

## Checklist nghiệm thu

- [ ] Quyết định phân biệt rõ đổi tên/mã, phiên bản mới, thay thế hay hợp nhất; nêu cơ sở, phạm vi và ngày hiệu lực.
- [ ] Định danh `HP-0042/V1` giữ nguyên trong nhánh chỉ đổi tên/mã; số học phần không tăng do có thêm bí danh.
- [ ] Tra mã cũ và mới trả cùng học phần; mã ở cơ sở khác không bị ghép tự động.
- [ ] Khoảng hiệu lực chính thức phân giải đúng cả ngày trước và đúng ngày chuyển; có dấu vết ngày ghi nhận khác ngày hiệu lực.
- [ ] Chương trình theo khóa giữ đúng phiên bản; tiên quyết dùng kết quả và căn cứ chuyển tiếp được phép, không dùng tên gần giống.
- [ ] Lớp, kỳ, sức chứa và hàng chờ không bị tách theo mã; thử hai yêu cầu tranh suất cuối và gửi lại yêu cầu không làm vượt chỗ/nhân đôi.
- [ ] Kiểm tra trùng lịch từ lớp và các hoạt động bắt buộc vẫn cho cùng kết luận khi đổi cách tìm mã.
- [ ] Học lại tạo lần đăng ký đúng lớp/kỳ mới nếu được phép; các lần thi cũ/mới không bị ghép hoặc đánh số lại do đổi mã.
- [ ] Phúc khảo tìm đúng sinh viên, lần đăng ký và lần thi/thành phần kết quả; dùng chính sách của đợt phù hợp.
- [ ] Công nhận tín chỉ có quyết định đúng người/chương trình/phạm vi; đổi mã không cộng thêm tín chỉ hoặc khoản thu.
- [ ] Bảng điểm đã phát hành, kết quả và phiên bản đã được tham chiếu vẫn truy vết được; cấp lại theo chính sách tài liệu.
- [ ] Các nhánh thiếu quyết định, tái sử dụng mã cũ và công nhận ngoài phạm vi có lý do từ chối/chờ xác minh rõ ràng, không được tự cho qua.

## Kết luận

Mã và tên giúp con người nhận biết học phần; định danh ổn định giữ được liên kết qua thời gian. Lịch sử mã/tên, phiên bản học phần và chương trình theo khóa giải thích thông tin nào áp dụng cho từng hồ sơ. Quan hệ thay thế hoặc công nhận tín chỉ là quyết định học vụ có phạm vi, không phải hệ quả tự động của đổi tên.

Một thay đổi danh mục chỉ an toàn khi hệ thống vẫn trả lời đúng ba câu hỏi: **đây là học phần nào, thông tin nào đã áp dụng, và kết quả đó được dùng theo chính sách nào của cơ sở đào tạo?**

## Tài liệu tham khảo

1. **European Commission, ECTS Users’ Guide 2015, mục 7.1 Course Catalogue và 7.3 Transcript of Records.** Tra cứu thông tin mô tả học phần trong danh mục và bảng kết quả phục vụ minh bạch/công nhận; đây là tham chiếu ECTS, không tự chuyển thành quy định của `GD-A`. [Bản chính thức](https://education.ec.europa.eu/sites/default/files/document-library-docs/ects-users-guide_en.pdf).
2. **1EdTech, Course Management Service Information Model v1.0.1 Final, mục 5 về CourseTemplate, CourseOffering, CourseSection và các định danh.** Tra cứu cách mô hình trao đổi dữ liệu tách cấu trúc học phần, tổ chức giảng dạy, định danh và thuộc tính hiển thị; cần ánh xạ sang mô hình từng trường, không mặc định các thuật ngữ tương ứng một-một. [Đặc tả chính thức](https://www.imsglobal.org/lis/lisv2p0p1/CMSInfoModelv1p0p1.html).
3. **Bộ Giáo dục và Đào tạo, Thông tư 08/2021/TT-BGDĐT ban hành Quy chế đào tạo trình độ đại học.** Tra cứu khung quy chế đào tạo để xác định căn cứ và phạm vi áp dụng khi xây dựng quy tắc học phần/chương trình, công nhận và kết quả; đối chiếu bản chính thức, đính chính/sửa đổi và quy chế cơ sở áp dụng cho khóa trước khi kết luận. Văn bản không phải căn cứ cho các mã/chính sách giả định trong bài. [Cổng Thông tin điện tử Chính phủ](https://vanban.chinhphu.vn/default.aspx?docid=203159&pageid=27160).
