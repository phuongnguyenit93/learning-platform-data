# Lần đăng ký học phần và lịch sử tham gia lớp

> **Trọng tâm bài học:** Phân biệt hồ sơ lần đăng ký học phần với giai đoạn thuộc lớp, thực tế dự học và lần thi để tái dựng đúng quá trình học tập. **Nguyên tắc cốt lõi:** Giữ danh tính lần đăng ký ổn định, lưu lịch sử theo thời gian và giải thích mọi quyết định bằng chương trình áp dụng cho khóa cùng phiên bản chính sách của cơ sở đào tạo.

## Mục tiêu học tập

- Phân biệt học phần, kỳ học, lớp học phần, yêu cầu đăng ký, lần đăng ký và lần thi trong một chuỗi sự kiện học vụ.
- Tái dựng các giai đoạn thuộc lớp bằng khoảng hiệu lực, không làm sai nguồn dữ liệu điểm danh khi chuyển lớp.
- Kiểm chứng tiên quyết, trùng lịch, sức chứa và danh sách chờ tại thời điểm xác nhận theo chương trình của khóa.
- Thiết kế kết quả nghiệp vụ cho gửi lại yêu cầu, chuyển lớp thất bại, hủy và rút học phần mà không mất lịch sử.
- Đối chiếu số hồ sơ, số lần học, số lần thi và tín chỉ tích lũy khi có học lại, phúc khảo hoặc công nhận tín chỉ.

## 1. Vì sao cần tách “đăng ký” khỏi “đang ở trong lớp”?

Một sinh viên có thể học cùng một học phần nhiều lần, đổi lớp trong cùng một kỳ, rút học phần trước khi thi, được phúc khảo điểm hoặc được công nhận tín chỉ từ nơi khác. Nếu hệ thống chỉ lưu một dòng “sinh viên đang học lớp nào”, các thay đổi sau sẽ ghi đè lên lịch sử trước đó. Khi có khiếu nại, nhà trường không còn biết sinh viên đã giữ chỗ nào, được áp dụng quy định nào và vì sao khoản thu phát sinh.

Trong phân tích nghiệp vụ đào tạo, **lần đăng ký học phần** là một hồ sơ nghiệp vụ có danh tính riêng, thể hiện việc một sinh viên được tiếp nhận học một học phần trong một kỳ học theo một bối cảnh học vụ cụ thể. **Lịch sử tham gia lớp** mô tả sinh viên được phân vào lớp học phần nào, trong khoảng hiệu lực nào, thông qua lần đăng ký ấy.

Ba loại thông tin trả lời những câu hỏi khác nhau:

- Lần đăng ký: Sinh viên học học phần nào, ở kỳ nào, theo chương trình nào, được chấp nhận với căn cứ nào, đã kết thúc ra sao?
- Lịch sử lớp: Tại một thời điểm, sinh viên thuộc lớp nào và có quyền tham gia hoạt động nào?
- Lịch sử tham dự: Sinh viên thực sự có mặt, vắng hoặc được miễn ở những buổi học nào?

Ba loại thông tin này liên hệ với nhau nhưng không thay thế nhau. Có tên trong danh sách lớp không chứng minh đã dự học; có dữ liệu điểm danh cũng không tự chứng minh việc đăng ký hợp lệ.

Bài học tập trung vào nghiệp vụ giáo dục, không trình bày lại kỹ thuật BA nền tảng. Những chính sách cụ thể bên dưới là ví dụ giả định, không phải quy định chung cho mọi cơ sở đào tạo.

## 2. Phân biệt các đối tượng dễ bị gộp nhầm

| Đối tượng | Ý nghĩa nghiệp vụ | Quan hệ cần giữ rõ |
|---|---|---|
| Học phần | Đơn vị học tập trong danh mục, có mã, tín chỉ và các phiên bản nội dung | Không phải một lớp mở ở một kỳ |
| Kỳ học | Khoảng tổ chức đào tạo có lịch học vụ và các đợt đăng ký | Một kỳ có thể có nhiều đợt, không tạo kỳ mới mỗi lần mở cổng |
| Lớp học phần | Một lần mở lớp cho học phần trong kỳ, có sức chứa và lịch | Có thể có nhóm thực hành đi kèm; không đồng nhất với học phần |
| Yêu cầu đăng ký | Đề nghị thêm, đổi hoặc rút học phần; có thể bị từ chối, hết hạn hoặc gửi lại | Chưa được xác nhận thì không mặc nhiên là lần học |
| Lần đăng ký học phần | Hồ sơ sinh viên được nhận học học phần trong kỳ | Có thể đi qua nhiều lớp mà vẫn là một lần đăng ký |
| Giai đoạn thuộc lớp | Khoảng thời gian một lần đăng ký gắn với một lớp hoặc nhóm | Giữ lại giai đoạn cũ khi đổi lớp |
| Lần thi | Một sự kiện dự thi hoặc đánh giá theo quy chế | Một lần đăng ký có thể có nhiều lần thi; thi lại không nhất thiết học lại |
| Kết quả học phần | Kết quả được xác lập theo quy tắc tổng hợp và công nhận | Không phải trạng thái đăng ký, cũng không luôn bằng điểm một bài thi |
| Công nhận tín chỉ | Quyết định công nhận kết quả trước đây hoặc bên ngoài cho yêu cầu chương trình | Không tự tạo lịch sử sinh viên đã học lớp tại trường |

Một học phần có thể đổi mã hoặc có phiên bản mới. Không kết luận hai học phần tương đương chỉ vì tên giống nhau. Quan hệ thay thế, tương đương và cách tính tín chỉ phải có quyết định áp dụng cho cơ sở đào tạo, chương trình và khóa liên quan.

### Danh tính của một lần đăng ký

Mã lần đăng ký cần ổn định suốt vòng đời. Không dùng riêng bộ “mã sinh viên + mã lớp” để định danh, vì đổi lớp sẽ khiến hệ thống tưởng rằng sinh viên đã tạo một lần học khác. Cũng không mặc định bộ “sinh viên + học phần + kỳ” luôn duy nhất trên toàn bộ lịch sử: sau một lần hủy sớm, nhà trường có thể cho đăng ký mới trong cùng kỳ.

Một ràng buộc thường cần có là: **không có hai lần đăng ký đang hiệu lực chồng nhau cho cùng yêu cầu học phần trong một kỳ**, trừ trường hợp được chính sách cho phép rõ ràng. Phạm vi của ràng buộc còn phụ thuộc chương trình, ngành thứ hai, học phần dùng chung và quan hệ tương đương.

## 3. “Lần thứ mấy” không phải một con số duy nhất

Cần thống nhất ít nhất bốn cách đếm:

1. **Số yêu cầu:** sinh viên đã gửi bao nhiêu đề nghị. Yêu cầu thất bại và yêu cầu trùng vẫn có thể xuất hiện trong nhật ký vận hành.
2. **Số hồ sơ đăng ký:** đã có bao nhiêu hồ sơ được tạo hoặc xác nhận, kể cả hồ sơ về sau bị hủy. Nếu hệ thống cấp mã từ lúc nộp, phải phân biệt hồ sơ chưa xác nhận.
3. **Số lần học được tính theo quy chế:** chỉ những lần thỏa điều kiện của chính sách áp dụng. Ví dụ, hủy trong hạn có thể không tính, còn rút muộn có thể tính.
4. **Số lần thi:** số lượt thi đủ điều kiện được tính theo quy chế thi. Vắng thi có được tính hay không cũng là một quy tắc riêng.

Không ghi đè một số “attempt = 2” rồi dùng nó cho mọi báo cáo. Nên lưu các hồ sơ và sự kiện gốc; khi trình bày số lần học, ghi rõ tiêu chí và phiên bản chính sách dùng để tính. Nếu cần chốt số tại một quyết định học vụ, lưu cả kết quả tính và căn cứ tại thời điểm chốt.

**Ví dụ:** Sinh viên học không đạt ở kỳ trước, được xác nhận đăng ký lại ở kỳ này, rồi chuyển từ lớp A sang lớp B. Có hai lần học được tính nếu cả hai lần đều thuộc diện tính; việc đổi lớp không làm thành ba. Nếu sinh viên thi bổ sung trong lần học thứ hai, số lần thi có thể tăng nhưng số lần đăng ký không tăng.

Nhấn lại nút đăng ký sau lỗi mạng cũng không được tạo thêm một lần học. Hệ thống cần nhận diện việc gửi lại cùng một yêu cầu, trả về kết quả đã xử lý và không trừ chỗ hoặc thu tiền lần nữa.

## 4. Bối cảnh học vụ phải đi cùng hồ sơ

Một quyết định chấp nhận đăng ký cần truy ra được “đúng người, đúng chương trình, đúng thời điểm, đúng quy định”. Chỉ lưu mã học phần và kết quả kiểm tra đạt/không đạt là chưa đủ.

| Nhóm dữ liệu | Căn cứ cần lưu hoặc tham chiếu có phiên bản |
|---|---|
| Cơ sở đào tạo | Trường, đơn vị đào tạo/cơ sở theo phạm vi chính sách |
| Người học | Sinh viên và quá trình học theo chương trình liên quan |
| Chương trình áp dụng | Chương trình của khóa, phiên bản và các quyết định chuyển đổi áp dụng cho cá nhân |
| Học phần | Mã/phiên bản, số tín chỉ được đăng ký, nhóm yêu cầu được đáp ứng |
| Kỳ và đợt | Kỳ học, đợt đăng ký, mốc hạn và múi giờ sử dụng |
| Chính sách | Mã, phiên bản, khoảng hiệu lực và phạm vi đối tượng |
| Điều kiện đầu vào | Kết quả tiên quyết, quyết định công nhận tín chỉ, tải học tập và tình trạng học vụ cần xét |
| Quyết định ngoại lệ | Người có thẩm quyền, lý do, phạm vi và thời hạn ngoại lệ |

Chương trình mới nhất của trường không mặc nhiên thay thế chương trình đang áp dụng cho sinh viên khóa cũ. Quyết định chuyển ngành hoặc chuyển chương trình cũng không nên âm thầm thay căn cứ của các lần đăng ký đã hoàn tất.

Đối với điều kiện tiên quyết, cần xác định rõ:

- Điều kiện lấy từ phiên bản chương trình nào?
- “Đã đạt” căn cứ kết quả được công bố chính thức hay được phép dùng điểm tạm?
- Học phần tương đương, tín chỉ chuyển đến hoặc học phần song hành có được chấp nhận không?
- Điều kiện được kiểm tra lúc nộp, lúc giữ chỗ hay lúc xác nhận?
- Nếu kết quả tiên quyết bị sửa sau đó, có rà soát lần đăng ký đang học không và ai quyết định?

Các câu trả lời là dữ liệu chính sách, không phải giả định chung của phần mềm.

## 5. Vòng đời: không ép mọi thứ vào một trường trạng thái

Có thể mô tả phần cốt lõi của vòng đời như sau:

| Trạng thái nghiệp vụ | Ý nghĩa | Có chỗ và quyền học? |
|---|---|---|
| Chờ xét | Chưa hoàn tất kiểm tra hoặc phê duyệt | Không, trừ cơ chế giữ chỗ được định nghĩa riêng |
| Đã xác nhận | Được nhận học, có giai đoạn thuộc lớp hiệu lực | Có, theo cấu phần lớp được nhận |
| Đã hủy | Hủy trước/ngay sau xác nhận theo trường hợp được cho phép | Không kể từ thời điểm hủy có hiệu lực |
| Đã rút | Kết thúc theo thủ tục rút học phần | Không kể từ thời điểm rút có hiệu lực |
| Đã hoàn tất đăng ký | Hoạt động học của lần đăng ký đã kết thúc và hồ sơ được chốt | Không còn là chỗ đang chiếm; kết quả xét riêng |

**Danh sách chờ** có thể được quản lý như một hồ sơ riêng liên kết với yêu cầu đăng ký. Nếu nhà trường đặt nó trong cùng hồ sơ, phải bảo đảm “đang chờ” không bị tính thành “đã nhận học”. Chờ một suất không đồng nghĩa có quyền học, được dự thi hoặc được ghi vào danh sách lớp chính thức.

Ngoài trạng thái cốt lõi, cần các chiều độc lập:

- **Kết quả:** chưa có, chưa chốt, đạt, không đạt, rút có ký hiệu học vụ hoặc các mã khác của trường.
- **Tài chính:** chưa phát sinh, đã lập khoản phải thu, đã thu, còn nợ, đang hoàn/đã hoàn.
- **Điều kiện dự thi:** chưa xét, đủ điều kiện, không đủ điều kiện, được ngoại lệ.
- **Xử lý điểm:** bình thường, đang phúc khảo, có quyết định điều chỉnh.

“Đã thanh toán” không có nghĩa đăng ký hợp lệ; “hoàn tất” không có nghĩa đã đạt; “đang phúc khảo” không làm sinh viên trở lại lớp đã học.

Chuyển lớp thường là thay đổi phân lớp bên trong một lần đăng ký, không phải một trạng thái kết thúc. Nếu hệ thống nguồn buộc phải hủy và tạo hồ sơ khác, cần liên kết rõ hai hồ sơ là một nghiệp vụ chuyển lớp và quy định cách loại trùng khi đếm lần học.

### Sơ đồ quyết định nhận học và giữ lịch sử

```mermaid
flowchart TD
    A["Yêu cầu đăng ký hoặc nhận lời mời"] --> B{"Cùng yêu cầu đã xử lý?"}
    B -->|Có| C["Trả kết quả đã chốt, không chiếm thêm chỗ"]
    B -->|Không| D["Xác định chương trình khóa và chính sách cơ sở"]
    D --> E{"Tiên quyết và toàn bộ lịch hợp lệ?"}
    E -->|Không| F["Từ chối có lý do và căn cứ"]
    E -->|Có| G{"Chỗ hợp lệ còn tại lúc chốt?"}
    G -->|Không| H["Xử lý danh sách chờ theo chính sách"]
    H --> I["Có lời mời và phần giữ chỗ còn hạn"]
    I --> A
    G -->|Có| J["Chốt lần đăng ký và giai đoạn lớp cùng chỗ"]
    J --> K{"Phát sinh thay đổi?"}
    K -->|Chuyển lớp đạt điều kiện| L["Đóng giai đoạn cũ, mở giai đoạn mới cùng mã đăng ký"]
    K -->|Hủy hoặc rút hợp lệ| M["Đóng giai đoạn, giữ hồ sơ và căn cứ phí"]
    K -->|Kết thúc học| N["Chốt hoạt động học, giữ kết quả và các lần thi riêng"]
```

Sơ đồ không coi hàng chờ là một giai đoạn lớp. Nhánh giữ chỗ chỉ quay lại xét khi có lời mời hợp lệ; nếu lời mời hết hạn thì giải phóng phần giữ chỗ theo chính sách, không tự tạo lần đăng ký. Chuyển lớp không đạt điều kiện phải giữ nguyên giai đoạn cũ, không đi vào nhánh đóng/mở thành công.

## 6. Ghi lịch sử thuộc lớp theo khoảng hiệu lực

Mỗi giai đoạn thuộc lớp nên trả lời được:

- Thuộc lần đăng ký nào?
- Thuộc lớp học phần hoặc nhóm thành phần nào?
- Bắt đầu và kết thúc hiệu lực lúc nào?
- Vì sao bắt đầu/kết thúc: đăng ký mới, chuyển lớp, rút học phần, trường hủy lớp hay sửa sai?
- Quyết định/yêu cầu nào làm phát sinh thay đổi?
- Ai thực hiện và hệ thống ghi nhận vào lúc nào?

Có thể dùng khoảng **[bắt đầu, kết thúc)**: tính thời điểm bắt đầu, không tính thời điểm kết thúc. Khi chuyển từ A sang B lúc 10:00, giai đoạn A kết thúc lúc 10:00 và B bắt đầu đúng lúc đó. Cách hiểu này tránh việc cùng một thời điểm bị tính là hai lớp chính.

Không áp dụng quy tắc “chỉ một lớp” một cách mù quáng. Một học phần có thể yêu cầu một lớp lý thuyết và một nhóm thực hành cùng hiệu lực. Ràng buộc cần theo **vai trò thành phần**: chẳng hạn tối đa một lớp lý thuyết chính, một nhóm thực hành hợp lệ và đúng tổ hợp cho phép.

### Thời điểm hiệu lực khác thời điểm ghi nhận

Ví dụ quyết định chuyển lớp có hiệu lực ngày 11/09 nhưng chuyên viên nhập ngày 12/09:

- Tra cứu “sinh viên thuộc lớp nào vào ngày 11/09” dùng thời điểm hiệu lực.
- Tra cứu “hệ thống đã biết gì khi in danh sách ngày 11/09” cần thời điểm ghi nhận hoặc phiên bản danh sách đã phát hành.

Không sửa ngày ghi nhận thành ngày hiệu lực để che việc nhập muộn. Với sửa sai có hồi tố, lưu sự kiện sửa, lý do và quyết định, không xóa dấu vết ban đầu.

### Điểm danh khi chuyển lớp

Bản ghi điểm danh cần gắn với buổi học thực tế, lớp tổ chức và sinh viên/lần đăng ký tương ứng. Khi chuyển A sang B:

- Giữ điểm danh những buổi đã học tại A.
- Không tự đổi toàn bộ lịch sử điểm danh thành B.
- Không tự đánh vắng tại B cho các buổi trước khi sinh viên có nghĩa vụ học ở B.
- Việc quy đổi số buổi đã học, nội dung đã hoàn thành và điều kiện dự thi phải theo quy định chuyển lớp.

Nếu điểm danh ghi nhầm lớp hoặc sinh viên tham dự ngoài danh sách, đó là ngoại lệ cần xác minh, không phải lý do tự động hợp thức hóa một lần đăng ký.

## 7. Các nghiệp vụ làm thay đổi lần đăng ký

### 7.1 Đăng ký mới và tranh suất cuối

Chấp nhận đăng ký cần bảo vệ đồng thời điều kiện học vụ, chỗ còn lại và lịch hợp lệ. Hai sinh viên có thể cùng nhìn thấy một chỗ cuối trên giao diện, nhưng chỉ một người được xác nhận.

Kết quả kiểm tra sơ bộ không phải cam kết giữ chỗ. Tại bước chốt, việc xác nhận và tiêu thụ chỗ phải được xử lý như một nghiệp vụ nhất quán; không được tạo hai đăng ký hợp lệ vượt sức chứa chỉ vì hai yêu cầu đến gần nhau.

Các kết quả cần phân biệt:

- Được xác nhận.
- Hết chỗ và được đưa vào danh sách chờ theo lựa chọn/chính sách.
- Hết chỗ nhưng không tham gia danh sách chờ.
- Không đạt điều kiện tiên quyết hoặc có trùng lịch.
- Đã xử lý cùng yêu cầu trước đó.

Nếu có giữ chỗ tạm, phải biết chỗ được giữ tới lúc nào, bởi yêu cầu nào và cách giải phóng. Không để trạng thái chờ thanh toán chiếm chỗ vô thời hạn.

### 7.2 Danh sách chờ và lời mời nhận chỗ

Danh sách chờ cần chính sách xếp thứ tự: theo thời điểm, nhóm ưu tiên hay kết hợp. Không mặc định người đứng đầu luôn được nhận chỗ ngay:

1. Có chỗ được giải phóng.
2. Chọn người theo thứ tự và chính sách.
3. Kiểm tra lại điều kiện tại thời điểm đề nghị/xác nhận.
4. Gửi lời mời hoặc tự chuyển sang xác nhận nếu đã có cơ chế được chấp thuận.
5. Hết hạn thì giải phóng phần giữ chỗ và xử lý người tiếp theo.

Sinh viên có thể đã đăng ký thêm lớp trùng lịch khi còn ở danh sách chờ. Do đó điều kiện đạt lúc vào hàng chờ không bảo đảm còn đạt lúc nhận chỗ.

Nếu tạo hồ sơ đăng ký từ danh sách chờ, lưu liên kết về mục chờ và lời mời đã được chấp nhận. Không tính số lần học từ số lần được mời hoặc số lần đứng chờ.

### 7.3 Đổi lớp học phần

Đổi lớp cùng học phần, cùng kỳ thường giữ nguyên lần đăng ký. Cần kiểm tra sức chứa đích, lịch học, nhóm đi kèm, phạm vi được chuyển và các điều kiện mới phát sinh.

Không giải phóng lớp cũ trước khi biết chắc có thể nhận lớp mới. Nếu chuyển thất bại, sinh viên vẫn phải giữ được chỗ cũ. Khi chuyển thành công, việc kết thúc giai đoạn cũ và mở giai đoạn mới phải đi cùng nhau.

Nếu đổi sang học phần khác, không chỉ thay mã học phần trên hồ sơ cũ. Đó có thể là rút đăng ký cũ và đăng ký mới, kèm quan hệ thay thế nếu có quyết định. Trường hợp đổi mã hành chính cho chính học phần cũ phải được phân biệt với thay đổi nội dung học.

### 7.4 Hủy, rút và trường hủy lớp

Cần giữ rõ chủ thể và căn cứ:

- Sinh viên hủy trong hạn điều chỉnh.
- Sinh viên xin rút sau hạn hủy.
- Nhà trường hủy lớp vì không đủ điều kiện mở.
- Nhà trường thu hồi đăng ký do hồ sơ không hợp lệ.
- Chuyên viên sửa một xác nhận nhập nhầm.

Các trường hợp này có thể cùng làm giảm số người trong lớp nhưng khác cách tính học vụ, hoàn phí và quyền đăng ký thay thế. “Không còn ở lớp” không đủ để quyết định khoản hoàn.

Nếu lớp bị hủy rồi nhà trường chuyển toàn bộ sinh viên sang lớp khác, phải ghi căn cứ điều chuyển, kiểm tra lịch mới và giữ được lịch sử lớp bị hủy. Không tự coi mọi sinh viên đã “rút tự nguyện”.

## 8. Học lại, thi lại, phúc khảo và công nhận tín chỉ

| Tình huống | Có tạo lần đăng ký học phần mới? | Lịch sử cần giữ |
|---|---|---|
| Học lại ở kỳ mới | Thường có, nếu sinh viên được nhận học lại | Liên hệ lần trước; mục đích học lại; chương trình và chính sách lần mới |
| Học cải thiện kết quả | Có nếu được yêu cầu học lại đầy đủ; tùy chính sách | Điểm cũ vẫn giữ, quy tắc chọn kết quả có phiên bản |
| Thi lại trong quyền thi của lần học cũ | Không chỉ vì có thêm lần thi | Lần thi mới thuộc căn cứ học tập đã có |
| Phúc khảo một bài thi | Không | Đơn, bài thi gốc, quyết định và lịch sử điểm trước/sau |
| Công nhận tín chỉ từ kết quả bên ngoài | Không mặc nhiên | Quyết định công nhận, minh chứng, quy đổi, yêu cầu chương trình được đáp ứng |
| Đổi lớp cùng học phần và kỳ | Thường không | Hai giai đoạn thuộc lớp trong cùng lần đăng ký |

Các từ “thường” và “tùy” ở đây yêu cầu nhà phân tích xác minh quy chế của trường, không phải để hệ thống tự chọn cách làm.

### Không ghi đè điểm để chọn kết quả cuối

Một sinh viên có thể có các lần học với kết quả 4,0; 6,5; 5,8. Trường dùng điểm cao nhất, điểm mới nhất hay một quy tắc khác là chính sách riêng. Hệ thống phải giữ cả ba kết quả và giải thích được kết quả nào đang được dùng cho tiến độ, điểm trung bình hoặc xét tốt nghiệp.

Phúc khảo từ 4,8 lên 5,4 tạo một phiên bản kết quả được điều chỉnh cho căn cứ cũ, không tạo thêm lần học hoặc mặc nhiên một lần thi mới. Trạng thái “đang phúc khảo” chưa phải kết quả mới.

### Điều chỉnh quá khứ có thể ảnh hưởng hiện tại

Khi kết quả tiên quyết được công bố muộn hoặc công nhận tín chỉ có hiệu lực hồi tố:

- Tính lại điều kiện khi có yêu cầu đăng ký mới.
- Xác định các hồ sơ đang chịu ảnh hưởng nếu chính sách yêu cầu rà soát.
- Không tự khôi phục một đăng ký từng bị từ chối, không tự đẩy sinh viên vào lớp đã đầy.
- Không xóa một lần học đã diễn ra chỉ vì sau này tín chỉ được công nhận.
- Nếu cần thay đổi hồ sơ hiện hữu, phải có nghiệp vụ và thẩm quyền tương ứng.

Công nhận kết quả bên ngoài phải kiểm tra chống tính trùng tín chỉ với kết quả trong trường, theo yêu cầu chương trình và chính sách của khóa. Có thể cùng tồn tại nhiều căn cứ lịch sử nhưng chỉ một phần được dùng để đáp ứng một yêu cầu.

## 9. Sản phẩm mẫu: đăng ký lại, đổi lớp và rút muộn

### 9.1 Dữ kiện giả định

Cơ sở đào tạo **Trường Minh Sơn**, chương trình **CNTT-K2025 phiên bản 1.0**, áp dụng **chính sách ĐKHP-2026.2** cho khóa K2025. Tất cả thời gian dưới đây dùng UTC+07:00.

- Kỳ trước: HK2-2025, học từ 01/02/2026 đến 31/05/2026.
- Kỳ đang xét: HK1-2026, học từ 01/09/2026 đến 31/12/2026.
- Học phần CTDL210, Cấu trúc dữ liệu, 3 tín chỉ; tiên quyết LT101 đạt từ 5,0.
- Chỉ kết quả chính thức hoặc quyết định công nhận đã có hiệu lực mới được dùng khi xác nhận.
- Lịch các buổi học đang hiệu lực không được giao nhau; phải xét toàn bộ buổi học và nhóm bắt buộc.
- Chuyển lớp cùng học phần/kỳ giữ nguyên lần đăng ký; phải có chỗ đích và lịch hợp lệ.
- Hủy đến hết 14/09/2026 không tính lần học, hoàn toàn bộ học phí học phần.
- Từ 15/09 đến hết 01/10/2026, được rút với ký hiệu W, tính một lần học và chịu 50% học phí học phần.
- Sau 01/10, chỉ xử lý rút theo quyết định ngoại lệ. W không phải điểm không đạt và không mang tín chỉ tích lũy.
- Chính sách danh sách chờ ở ví dụ này gửi lời mời nhận chỗ trong 12 giờ; mục chờ và lời mời chưa tính là một lần học.

Đây chỉ là bộ quy tắc cho tình huống. Các mốc hủy, mức phí, ý nghĩa W và cách tính lần học không được mang sang trường khác mà chưa xác minh.

Sinh viên SV0251 đã có lần đăng ký **DK-01** cho CTDL210 ở HK2-2025, kết quả chính thức 3,8, không đạt và được tính một lần học. Ngày 18/08/2026, sinh viên có quyết định công nhận LT101 đạt 6,0, hợp lệ cho chương trình đang áp dụng.

Trước thời điểm chốt đăng ký ngày 20/08:

- CTDL-A: sức chứa 40, đã xác nhận 39, học thứ Năm 08:00–10:00.
- CTDL-B: còn chỗ khi xét chuyển lớp ngày 11/09, học thứ Sáu 08:00–10:00.
- Không có buổi ngoại lệ hoặc nhóm bắt buộc nào gây xung đột với lịch của SV0251 trong các thao tác thành công ở ví dụ.
- Một sinh viên khác, SV0252, cũng đủ điều kiện và tranh chỗ cuối của CTDL-A.

### 9.2 Chuỗi sự kiện

| Thời điểm | Sự kiện | Tác động cần lưu |
|---|---|---|
| 20/08, 09:00 | SV0251 được xác nhận vào CTDL-A | Tạo DK-02, lần học được tính thứ hai theo chính sách ví dụ; mở giai đoạn A |
| Ngay sau đó | SV0252 chốt cùng chỗ nhưng không còn suất | Không tạo đăng ký đã xác nhận; vào mục chờ WL-02 nếu chọn chờ |
| 20/08, 09:01 | SV0251 gửi lại cùng yêu cầu vì chưa thấy phản hồi | Trả lại DK-02, không tăng sĩ số hay số lần học |
| 03/09 và 10/09 | SV0251 dự học tại CTDL-A | Điểm danh gắn các buổi A và DK-02 |
| 11/09, 10:00 | Chuyển SV0251 từ A sang B thành công | Kết thúc giai đoạn A, mở giai đoạn B; vẫn là DK-02 |
| 11/09, 10:01 | Mời SV0252 nhận chỗ A vừa trống | Lời mời hết hạn 22:01 cùng ngày; chỉ khi chấp nhận và kiểm tra lại đạt mới xác nhận |
| 16/09, 14:00 | SV0251 rút học phần, có hiệu lực ngay | DK-02 chuyển đã rút, đóng giai đoạn B, kết quả W theo chính sách, xử lý 50% học phí |

Lời mời đang hiệu lực cần được quản lý như phần giữ chỗ theo chính sách ví dụ để một người khác không chiếm cùng suất. Tuy nhiên phần giữ chỗ đó chưa phải một sinh viên đã được xác nhận trong danh sách lớp.

Sau khi SV0251 rút:

- DK-01 và điểm 3,8 vẫn còn nguyên.
- DK-02 không bị xóa; kết quả W không thay điểm 3,8 của DK-01.
- Sinh viên có hai lần học được tính theo ĐKHP-2026.2; số lần nhấn/gửi thao tác không được dùng để suy ra số lần học.
- Lịch sử lớp của DK-02 gồm A rồi B, không có hai lần đăng ký.
- Hai buổi điểm danh ở A vẫn là dữ liệu có thật; không chuyển thành điểm danh ở B.
- Nghĩa vụ phí và việc đã hoàn tiền là hai việc khác nhau; chỉ được báo đã hoàn khi nghiệp vụ tài chính xác nhận.

### 9.3 Lịch sử phân lớp có thể tái dựng

| Lần đăng ký | Lớp | Hiệu lực từ | Hiệu lực đến, không bao gồm | Lý do kết thúc |
|---|---|---|---|---|
| DK-02 | CTDL-A | 20/08/2026 09:00 | 11/09/2026 10:00 | Chuyển sang B |
| DK-02 | CTDL-B | 11/09/2026 10:00 | 16/09/2026 14:00 | Rút học phần |

Ngày 10/09, danh sách lịch sử phải cho thấy SV0251 ở A. Ngày 12/09, ở B. Từ 16/09 lúc 14:00, không còn giai đoạn lớp đang hiệu lực. Một báo cáo chỉ nhìn lớp hiện tại sẽ bỏ mất toàn bộ câu chuyện này.

### 9.4 Bộ tiêu chí nghiệm thu đầu-cuối

Bộ tiêu chí dưới đây cùng bảng sự kiện và lịch sử phân lớp là sản phẩm đầu ra cho luồng này. Phạm vi là Minh Sơn, CNTT-K2025 phiên bản 1.0, ĐKHP-2026.2; không dùng như quy chế chung.

| Mã | Given — điều kiện có trước | When — thao tác | Then — kết quả phải quan sát được |
|---|---|---|---|
| AC01 | LT101 được công nhận 6,0 từ 18/08, không xung đột lịch, A còn một chỗ | Chốt yêu cầu của SV0251 lúc 20/08 09:00 trước yêu cầu cạnh tranh | Chỉ tạo DK-02 cho CTDL210/HK1-2026, mở giai đoạn A và tăng số xác nhận A từ 39 lên 40; lưu căn cứ công nhận, chương trình và chính sách |
| AC02 | AC01 đã chốt và cùng yêu cầu được gửi lại | Nhận lại yêu cầu lúc 09:01 | Trả kết quả DK-02 đã chốt; A vẫn 40, không sinh hồ sơ hoặc nghĩa vụ thu trùng |
| AC03 | A đã đủ 40, SV0252 đủ điều kiện và chọn chờ | Xử lý yêu cầu cạnh tranh | Tạo WL-02 theo chính sách hàng chờ, không tạo lần đăng ký đã xác nhận hoặc quyền dự học |
| AC04 | DK-02 ở A, B còn chỗ và toàn bộ lịch phù hợp | Chốt chuyển lớp 11/09 10:00 | A kết thúc và B bắt đầu cùng mốc hiệu lực, giữ DK-02; bảo toàn hai điểm danh tại A; chỉ giải phóng chỗ A khi chuyển đã thành công |
| AC05 | Chỗ A vừa trống, WL-02 được chọn | Gửi lời mời 11/09 10:01 | Giữ riêng một chỗ tới 22:01, không ghi SV0252 vào danh sách đã nhận học; chỉ xác nhận nếu sinh viên chấp nhận trước hạn và điều kiện kiểm tra lại đạt |
| AC06 | DK-02 đang ở B, ngày 16/09 thuộc khoảng rút có W | Chốt rút có hiệu lực lúc 14:00 | Đóng giai đoạn B, trạng thái đã rút, W không tích lũy tín chỉ; DK-01 vẫn 3,8, hai lần học được tính theo tình huống; nghĩa vụ DK-02 còn 50% học phí, không tự đánh dấu đã hoàn tiền |
| AC07 | Lịch sử AC01–AC06 đã được lưu | Tra cứu tại 10/09, 12/09 và 16/09 14:00 | Lần lượt trả A, B, không có lớp hiệu lực; báo cáo vẫn truy được DK-02, các quyết định và nguồn điểm danh |

**Ba điểm phân tích thiết kế:**

1. **Giữ DK-02 xuyên suốt A → B → rút:** cho phép gắn phí, kết quả W và điểm danh với đúng lần học, không tăng số lần học do một lần chuyển lớp.
2. **Chốt điều kiện và chỗ tại cùng nghiệp vụ xác nhận:** kiểm tra sơ bộ không bảo đảm còn suất; AC01–AC03 phân biệt một người thắng chỗ cuối với một mục chờ, tránh sĩ số 41/40.
3. **Tách hiệu lực, kết quả và tài chính:** truy vấn quá khứ dùng các giai đoạn lớp; W và nghĩa vụ 50% không có nghĩa đã hoàn tiền. Nhờ đó báo cáo học vụ và tài chính không phải suy đoán từ cùng một trường trạng thái.

**Nhánh ngoại lệ kiểm chứng riêng:** Giữ mọi dữ kiện trước AC04 nhưng B đã hết chỗ ngay lúc chốt chuyển. Kết quả phải là từ chối chuyển có lý do; DK-02 vẫn ở A, không đóng giai đoạn A, không mời WL-02 dựa trên một chỗ chưa thật sự trống. Trong nhánh độc lập khác, nếu SV0252 nhận lời khi lịch đã xung đột A, không được xác nhận chỉ vì đã được mời; ghi lý do và xử lý phần giữ chỗ/mục chờ theo chính sách. Hai nhánh này không cộng vào kết quả luồng thành công AC01–AC07.

## 10. Mô hình thông tin nghiệp vụ tối thiểu

Không cần bắt đầu bằng cấu trúc bảng vật lý. Trước hết phải làm rõ các hồ sơ và quan hệ:

```mermaid
flowchart LR
    SV["Sinh viên và quá trình theo học"] --> DK["Lần đăng ký học phần"]
    DK --> HP["Học phần và kỳ học"]
    DK --> CP["Chương trình áp dụng và phiên bản chính sách"]
    DK --> QD["Quyết định điều kiện hoặc ngoại lệ"]
    DK --> GD["Các giai đoạn thuộc lớp"]
    GD --> LOP["Lớp học phần và nhóm thành phần"]
    DK --> THI["Các lần thi và căn cứ đánh giá"]
    DK --> KQ["Kết quả học phần có lịch sử điều chỉnh"]
    DK --> TC["Liên kết nghĩa vụ tài chính"]
    YC["Yêu cầu đăng ký"] --> XL["Kết quả xử lý và lý do từ chối"]
    YC --> CHO["Mục chờ và lời mời nhận chỗ nếu có"]
    YC -->|Khi được xác nhận| DK
    CN["Quyết định công nhận tín chỉ"] --> CT["Yêu cầu chương trình được đáp ứng"]
    CN -->|Căn cứ dùng xét điều kiện| QD
```

Với mỗi thay đổi quan trọng, lưu mã sự kiện, đối tượng bị tác động, loại thao tác, thời điểm hiệu lực, thời điểm ghi nhận, người/nguồn thực hiện, lý do và tham chiếu quyết định.

Không đưa mọi dữ liệu nhạy cảm vào nhật ký. Chỉ ghi thông tin cần giải trình; quyền xem lịch sử học tập, tài chính và minh chứng công nhận phải theo vai trò được nhà trường cho phép.

### Các ràng buộc cần kiểm chứng bằng ví dụ

- Một yêu cầu đã được chốt không làm tăng số lần xác nhận khi gửi lại.
- Không vượt sức chứa hoặc hạn mức chỗ dành riêng theo chính sách tại lúc chốt.
- Không có hai giai đoạn lớp chính chồng nhau cho cùng lần đăng ký, trừ cấu trúc thành phần cho phép.
- Khi rút có hiệu lực, các phân lớp tương ứng kết thúc đúng mốc; lịch sử trước đó không mất.
- Không sửa mã sinh viên, học phần hoặc kỳ của hồ sơ đã học để tái sử dụng cho lần khác.
- Mọi kết quả/phí có thể truy về lần đăng ký hoặc quyết định công nhận thích hợp.
- Điều chỉnh hồi tố không làm biến mất căn cứ đã dùng trong quyết định trước.

## 11. Truy vấn và báo cáo phải gọi đúng tên

| Câu hỏi | Cách lấy đúng | Lỗi thường gặp |
|---|---|---|
| Hiện có bao nhiêu người trong lớp? | Giai đoạn thuộc lớp đang hiệu lực, đúng thành phần và phạm vi chỗ | Đếm cả mục chờ, người đã rút hoặc trùng nhóm |
| Ai thuộc lớp ngày 10/09? | Khoảng hiệu lực bao phủ thời điểm cần hỏi | Dùng danh sách lớp hiện tại |
| Sinh viên học CTDL210 mấy lần? | Hồ sơ đăng ký cộng quy tắc đếm đúng phiên bản | Đếm số lớp từng đi qua hoặc số lần thi |
| Sinh viên đã dự bao nhiêu buổi? | Buổi thực tế và điểm danh, xử lý chuyển lớp theo quy định | Suy ra từ số ngày thuộc lớp |
| Bao nhiêu sinh viên được nhận học trong kỳ? | Đếm người học duy nhất theo phạm vi trạng thái và mốc báo cáo | Cộng sĩ số các lớp rồi gọi là số sinh viên |
| Đã tích lũy bao nhiêu tín chỉ? | Kết quả được công nhận cho chương trình, loại trùng | Cộng tín chỉ mọi lần đăng ký, kể cả học lại/rút |
| Phải hoàn bao nhiêu tiền? | Căn cứ rút/hủy, biểu phí và chính sách tài chính áp dụng | Đồng nhất bỏ lớp với hoàn 100% |

Báo cáo nên ghi rõ ngày chốt, phạm vi cơ sở/chương trình, trạng thái được tính và cách xử lý điều chỉnh nhập muộn. “Số đăng ký” mà không nêu là yêu cầu, hồ sơ hay số người sẽ dễ gây tranh cãi.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Dùng sinh viên + lớp làm danh tính lần học; chuyển A sang B tạo lần học thứ ba | Gộp phân lớp vào đăng ký, làm sai giới hạn học lại và phí | Giữ DK-02, đóng giai đoạn A và mở B; đếm lần học từ hồ sơ cùng quy tắc ĐKHP-2026.2 |
| Dùng danh sách B hiện tại để trả lời ai ở lớp ngày 10/09 | Bỏ khoảng hiệu lực nên mất bằng chứng và sai chuyên cần | Tra khoảng bao phủ mốc hỏi; trả A tại 10/09, giữ hai điểm danh gốc tại A |
| Hai người cùng thấy một chỗ thì đều được xác nhận | Coi kết quả sơ bộ là giữ chỗ, khiến vượt sức chứa | Chốt xác nhận cùng việc tiêu thụ suất; một người được nhận, người còn lại có kết quả hết chỗ hoặc mục chờ hợp lệ |
| Người có WL-02/lời mời được tính vào số lần học và danh sách chính thức | Không tách chờ, giữ chỗ và nhận học; gây số liệu ảo, cấp quyền sai | Theo dõi lời mời còn hạn riêng; chỉ mở giai đoạn lớp sau chấp nhận và kiểm tra lại điều kiện đạt |
| Thi lại hoặc phúc khảo tạo một lần đăng ký mới | Nhầm căn cứ đánh giá với lần học, làm sai lịch sử học lại | Thi lại trong quyền cũ gắn lần thi với lần đăng ký cũ; phúc khảo lưu phiên bản kết quả và quyết định, không tạo lần học |
| Áp chương trình mới nhất hoặc cộng tín chỉ công nhận với mọi lần học cũ | Mất căn cứ của khóa và tính trùng tiến độ | Lưu phiên bản chương trình/chính sách đã dùng, ánh xạ quyết định công nhận vào yêu cầu chương trình, loại trùng khi tổng hợp và giữ các căn cứ lịch sử |

## Bài thực hành

Các bài dưới đây là **bốn ca độc lập** tại Minh Sơn, dùng CNTT-K2025 phiên bản 1.0 và ĐKHP-2026.2 ở mục 9, trừ dữ kiện bổ sung được nêu rõ. Không nối sự kiện giữa các bài và không cộng kết quả của chúng vào ví dụ chính.

### Bài 1 — Phân loại và đếm đúng

Đầu vào: SV-A có DK-A1 CTDL210 kỳ trước, không đạt và được tính một lần học. Kỳ này SV-A được xác nhận DK-A2 ở lớp A, gửi lại đúng yêu cầu ấy một lần rồi chuyển thành công sang B. DK-A2 đang hiệu lực; một lần thi bổ sung được phép thuộc DK-A1, không phát sinh học lại mới.

Yêu cầu đầu ra: bảng bốn dòng gồm số hồ sơ đăng ký, số lần học được tính, số giai đoạn lớp **của DK-A2**, số lần thi bổ sung nêu trong đề; kèm đối tượng nhận liên kết của lần thi và lý do không đếm thao tác gửi lại.

### Bài 2 — Chuyển lớp thất bại ở bước chốt

Đầu vào: DK-B1 đang hiệu lực tại A. Kiểm tra sơ bộ thấy B còn một chỗ và lịch phù hợp; đến lúc chốt 11/09/2026 10:00, một đăng ký khác đã chiếm chỗ cuối B. Không có quyền vượt sức chứa và chưa có quyết định ngoại lệ.

Yêu cầu đầu ra: một dòng kết quả xử lý yêu cầu chuyển, danh sách thay đổi được phép/không được phép trên giai đoạn A/B và chỗ A; viết một tiêu chí Given–When–Then chứng minh sinh viên không bị mất chỗ cũ. Không giả định chuyển đã thành công.

### Bài 3 — Lời mời, trùng lịch và tín chỉ tiên quyết

Đầu vào: SV-C đang ở WL-C, được mời nhận một chỗ A ngày 11/09/2026 10:01, hết hạn 22:01. LT101 đã được công nhận 6,0 có hiệu lực trước lời mời. Khi SV-C chấp nhận lúc 15:00, lịch đã có lớp X thứ Năm 09:00–11:00, trong khi A học 08:00–10:00 cùng ngày. Giả định bổ sung của ca: từ chối vì xung đột khi nhận lời sẽ đóng lời mời, giải phóng giữ chỗ và giữ mục chờ ở trạng thái chờ xử lý lại, không tự mời người tiếp theo trong thao tác này.

Yêu cầu đầu ra: bảng kiểm tiên quyết, thời hạn, trùng lịch; quyết định xác nhận hay từ chối; các đối tượng phải cập nhật và hai khẳng định về số lần học/quyền học. Nêu vì sao công nhận tiên quyết không đủ để được nhận vào A.

### Bài 4 — Tái dựng lịch sử và không tính trùng

Đầu vào: DK-D1 ở kỳ trước có điểm 3,8; DK-D2 trong kỳ HK1-2026 có giai đoạn A từ 20/08 09:00 đến 11/09 10:00 và B từ 11/09 10:00 đến 16/09 14:00, sau đó rút W; cả hai được tính lần học theo chính sách ví dụ. Chuyển A → B được nhập ngày 12/09, quyết định có hiệu lực 11/09 10:00; chưa có bản danh sách phát hành tại ngày 11/09 trong đầu vào. Ngày 01/10 có quyết định phúc khảo hợp lệ điều chỉnh DK-D1 lên 5,2 và quyết định công nhận bên ngoài cho cùng yêu cầu CTDL210 3 tín chỉ. Giả định bổ sung của ca: cả hai căn cứ đều đạt, yêu cầu này chỉ được tính 3 tín chỉ một lần và ưu tiên kết quả nội bộ; quyết định công nhận vẫn được giữ làm minh chứng, không tạo lớp giả.

Yêu cầu đầu ra: bảng trả lời lớp có hiệu lực tại 11/09 09:59, 11/09 10:00, 16/09 14:00; tách câu hỏi “hệ thống đã biết gì ngày 11/09” với câu hỏi hiệu lực; kết luận số hồ sơ đăng ký, số lần học và tín chỉ đáp ứng yêu cầu sau 01/10. Liệt kê hồ sơ phải giữ và có/không được tự tạo lần thi hoặc lớp mới.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.**

| Đại lượng | Kết quả và căn cứ |
|---|---|
| Hồ sơ đăng ký | 2: DK-A1 và DK-A2; gửi lại cùng yêu cầu trả kết quả cũ |
| Lần học được tính | 2 theo dữ kiện đã cho; chuyển lớp không là học lại |
| Giai đoạn lớp của DK-A2 | 2: A rồi B; chỉ B đang hiệu lực |
| Lần thi bổ sung trong đề | 1, liên kết DK-A1 vì quyền thi thuộc lần học đó; không suy ra tổng số lần thi cả lịch sử khi đề chưa cung cấp |

Giữ mã yêu cầu và kết quả xử lý để việc gửi lại không tạo hồ sơ, trừ chỗ hoặc thu trùng. Không dùng số thao tác hay số giai đoạn lớp làm số lần học.

**Bài 2.** Trả “không chuyển được: B hết chỗ tại lúc chốt”. Giữ DK-B1 và giai đoạn A đang hiệu lực, không mở B, không giải phóng chỗ A; chỉ lưu kết quả từ chối của yêu cầu và căn cứ kiểm tra. Tiêu chí: **Given** DK-B1 ở A và B đã đầy khi chốt, **When** yêu cầu chuyển được xử lý, **Then** sinh viên vẫn thuộc A, số chỗ A không đổi và không có giai đoạn B. Kiểm tra sơ bộ không bảo đảm có suất khi xác nhận.

**Bài 3.**

| Kiểm tra | Kết quả |
|---|---|
| Tiên quyết LT101 | Đạt: quyết định 6,0 đã hiệu lực, đủ ngưỡng 5,0 |
| Thời hạn | Còn hạn: 15:00 trước 22:01 |
| Lịch | Không đạt: A và X giao nhau 09:00–10:00 |

Từ chối xác nhận do trùng lịch dù tiên quyết và thời hạn đạt. Lưu quyết định kiểm tra; đóng lời mời, giải phóng giữ chỗ và giữ WL-C để xử lý lại đúng giả định bổ sung. Không tạo lần đăng ký đã xác nhận hoặc giai đoạn A. SV-C chưa tăng số lần học từ lời mời này và không có quyền học A; quyết định công nhận LT101 không thay thế kiểm tra lịch của CTDL210.

**Bài 4.**

| Thời điểm hiệu lực được hỏi | Lớp của DK-D2 |
|---|---|
| 11/09 09:59 | A |
| 11/09 10:00 | B; mốc kết thúc A không được tính vào A |
| 16/09 14:00 | Không còn lớp hiệu lực vì B đã kết thúc |

“Hệ thống đã biết gì ngày 11/09” phải xét thời điểm ghi nhận hoặc bản danh sách đã phát hành; không lấy lịch sử hiệu lực sau nhập ngày 12/09 làm bằng chứng hệ thống đã biết chuyển lớp ngày 11/09. Đề chưa cho nhật ký/bản phát hành đầy đủ nên không khẳng định nội dung một danh sách cụ thể ngày đó.

Sau 01/10 vẫn có 2 hồ sơ đăng ký và 2 lần học được tính; yêu cầu CTDL210 được đáp ứng **3 tín chỉ**, không phải 6 hoặc 9. Dùng kết quả nội bộ DK-D1 5,2 theo quy tắc ưu tiên của ca, không cộng trùng công nhận bên ngoài; DK-D2 W không tích lũy tín chỉ. Giữ DK-D1, kết quả 3,8 trước điều chỉnh và phiên bản 5,2 cùng quyết định phúc khảo, DK-D2/W, hai giai đoạn A/B, thời điểm ghi nhận và quyết định công nhận. Không tự tạo lần thi, lần đăng ký hoặc lớp mới: điều chỉnh kết quả và công nhận tín chỉ không chứng minh có lần học/dự thi mới.

</details>

## Câu hỏi tự kiểm tra

Dùng dữ kiện Trường Minh Sơn ở mục 9, không thay quy định bằng kinh nghiệm từ trường khác.

1. SV0251 chuyển A sang B rồi rút. Có bao nhiêu lần đăng ký CTDL210 trong toàn bộ tình huống, bao nhiêu giai đoạn lớp được mô tả cho kỳ HK1-2026?
2. SV0251 nhấn gửi lại yêu cầu thành công ban đầu. Cần trả về gì để không tạo hồ sơ và khoản thu trùng?
3. Khi lời mời WL-02 được gửi, SV0252 có được coi là đã học CTDL210 một lần không?
4. Danh sách lớp ở thời điểm 10/09 phải xếp SV0251 ở đâu? Điểm danh hai buổi đầu có được đổi sang B không?
5. Nếu lúc chấp nhận lời mời SV0252 đã có một lớp khác trùng lịch A, có thể xác nhận chỉ vì lúc vào danh sách chờ không trùng không?
6. Một năm sau, DK-01 được phúc khảo và điều chỉnh chính thức từ 3,8 lên 5,2. Có tạo lần đăng ký thứ ba hoặc xóa DK-02 không?
7. Trong một ca độc lập, sinh viên được công nhận CTDL210 từ trường khác, không từng học tại Minh Sơn. Có nên tạo lịch sử lớp giả để bảng tiến độ hiển thị đủ tín chỉ không?
8. Trong một ca độc lập, SV0251 rút thành công vào 10/09 thay vì 16/09. Số lần học được tính và nghĩa vụ học phí của DK-02 có giống tình huống chính không?

<details>
<summary>Đáp án gợi ý cho 8 câu hỏi tự kiểm tra</summary>

1. Hai hồ sơ: DK-01 và DK-02; riêng DK-02 có hai giai đoạn lớp A, B. Chuyển lớp không tạo lần học thứ ba.
2. Trả lại kết quả và mã DK-02 của cùng yêu cầu đã xử lý; không chiếm thêm chỗ, không phát sinh nghĩa vụ trùng.
3. Chưa. Đang được mời nhận chỗ, chưa là đăng ký được xác nhận. Phần giữ chỗ nếu có cần được quản lý riêng.
4. Ở A. Giữ điểm danh tại A; cách cộng điều kiện chuyên cần sau chuyển lớp cần quy định, không sửa nguồn buổi học.
5. Không. Chính sách yêu cầu kiểm tra lại lúc xác nhận; phải có cách từ chối, giữ hoặc xử lý mục chờ theo quy tắc đã định.
6. Không cho cả hai việc. Lưu quyết định điều chỉnh cho DK-01; rà soát các ảnh hưởng theo quy định, không bịa thêm lần học hoặc xóa lịch sử DK-02.
7. Không. Lưu quyết định công nhận và ánh xạ vào yêu cầu chương trình. Đủ tín chỉ không chứng minh đã thuộc một lớp tại trường.
8. Không giống. Theo đúng chính sách giả định, rút/hủy trong hạn này không tính DK-02 là một lần học và hoàn toàn bộ phí; hồ sơ lịch sử DK-02 vẫn phải được giữ. Không cộng ca độc lập này với tình huống rút 16/09.

</details>

## Checklist nghiệm thu

- [ ] Mỗi lần đăng ký có mã ổn định; gửi lại cùng yêu cầu trả đúng kết quả cũ mà không tăng sĩ số hoặc nghĩa vụ phí.
- [ ] Hồ sơ giải thích được cơ sở đào tạo, chương trình của khóa, phiên bản chính sách và căn cứ tiên quyết tại lúc xác nhận.
- [ ] Ca tranh suất cuối chỉ có một xác nhận; chỗ đang giữ theo lời mời không bị bán/nhận trùng.
- [ ] Mục chờ và lời mời không tự tạo lần học hoặc quyền dự học; có xử lý hết hạn và kiểm tra lại toàn bộ điều kiện khi nhận lời.
- [ ] Chuyển lớp thành công đóng/mở giai đoạn cùng mốc; chuyển thất bại giữ chỗ cũ và không tạo giai đoạn lớp đích.
- [ ] Các khoảng hiệu lực không chồng lớp cùng vai trò; các nhóm lý thuyết/thực hành bắt buộc được xét đúng tổ hợp.
- [ ] Truy vấn lịch sử trả đúng lớp trước, tại và sau mốc chuyển/rút; phân biệt hiệu lực với thời điểm ghi nhận khi nhập muộn.
- [ ] Điểm danh trước chuyển lớp giữ đúng buổi/lớp nguồn; không tự tạo vắng ở lớp đích trước khi có nghĩa vụ tham gia.
- [ ] Số hồ sơ, số lần học và số lần thi có định nghĩa riêng; thi lại/phúc khảo không mặc nhiên tăng lần đăng ký.
- [ ] Hủy/rút giữ nguyên lịch sử, áp đúng mốc của chính sách; nghĩa vụ/đề nghị hoàn phí không bị báo thành đã hoàn.
- [ ] Công nhận tín chỉ lưu quyết định và ánh xạ chương trình, không tạo lớp giả hoặc cộng trùng với kết quả học lại/nội bộ.
- [ ] Nhật ký giữ căn cứ sửa sai/phúc khảo, không ghi dữ liệu nhạy cảm quá mức; quyền xem lịch sử học tập, tài chính và minh chứng được kiểm tra theo vai trò.

## Tổng kết: điểm chốt khi phân tích nghiệp vụ

Một thiết kế đúng không chỉ trả lời “sinh viên đang ở lớp nào”, mà còn giải thích được:

- Đây là học phần nào, lần đăng ký nào, kỳ nào và có những lần thi nào?
- Sinh viên đã chuyển qua những lớp nào, vào thời điểm nào?
- Căn cứ chương trình của khóa và phiên bản chính sách nào đã cho phép hoặc từ chối thao tác?
- Chờ suất, giữ chỗ, xác nhận và thực tế dự học khác nhau ra sao?
- Sau hủy, rút, học lại, phúc khảo hoặc công nhận tín chỉ, thông tin nào được điều chỉnh và lịch sử nào phải giữ nguyên?

Nguyên tắc xuyên suốt: **lưu danh tính ổn định của lần đăng ký, lịch sử lớp theo thời gian và căn cứ học vụ có phiên bản; không dùng một dòng trạng thái hiện tại để thay thế toàn bộ quá trình học tập.**

## Tài liệu tham khảo

Các nguồn dưới đây dùng để tra cứu khái niệm và đối chiếu thiết kế, không thay thế quy chế của cơ sở đào tạo. Khi áp dụng thực tế phải kiểm tra văn bản còn hiệu lực, quy định nội bộ và phạm vi áp dụng cho khóa; các mốc và mức phí Minh Sơn là giả định riêng của bài.

1. **Bộ Giáo dục và Đào tạo — Thông tư 08/2021/TT-BGDĐT, Quy chế đào tạo trình độ đại học.** Tra các nội dung tổ chức đăng ký học tập, đánh giá kết quả, học lại và công nhận kết quả/chuyển đổi tín chỉ để xác định những điểm cần cụ thể hóa trong quy chế trường. Tra tên, số văn bản và các văn bản sửa đổi tại cổng chính thức: [moet.gov.vn](https://moet.gov.vn/).
2. **1EdTech — OneRoster, đặc tả chính thức.** Tra mô hình Course, AcademicSession, Class và Enrollment khi trao đổi dữ liệu phân lớp; phân biệt đối tượng lớp/ghi danh với lịch sử lần học nội bộ. Không suy ra OneRoster tự quy định cách đếm học lại hay mức hoàn phí. Nguồn: [1EdTech](https://www.1edtech.org/).
3. **European Commission — ECTS Users’ Guide 2015.** Tra tích lũy, chuyển đổi và công nhận tín chỉ gắn với kết quả học tập; đối chiếu vì sao tín chỉ được công nhận không đồng nghĩa sinh viên từng thuộc một lớp tại trường tiếp nhận. Nguồn chính thức: [European Education Area](https://education.ec.europa.eu/).
