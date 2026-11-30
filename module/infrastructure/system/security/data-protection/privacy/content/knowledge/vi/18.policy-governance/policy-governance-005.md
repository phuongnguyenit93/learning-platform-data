# Quy trình ngoại lệ

Một nền tảng học tập có tiêu chuẩn nội bộ: **không sao chép dữ liệu người học thật sang môi trường kiểm thử**. Trước một đợt phát hành, nhóm kỹ thuật phát hiện lỗi chỉ xuất hiện với một cấu trúc dữ liệu hiếm. Họ đề xuất sao chép cơ sở dữ liệu production sang môi trường staging trong hai tuần để tìm lỗi, rồi xóa sau. Người phụ trách dự án nói: “Chỉ cần xin ngoại lệ chính sách từ compliance là được.”

Nhưng **ai có quyền chấp thuận**, dữ liệu có thực sự cần sao chép toàn bộ không, làm sao bảo vệ dữ liệu của người học, điều kiện pháp lý có cho phép xử lý đó không, ai kiểm tra việc xóa sau hai tuần, và chuyện gì xảy ra nếu chưa sửa xong lỗi khi ngoại lệ hết hạn?

Đó là những câu hỏi của **quy trình ngoại lệ** (*policy exception management*). Quy trình này giúp tổ chức quản lý tình huống một kiểm soát hoặc tiêu chuẩn nội bộ **chưa thể được đáp ứng theo cách thông thường**, mà không biến sự linh hoạt thành lỗ hổng cho việc bỏ qua nghĩa vụ bảo vệ quyền riêng tư.

Bài học thuộc chương **Quản trị chính sách** trong module **SECURITY_DATA_PROTECTION_PRIVACY**. Trong bối cảnh bảo vệ dữ liệu cá nhân xuyên suốt vòng đời — từ giới hạn mục đích, giảm thu thập, minh bạch, căn cứ xử lý và quyền của chủ thể, đến *Privacy by Design*, chia sẻ, lưu giữ, xóa và đánh giá tác động — ngoại lệ phải được **giới hạn, giải trình, kiểm soát, theo dõi và kết thúc**.

> **Lưu ý pháp lý:** Ngoại lệ đối với **chính sách nội bộ** không tự tạo ra căn cứ xử lý dữ liệu cá nhân, không miễn thực hiện quyền của chủ thể dữ liệu và không cho phép vi phạm các nghĩa vụ bắt buộc. Khi pháp luật hoặc hợp đồng có cơ chế ngoại lệ riêng, phải xem xét **đúng điều kiện, thẩm quyền, phạm vi và thủ tục áp dụng**. Các thời hạn, điểm rủi ro và biểu mẫu trong bài chỉ là ví dụ quản trị, không phải ngưỡng hay quy tắc pháp lý chung.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **ngoại lệ chính sách** là gì, vì sao phải quản trị và trường hợp nào không thể xử lý bằng một chữ ký chấp thuận.
2. Phân biệt ngoại lệ chính sách, **ngoại lệ pháp luật**, **ngoại lệ áp dụng quyền chủ thể**, **legal hold**, **rủi ro được chấp nhận**, **sai lệch đang khắc phục** và **sự cố**.
3. Xác định điều kiện để một yêu cầu ngoại lệ được xem xét: nhu cầu thực, phạm vi nhỏ nhất, thời hạn, phương án thay thế và đánh giá tác động.
4. Thiết kế quy trình từ phát hiện nhu cầu đến đề nghị, thẩm định, phê duyệt/từ chối, triển khai kiểm soát bù đắp, giám sát và đóng ngoại lệ.
5. Phân định nhiệm vụ của chủ sản phẩm, chủ dữ liệu, kỹ thuật, bảo mật, privacy/legal, compliance và người có thẩm quyền quyết định.
6. Lập **sổ đăng ký ngoại lệ** với điều kiện, chủ sở hữu, bằng chứng, thời hạn hết hiệu lực và lịch đánh giá lại.
7. Quản lý ngoại lệ khẩn cấp, ngoại lệ với nhà cung cấp, ngoại lệ về log, kiểm thử, thời hạn lưu giữ và thực hiện quyền theo đúng giới hạn áp dụng.
8. Đánh giá tình huống nền tảng học tập muốn dùng dữ liệu thật trong staging và thiết kế phương án ít rủi ro hơn.

## 2. Ngoại lệ chính sách là gì?

### 2.1. Định nghĩa làm việc

**Ngoại lệ chính sách** là quyết định **có thẩm quyền, có phạm vi và thời hạn**, cho phép một hoạt động cụ thể tạm thời không đáp ứng **một yêu cầu nội bộ được xác định**, với các điều kiện bảo vệ hoặc biện pháp thay thế thích hợp, khi việc đó không trái các nghĩa vụ bắt buộc.

Ví dụ:

- Một quy định nội bộ yêu cầu hoàn thành đánh giá định kỳ nhà cung cấp trước một mốc cụ thể; một nhà cung cấp đang chuyển đổi hệ thống kiểm toán và cần phương án kiểm tra bổ sung trong thời gian ngắn.
- Một tiêu chuẩn nội bộ yêu cầu lưu log ở một định dạng thống nhất, nhưng hệ thống cũ chưa hỗ trợ; cần giải pháp ghi log tối thiểu khác và lịch khắc phục.
- Chính sách thử nghiệm ưu tiên dữ liệu giả; một lỗi phức tạp cần đánh giá khả năng dùng bộ dữ liệu thực đã được **giảm nhận diện và giới hạn chặt chẽ**, sau khi xác định căn cứ và điều kiện xử lý.
- Chính sách nội bộ yêu cầu hệ thống quản lý thời hạn giữ dữ liệu bằng TTL tự động; một nguồn cũ tạm thời dùng tác vụ có giám sát và bằng chứng cho đến khi nâng cấp.

Các ví dụ chỉ mô tả **tình huống có thể được đưa ra để xem xét**, không mặc nhiên được phê duyệt.

### 2.2. Một quyết định ngoại lệ phải trả lời sáu câu hỏi

1. **Ngoại lệ đối với quy định nào?** Ghi mã và phiên bản policy/control.
2. **Vì sao cần?** Có bằng chứng về giới hạn kỹ thuật/nghiệp vụ hoặc tình huống khẩn cấp nào?
3. **Được phép lệch tới đâu?** Phạm vi hệ thống, dữ liệu, chủ thể, mục đích, người nhận và thao tác.
4. **Trong bao lâu?** Ngày bắt đầu, mốc hết hiệu lực, điều kiện phải kết thúc sớm.
5. **Bảo vệ bằng cách nào?** Kiểm soát bù đắp, đánh giá rủi ro, kiểm chứng.
6. **Ai chịu trách nhiệm?** Người đề nghị, người thực thi, người phê duyệt và người giám sát.

Thiếu một trong các yếu tố này, quyết định rất dễ biến thành một lời cho phép không giới hạn.

### 2.3. Mục đích chính không phải “giúp dự án được thông qua”

Quy trình ngoại lệ là một **cơ chế quản trị có trách nhiệm**. Kết quả hợp lệ có thể là:

- Chấp thuận trong phạm vi hẹp với điều kiện có thể kiểm chứng.
- Yêu cầu thay thế bằng cách ít dữ liệu hoặc ít rủi ro hơn.
- Hoãn đến khi có kiểm soát bắt buộc.
- Từ chối vì thiếu căn cứ, không thể kiểm soát rủi ro hoặc xung đột với nghĩa vụ bắt buộc.
- Chuyển sang quy trình pháp lý, xử lý quyền hoặc ứng phó sự cố **khác với quy trình ngoại lệ nội bộ**.

**Chấp thuận ngoại lệ là một khả năng, không phải kết quả mặc định.**

## 3. Thứ bậc nghĩa vụ: ngoại lệ nào có thể được xem xét?

Trước khi điền biểu mẫu, cần xác định **nguồn của yêu cầu**.

| Nguồn yêu cầu | Ví dụ | Ý nghĩa đối với ngoại lệ |
| --- | --- | --- |
| **Pháp luật bắt buộc** | Điều kiện xử lý dữ liệu, quyền hoặc nghĩa vụ thông báo theo luật áp dụng. | Không được bỏ qua chỉ bằng phê duyệt nội bộ; nếu luật có ngoại lệ, phải đáp ứng chính ngoại lệ pháp lý đó. |
| **Nghĩa vụ hợp đồng** | Thỏa thuận với khách hàng về không dùng dữ liệu cho mục đích khác, hạn lưu, vị trí xử lý. | Không tự miễn bằng chữ ký nội bộ; xem điều khoản, quyền sửa đổi và thẩm quyền của các bên. |
| **Chính sách cấp tổ chức** | Quy tắc chung về minimization, kiểm thử, chia sẻ và lưu giữ. | Có thể xem xét theo cơ chế ngoại lệ được chính sách cho phép, nếu phù hợp nghĩa vụ cao hơn. |
| **Tiêu chuẩn/kiểm soát nội bộ** | Yêu cầu schema allowlist, review vendor, tự động xóa, giới hạn export. | Có thể cần ngoại lệ có thời hạn và kiểm soát bù đắp nếu không trái nghĩa vụ. |
| **Quy trình vận hành** | Cách nộp hồ sơ, họp xét duyệt, định dạng bằng chứng. | Có thể sửa quy trình hoặc cho phép phương án tương đương theo thẩm quyền. |
| **Tài liệu hướng dẫn** | Mẫu checklist, ví dụ cấu hình, khuyến nghị thực thi. | Không phải mọi khác biệt đều là ngoại lệ; cần xem văn bản có tính bắt buộc không. |

### 3.1. Không thể dùng waiver nội bộ để vượt qua luật

Ví dụ công ty có thể có chính sách “mọi dự án AI phải qua privacy review trước khi chuyển dữ liệu”. Nếu nhóm dự án muốn bỏ review, một “ngoại lệ chính sách” **không làm phát sinh căn cứ hợp pháp cho việc gửi dữ liệu sang nhà cung cấp AI**. Mục đích, vai trò, điều kiện chia sẻ, thông báo và những nghĩa vụ khác vẫn cần được đánh giá.

Một ngoại lệ nội bộ **không thay thế hợp đồng, thông báo, lựa chọn của người dùng, quyết định xử lý quyền hoặc đánh giá tác động bắt buộc**.

### 3.2. Không nhầm với ngoại lệ của quyền chủ thể dữ liệu

Pháp luật có thể xác định những điều kiện cho phép một tổ chức **không đáp ứng toàn bộ một yêu cầu xóa/truy cập/phản đối** trong trường hợp cụ thể. Đó là **đánh giá quyền và ngoại lệ theo luật**, không phải xin “policy exception” để đóng ticket.

Ví dụ: một yêu cầu xóa có thể liên quan đến một phần chứng cứ phải giữ hợp pháp. Phải xác định **phần dữ liệu, căn cứ, quyền và thời hạn** được giữ; không cho phép giữ toàn bộ tài khoản vô hạn chỉ vì người quản lý chấp thuận một ngoại lệ nội bộ.

### 3.3. Không nhầm với legal hold

**Legal hold** là cơ chế bảo quản thông tin cho một mục đích có căn cứ theo quy định hoặc tranh chấp liên quan. Nó có thể thay đổi cách xóa/lưu dữ liệu trong phạm vi hẹp, nhưng phải có **căn cứ, người quyết định, phạm vi, phân quyền, điều kiện kết thúc và rà soát lại**.

Không dùng từ “legal hold” như một nhãn chung để giữ mọi log và dữ liệu sự kiện không thời hạn. Một legal hold có căn cứ cũng **không cho phép dùng dữ liệu cho marketing hoặc mô hình AI chỉ vì nó đang được giữ**.

### 3.4. Không nhầm với sự cố hoặc vi phạm đã xảy ra

Nếu production data đã bị sao chép trái quy trình sang một công cụ chưa được phê duyệt, không thể chỉ tạo ngoại lệ **có hiệu lực hồi tố** để coi mọi thứ hợp lệ. Cần ghi nhận sai lệch/sự cố theo thủ tục phù hợp, xác định dữ liệu đã đi đâu, nghĩa vụ có thể phát sinh, biện pháp ngăn/khắc phục và bằng chứng.

Việc đề nghị ngoại lệ cho **hoạt động tiếp theo** là câu hỏi khác; hồ sơ không được tẩy xóa lịch sử đã xảy ra.

## 4. Nhận diện loại ngoại lệ và độ nhạy cảm

Có nhiều dạng yêu cầu không phù hợp để dùng cùng một mức phê duyệt hoặc cùng kiểm soát bù đắp.

| Nhóm | Tình huống minh họa | Điểm cần đánh giá |
| --- | --- | --- |
| **Kỹ thuật/vận hành** | Hệ thống cũ chưa có TTL, phải dùng job được giám sát. | Thời hạn dữ liệu, kiểm chứng xóa, lỗi retry, owner. |
| **Quy trình** | Bằng chứng vendor review ở định dạng khác chuẩn. | Có đáp ứng nội dung kiểm tra và nghĩa vụ thực chất không? |
| **Dữ liệu thử nghiệm** | Muốn dùng dữ liệu người học thật trong staging. | Tính cần thiết, căn cứ, minimization, môi trường, truy cập, xóa. |
| **Ghi log/quan sát** | Muốn giữ thêm trường kỹ thuật để điều tra lỗi. | Dữ liệu nào, mục đích, thời hạn, khả năng nhận diện, truy cập. |
| **Chia sẻ bên nhận** | Tích hợp tạm nhà cung cấp chưa hoàn thành checklist. | Vai trò, hợp đồng, điều kiện chia sẻ, mục đích dùng tiếp. |
| **Lưu giữ và xóa** | Cần kéo dài việc xử lý một nguồn vì migration. | Nghĩa vụ, quyền xóa, phạm vi dữ liệu, hạn và kiểm soát khi chờ. |
| **Tiếp cận khẩn cấp** | Tài khoản break-glass để khắc phục sự cố dữ liệu. | Thẩm quyền, phạm vi, thời gian, log, rà soát sau sự kiện. |
| **Thay đổi sản phẩm/AI** | Muốn bật thử nghiệm hạn chế trước khi đủ review. | Không được vượt nghĩa vụ bắt buộc; đánh giá tác động và dữ liệu thực tế. |

**Tên loại không quyết định mức độ cho phép.** Một yêu cầu nghe nhỏ, chẳng hạn “thêm một trường log”, có thể tăng rủi ro đáng kể nếu trường chứa định danh, vị trí hoặc nội dung nhạy cảm của trẻ em.

### 4.1. Ngoại lệ một lần và ngoại lệ lặp lại

- **Một lần:** phạm vi sự kiện/tác vụ cụ thể, phải đóng sau khi hoàn thành.
- **Có thời hạn:** chỉ có hiệu lực đến ngày hoặc sự kiện được duyệt.
- **Áp dụng cho một nhóm tài sản:** chỉ nên dùng nếu tập tài sản được xác định rõ, owner và kiểm soát nhất quán.
- **Lặp lại nhiều lần:** là tín hiệu cần xem lại **thiết kế tiêu chuẩn, năng lực thực thi hoặc hành vi không tuân thủ kéo dài**, không mặc định cứ gia hạn.

### 4.2. Nếu tiêu chuẩn không còn phù hợp?

Không nên duy trì nhiều ngoại lệ vô hạn thay cho việc **sửa policy có kiểm soát**. Khi phát hiện yêu cầu nội bộ lỗi thời hoặc không thực tế trên diện rộng, cần chuyển sang quy trình rà soát chính sách: đánh giá nghĩa vụ cao hơn, tác động, phương án kiểm soát mới, tham vấn và ban hành phiên bản phù hợp.

**Sửa chính sách có hiệu lực về sau** khác với tạo ngoại lệ hồi tố cho sai lệch trước đó.

## 5. Các nguyên tắc bất biến của quy trình ngoại lệ

1. **Nghĩa vụ bắt buộc được ưu tiên:** không miễn luật hoặc hợp đồng khi không có cơ sở hợp lệ.
2. **Dùng phương án chuẩn trước:** ưu tiên tuân thủ tiêu chuẩn; chỉ xét ngoại lệ khi có lý do rõ ràng.
3. **Giảm dữ liệu trước khi xin ngoại lệ:** nếu dữ liệu giả, ít trường hơn hoặc phạm vi nhỏ hơn giải quyết được vấn đề, không tự chọn phương án thu/chia sẻ nhiều nhất.
4. **Phạm vi tối thiểu:** giới hạn đối tượng, loại dữ liệu, môi trường, người truy cập, mục đích và bên nhận.
5. **Thời hạn hữu hạn:** có ngày/sự kiện hết hiệu lực và trigger dừng sớm.
6. **Có trách nhiệm giải trình:** người đề nghị, owner, người thẩm định, người duyệt, người theo dõi được chỉ rõ.
7. **Kiểm soát bù đắp có bằng chứng:** không chỉ ghi “cẩn thận” hoặc “team cam kết”.
8. **Không tự phê duyệt:** người yêu cầu không nên tự ra quyết định chấp thuận cho chính rủi ro của mình nếu mô hình quản trị yêu cầu phân tách.
9. **Có thể thu hồi:** khi điều kiện mất hiệu lực, kiểm soát lỗi hoặc rủi ro tăng, ngoại lệ phải được xem lại, hạn chế hoặc thu hồi theo quy trình.
10. **Không hợp thức hóa quá khứ:** sai lệch/sự cố đã xảy ra phải được ghi nhận và khắc phục.
11. **Minh bạch trong tổ chức:** người vận hành và người kiểm tra biết đúng phạm vi ngoại lệ, không tạo vùng “ngoài mọi chính sách”.
12. **Không coi phê duyệt là kết thúc:** việc thực thi, giám sát, kiểm chứng và đóng mới hoàn tất vòng đời.

## 6. Vòng đời một ngoại lệ

Một quy trình ngoại lệ đầy đủ bắt đầu từ nhu cầu, kết thúc khi **đã quay lại tuân thủ, đã thay đổi kiểm soát hợp lệ hoặc đã xử lý hoạt động một cách khác phù hợp**, không phải khi email phê duyệt được gửi.

~~~mermaid
flowchart TD
    A["Phát hiện nhu cầu không đáp ứng kiểm soát nội bộ"] --> B["Xác định nguồn yêu cầu và phạm vi"]
    B --> C{"Có xung đột nghĩa vụ bắt buộc?"}
    C -- "Có hoặc chưa rõ" --> D["Chuyển Legal/Privacy; không tự phê duyệt"]
    C -- "Không" --> E["Tìm phương án chuẩn hoặc ít rủi ro hơn"]
    E --> F{"Có thể đáp ứng chính sách?"}
    F -- "Có" --> G["Thực hiện phương án chuẩn; không cần ngoại lệ"]
    F -- "Chưa" --> H["Nộp hồ sơ ngoại lệ, owner, thời hạn, phạm vi"]
    H --> I["Đánh giá tác động privacy và kiểm soát bù đắp"]
    I --> J{"Đủ điều kiện để quyết định?"}
    J -- "Không" --> K["Bổ sung bằng chứng, thu hẹp hoặc từ chối"]
    K --> H
    J -- "Có" --> L["Người có thẩm quyền phê duyệt/từ chối"]
    L --> M{"Được chấp thuận có điều kiện?"}
    M -- "Không" --> N["Không triển khai; ghi quyết định và phương án"]
    M -- "Có" --> O["Chỉ kích hoạt sau khi kiểm soát đã kiểm chứng"]
    O --> P["Giám sát phạm vi, điều kiện, hạn"]
    P --> Q{"Hết hạn, lỗi kiểm soát hoặc rủi ro thay đổi?"}
    Q -- "Chưa" --> P
    Q -- "Có" --> R["Dừng/khắc phục/đánh giá lại trước khi tiếp tục"]
    R --> S["Kiểm chứng thu hồi quyền, xử lý dữ liệu và đóng"]
    D --> T["Quy trình pháp lý hoặc sự cố phù hợp"]
~~~

Không nhất thiết mọi tổ chức phải dùng đúng tên bước này, nhưng **cơ chế ra quyết định và hậu kiểm** phải phù hợp độ rủi ro và những nghĩa vụ thực tế.

## 7. Bước 1 — Nhận diện nhu cầu và kiểm tra “có thật cần ngoại lệ không?”

### 7.1. Bắt đầu từ quy định bị ảnh hưởng

Người đề nghị phải dẫn **mã policy/control, phiên bản và đoạn yêu cầu cụ thể**. Việc ghi “xin ngoại lệ privacy” quá rộng khiến không ai biết đang bỏ qua điều gì.

Ví dụ:

> Tiêu chuẩn DATA-TEST-01 yêu cầu dữ liệu kiểm thử phải là dữ liệu giả hoặc đã được xử lý phù hợp. Nhóm phát hiện lỗi ở cấu trúc bài tập lồng nhau và đề nghị một phương án kiểm thử tạm khác.

Đề nghị này chưa kết luận **được phép dùng dữ liệu thật**.

### 7.2. Bốn câu hỏi sàng lọc sớm

1. **Có cách tuân thủ tiêu chuẩn mà vẫn đạt mục tiêu không?** Dữ liệu tổng hợp, dữ liệu giả, fuzzing, tái tạo lỗi bằng cấu trúc metadata?
2. **Phần nào không đáp ứng?** Toàn bộ yêu cầu hay chỉ một biện pháp kỹ thuật cụ thể?
3. **Lý do tạm thời hay cấu trúc?** Lỗi bất ngờ, năng lực thiếu, hệ thống cũ hoặc đề xuất mang tính thường xuyên?
4. **Nếu không chấp thuận thì sao?** Có thiệt hại thật hay chỉ chậm kế hoạch? Chậm tiến độ **không tự tạo căn cứ pháp lý**.

### 7.3. Phương án thay thế cần được ghi lại

Ví dụ với lỗi staging, xem lần lượt:

- Tạo **bộ dữ liệu giả** mô phỏng cấu trúc hiếm.
- Dùng test case tổng hợp chỉ giữ hình dạng schema.
- Tái tạo lỗi bằng snapshot **đã loại trường không cần và đánh giá nguy cơ nhận diện lại**.
- Chạy công cụ chẩn đoán trong môi trường production được kiểm soát, chỉ trích xuất metadata cần thiết.
- Nếu vẫn cân nhắc dùng dữ liệu thật, đánh giá căn cứ, tính cần thiết và các điều kiện pháp lý/kiểm soát khác **trước khi sao chép**.

Không nên yêu cầu tổ chức chứng minh “không thể tuyệt đối làm cách khác” bằng một công thức cứng; điều quan trọng là **đánh giá có cơ sở những phương án ít dữ liệu và ít rủi ro hơn**.

## 8. Bước 2 — Xác định phạm vi dữ liệu và ảnh hưởng

Một yêu cầu ngoại lệ có liên quan dữ liệu cá nhân cần mô tả cụ thể:

| Yếu tố | Câu hỏi |
| --- | --- |
| **Dữ liệu** | Loại trường, mức chi tiết, dữ liệu nhạy cảm hoặc dữ liệu suy luận nào? |
| **Chủ thể** | Người học, nhân viên, trẻ em, người thứ ba trong tệp? Bao nhiêu người và nhóm nào? |
| **Nguồn** | Form, API, SDK, warehouse, log, bản xuất, backup? |
| **Mục đích** | Mục đích mới hay cùng mục đích được xác định? Có mở rộng dùng tiếp không? |
| **Căn cứ** | Điều kiện xử lý, thông báo, lựa chọn/quyền nào áp dụng? |
| **Môi trường** | Production, staging, dev, thiết bị nhân viên, công cụ AI hoặc bên thứ ba? |
| **Bên nhận** | Nhân viên/bộ phận/nhà cung cấp nào nhận, có dùng cho mục đích riêng không? |
| **Thời gian** | Từ khi nào, đến khi nào, mốc xóa/đóng và điều kiện kết thúc sớm? |
| **Quyền truy cập** | Ai có thể xem, xuất, sao chép, tải về, tạo kết quả dẫn xuất? |
| **Lưu giữ** | Bản chính, log, queue, cache, tệp, ảnh, snapshot, backup còn ở đâu? |
| **Quyền chủ thể** | Khi yêu cầu truy cập/sửa/xóa/phản đối hợp lệ đến, ngoại lệ ảnh hưởng ra sao? |
| **Kịch bản lỗi** | Điều gì xảy ra nếu không xóa được, đối tác thay điều kiện hoặc credential bị lộ? |

### 8.1. Không được ghi “không có dữ liệu cá nhân” khi còn khả năng liên kết

Một bảng đã bỏ tên nhưng còn mã tài khoản, IP, vị trí hoặc đặc điểm hiếm có thể vẫn liên kết đến cá nhân. **Giả danh hóa không tự động là ẩn danh hóa**. Quy trình ngoại lệ phải xem khả năng nhận diện thực tế trong bối cảnh các nguồn dữ liệu có sẵn.

### 8.2. Dữ liệu người thứ ba cần xem riêng

Một người học có thể tải ảnh hoặc bảng tính chứa thông tin người khác lên hệ thống. Việc người gửi đã được thông báo hoặc đã đồng ý với một mục đích **không tự giải quyết nghĩa vụ với người có dữ liệu xuất hiện trong nội dung**.

Trước khi đưa nội dung đó sang môi trường thử nghiệm hoặc công cụ AI, cần đánh giá nguồn, mục đích, giảm dữ liệu, quyền liên quan và kiểm soát phù hợp.

## 9. Bước 3 — Sàng lọc nghĩa vụ, rủi ro và khả năng được xem xét

### 9.1. “Có thể xin ngoại lệ” không đồng nghĩa “có thể phê duyệt”

Một yêu cầu có thể phải dừng sớm vì:

- Chưa xác định căn cứ xử lý hoặc mục đích hợp lệ cho hoạt động dự kiến.
- Xung đột nghĩa vụ bắt buộc đã được xác định.
- Trái điều kiện hợp đồng với khách hàng/bên nhận và không có cơ chế sửa đổi hợp lệ.
- Liên quan trẻ em, dữ liệu nhạy cảm hoặc quyết định tác động lớn mà chưa có đánh giá cần thiết.
- Không biết dữ liệu sẽ đi đâu hoặc không thể kiểm soát bên nhận.
- Không có cách giới hạn, giám sát hoặc kết thúc hoạt động.
- Đã xảy ra sự cố; cần xử lý vụ việc trước, không dùng waiver hồi tố.
- Mức rủi ro chưa thể đánh giá vì thiếu thông tin cơ bản.

Không phải mọi dấu hiệu trên đều bắt buộc từ chối trong mọi hoàn cảnh, nhưng chúng cần **quy trình đánh giá thích hợp và thường không nên bật hoạt động trước khi có kết luận**.

### 9.2. Đánh giá tác động tới người có dữ liệu

Không chỉ xem khả năng dự án chậm. Đánh giá các hệ quả như:

- Cá nhân không còn biết dữ liệu đang ở những nguồn nào.
- Dữ liệu được dùng cho mục đích ngoài kỳ vọng hoặc vượt phạm vi đã thông tin.
- Bản sao mới làm khó việc truy cập, sửa, xóa hoặc phản đối theo quyền áp dụng.
- Dữ liệu bị tiết lộ hoặc kết hợp để tái nhận diện.
- Dữ liệu suy luận hoặc quyết định tự động gây tác động đến học tập, nghề nghiệp, danh tiếng.
- Bản sao ở nhà cung cấp hoặc backup khó thu hồi.
- Dữ liệu được giữ lâu hơn mà không có căn cứ hoặc không còn chính xác.
- Nhóm người yếu thế chịu hệ quả không tương xứng.

### 9.3. Khả năng và tác động là công cụ phân tích, không phải “giấy phép”

Một mẫu đánh giá nội bộ có thể dùng hai trục **khả năng xảy ra** và **mức độ tác động** theo thang 1–5. Nhưng không nên tạo quy tắc đơn giản “điểm dưới 10 là tự động được ngoại lệ”.

Ví dụ:

| Kịch bản | Khả năng giả định | Tác động giả định | Giải thích |
| --- | ---: | ---: | --- |
| Dữ liệu bị sao chép rộng vào staging, quyền xem không hạn chế. | 4 | 4 | Nhiều bản sao, ít kiểm soát, có thể lộ dữ liệu người học. |
| Tập dữ liệu tổng hợp giả nhưng giống cấu trúc lỗi. | 1 | 1 | Nếu không chứa dữ liệu thật hoặc khả năng liên kết, giảm đáng kể nguồn rủi ro. |
| Một số trường dữ liệu thực được bảo vệ trong môi trường cô lập, có phạm vi hẹp. | 2–3 | 3–4 | Cần chứng minh kỹ thuật, nghĩa vụ và khả năng khắc phục; không mặc nhiên được duyệt. |

**Số điểm chỉ để bàn về ưu tiên**, không chứng minh hoạt động hợp pháp, không thay đánh giá tác động bắt buộc và không thay quyết định có thẩm quyền.

### 9.4. Rủi ro vốn có và rủi ro còn lại

- **Rủi ro vốn có:** rủi ro của hoạt động đề xuất trước khi tính hiệu quả kiểm soát.
- **Rủi ro còn lại:** mức rủi ro sau khi biện pháp đã **triển khai và được kiểm chứng**, không chỉ sau khi được hứa sẽ triển khai.

Nếu một ngoại lệ cần kiểm soát bù đắp chưa được xây hoặc chưa test, **không hạ điểm rủi ro chỉ từ lời cam kết**.

## 10. Bước 4 — Thiết kế kiểm soát bù đắp

**Kiểm soát bù đắp** (*compensating control*) là biện pháp thay thế nhằm giảm rủi ro của việc không đáp ứng kiểm soát chuẩn. Nó không phải một bản mô tả chung “team sẽ cẩn thận”.

### 10.1. Ba nhóm kiểm soát

| Nhóm | Vai trò | Ví dụ |
| --- | --- | --- |
| **Ngăn ngừa** | Giảm khả năng rủi ro xảy ra. | Giảm dữ liệu, cô lập mạng, allowlist, phân quyền tạm, không export. |
| **Phát hiện** | Phát hiện nhanh sai phạm hoặc lệch phạm vi. | Audit log tối thiểu, cảnh báo truy vấn bất thường, kiểm tra network/payload, inventory bản sao. |
| **Khắc phục** | Giảm tác động và thời gian tồn tại khi xảy ra lỗi. | Thu hồi quyền, dừng pipeline, xóa có kiểm chứng, phối hợp nhà cung cấp, incident response. |

### 10.2. Ví dụ so sánh

| Kiểm soát chuẩn không đáp ứng | Biện pháp bù đắp có thể xem xét | Điều vẫn chưa được giải quyết |
| --- | --- | --- |
| Không có job TTL tự động cho nguồn cũ. | Job thủ công được kiểm soát, lịch chạy, báo cáo tồn đọng, kiểm tra mẫu. | Nghĩa vụ về thời hạn và xóa vẫn phải đáp ứng; cần đánh giá hiệu quả thật. |
| Chưa tích hợp tự động vào inventory. | Kiểm kê thủ công có owner, rà soát theo thay đổi và kiểm thử nguồn. | Nguồn mới hoặc export có thể bị bỏ sót; cần kế hoạch nâng cấp. |
| Bằng chứng vendor review không theo mẫu chuẩn. | Thu thập bằng chứng tương đương, xác nhận điều kiện, kiểm tra payload. | Nếu thiếu điều kiện pháp lý/hợp đồng bắt buộc thì không được xem là bù đắp. |
| Cần debug dữ liệu có cấu trúc phức tạp. | Dùng dữ liệu giả, giảm trường, cô lập tài khoản test, chặn egress. | Nếu vẫn là dữ liệu cá nhân thật, căn cứ và nghĩa vụ vẫn phải được đánh giá. |
| Cần truy cập khẩn cấp vào hệ thống. | Tài khoản break-glass thời gian ngắn, phê duyệt theo phân cấp, log và rà sau. | Không cho phép truy cập/dùng dữ liệu ngoài thẩm quyền hoặc trái nghĩa vụ. |

### 10.3. Kiểm soát bù đắp phải kiểm tra được

Với mỗi kiểm soát, cần nêu:

1. **Mục tiêu:** rủi ro nào được ngăn/phát hiện/khắc phục?
2. **Phạm vi:** dữ liệu, hệ thống, người dùng, bên nhận nào?
3. **Chủ sở hữu:** ai triển khai, ai giám sát?
4. **Cách kiểm chứng:** cấu hình, truy vấn, test, log, xác nhận hay diễn tập nào?
5. **Điểm thất bại:** khi nào phải dừng hoạt động hoặc leo thang?
6. **Thời hạn:** áp dụng đến lúc nào, có tự thu hồi hay không?

Ví dụ “sẽ xóa dữ liệu sau hai tuần” cần được chuyển thành **lịch xóa, danh sách nguồn, người thực hiện, cách xử lý tệp/log/backup và bằng chứng kết quả**. Nếu không thể xác minh khả năng xóa, không nên phê duyệt trên giả định.

## 11. Bước 5 — Phê duyệt và phân chia thẩm quyền

### 11.1. Người đề nghị không tự phê duyệt

Một quy trình hợp lý có thể có:

| Vai trò | Trách nhiệm |
| --- | --- |
| **Requester** | Nêu nhu cầu, phạm vi, phương án thay thế, kế hoạch khắc phục. |
| **Business/Product owner** | Xác nhận nhu cầu nghiệp vụ và hậu quả nếu không thực hiện. |
| **Data/System owner** | Xác nhận dữ liệu, nguồn, mục đích, phạm vi và khả năng kiểm soát. |
| **Security/Engineering** | Đánh giá và triển khai biện pháp kỹ thuật, kiểm thử. |
| **Legal/Privacy/DPO theo vai trò áp dụng** | Xác định nghĩa vụ, giới hạn, quyền và đánh giá tác động khi cần. |
| **Compliance/Policy owner** | Xác minh quy trình, hồ sơ, điều kiện, thời hạn và evidence. |
| **Authorized approver** | Quyết định chấp thuận/từ chối theo phân cấp, không vượt nghĩa vụ bắt buộc. |
| **Independent reviewer/audit khi phù hợp** | Kiểm tra độ tin cậy và hiệu lực quản trị theo nhiệm vụ. |

Một công ty nhỏ có thể không có đủ từng phòng ban, nhưng vẫn phải làm rõ **ai chịu trách nhiệm và cách giảm xung đột lợi ích**.

### 11.2. Phê duyệt theo mức rủi ro và nghĩa vụ

Không cần đưa mọi thay đổi nhỏ lên lãnh đạo cao nhất. Tuy nhiên, những trường hợp có dữ liệu nhạy cảm, trẻ em, AI ảnh hưởng đáng kể, chuyển dữ liệu mới, phần lớn người dùng hoặc rủi ro khó đảo ngược có thể cần **mức tham vấn và quyết định cao hơn**.

Không được cấu hình “điểm thấp thì bỏ qua Legal” nếu thực tế có nghĩa vụ phải rà soát.

### 11.3. Quyết định chấp thuận phải có điều kiện cụ thể

Một phê duyệt tốt ghi:

- Kiểm soát nào được lệch và **phần nào vẫn bắt buộc**.
- Lý do và phạm vi được duyệt.
- Các điều kiện phải có **trước khi kích hoạt**.
- Người/bên nhận được truy cập và mục đích.
- Ngày hiệu lực và ngày/sự kiện chấm dứt.
- Biện pháp bù đắp, cách kiểm tra và tần suất giám sát.
- Kế hoạch khôi phục về trạng thái tuân thủ.
- Những trigger khiến ngoại lệ bị thu hồi hoặc phải đánh giá lại.
- Quyết định pháp lý/đánh giá tác động liên quan nếu cần.
- Người phê duyệt, thời điểm, phiên bản hồ sơ.

**“Approved” không phải giấy phép xử lý bất kỳ dữ liệu nào ngoài phạm vi đã ghi.**

### 11.4. Chấp thuận có điều kiện khác chấp thuận kích hoạt

Nếu người duyệt ghi “có thể làm sau khi có bản sao dữ liệu đã được giảm nhận diện và test xóa”, trạng thái phải là **chờ chứng minh điều kiện**. Không được mở truy cập trước rồi bổ sung bằng chứng sau.

## 12. Bước 6 — Kích hoạt, theo dõi và thu hồi

### 12.1. Theo dõi những gì?

- Tài khoản và quyền truy cập tạm đã cấp.
- API/SDK, job, pipeline, file export hoặc nguồn dữ liệu đã tạo.
- Những trường dữ liệu thực sự được thu/chia sẻ.
- Mục đích dùng thực tế, đặc biệt bên nhận/nhà cung cấp.
- Thời hạn gần hết và kế hoạch chấm dứt.
- Kết quả kiểm thử kiểm soát bù đắp.
- Sự cố, sai lệch, yêu cầu quyền chủ thể trong phạm vi.
- Bản sao, log, cache, queue, warehouse, backup và dữ liệu dẫn xuất cần xử lý khi đóng.

### 12.2. Ngoại lệ có thể phải bị thu hồi trước hạn

Các trigger điển hình:

1. Kiểm soát bù đắp không hoạt động hoặc không thể kiểm chứng.
2. Dữ liệu thực tế vượt phạm vi được duyệt.
3. Nhà cung cấp thay đổi mục đích, bên nhận phụ hoặc điều kiện xử lý.
4. Hoạt động xuất hiện dữ liệu trẻ em/nhạy cảm chưa được đánh giá.
5. Có sự cố, mất quyền truy cập kiểm soát, hoặc phát hiện dùng sai mục đích.
6. Có thay đổi pháp luật/hợp đồng khiến điều kiện không còn phù hợp.
7. Mục tiêu nghiệp vụ đã hoàn thành sớm.
8. Một phương án chuẩn/ít dữ liệu hơn đã sẵn sàng.

Không phải mọi sự kiện đều đòi dừng toàn bộ hệ thống ngay; **hành động phải dựa vào nghĩa vụ, rủi ro và kế hoạch khẩn cấp đã xác định**. Nhưng không được tiếp tục chỉ vì ngày hết hạn trên biểu mẫu chưa đến.

### 12.3. Quy tắc “fail closed” khi thiếu điều kiện

Nếu một luồng dữ liệu chỉ được phép hoạt động khi có ngoại lệ còn hiệu lực, hệ thống nên **kiểm tra trạng thái từ nguồn đáng tin cậy** thay vì chỉ dựa vào một file cấu hình không được cập nhật.

Khi ngoại lệ hết hạn hoặc bị thu hồi, những hoạt động lệ thuộc phải được chặn theo phương án đã thiết kế. Tránh tạo cơ chế fallback “nếu dịch vụ kiểm tra lỗi thì mặc định cho phép” đối với dữ liệu ngoài phạm vi.

### 12.4. Không chỉ thu hồi tài khoản

Một ngoại lệ dùng dữ liệu thật có thể đã tạo:

- Bản sao database và object storage.
- Log chứa định danh.
- Dữ liệu trong công cụ truy vết, APM và queue.
- Ảnh hoặc video lỗi trong ticket.
- Bảng staging, cache, snapshot và backup.
- Dataset/embedding hoặc file xuất ở công cụ AI.
- Bản gửi nhà cung cấp phụ.

Thu hồi quyền đăng nhập **không giải quyết các bản sao đã tạo**. Cần có disposal workflow, lưu giữ có căn cứ và kiểm chứng theo đúng phạm vi.

## 13. Bước 7 — Hết hạn, đóng ngoại lệ hoặc đánh giá lại

### 13.1. Hết hạn phải làm gì?

Tại mốc hết hiệu lực:

1. Dừng hoặc chuyển hoạt động về **phương án chuẩn**.
2. Thu hồi quyền tạm, key, token, link chia sẻ, rule firewall khi phù hợp.
3. Chặn job cũ và tác vụ retry tái thực thi hoạt động đã kết thúc.
4. Xử lý dữ liệu/bản sao theo chính sách và nghĩa vụ áp dụng.
5. Kiểm tra nhà cung cấp hoặc bên nhận liên quan đã xử lý phần việc.
6. Kiểm chứng kết quả bằng evidence không giữ thừa dữ liệu cá nhân.
7. Ghi nguyên nhân, kết quả, phần còn tồn, owner và hạn khắc phục.
8. Cập nhật trạng thái ngoại lệ thành **đóng**, **thu hồi**, **cần đánh giá lại**, hoặc **mở sự cố/sai lệch** nếu cần.

Không tự coi ngày hết hiệu lực đồng nghĩa dữ liệu đã xóa sạch hoặc toàn bộ kiểm soát đã trở lại bình thường.

### 13.2. Gia hạn không phải một thao tác đổi ngày

Đề nghị gia hạn cần được xem như một **quyết định mới**:

- Tại sao chưa khắc phục xong?
- Có kiểm soát mới hoặc phương án ít rủi ro hơn không?
- Trong thời gian ngoại lệ đã xảy ra vi phạm phạm vi, sự cố hay khiếu nại không?
- Rủi ro đã thay đổi vì số người dùng, độ nhạy cảm, thời hạn, nhà cung cấp hoặc công nghệ không?
- Chính sách/pháp luật/hợp đồng có thay đổi không?
- Kế hoạch khắc phục có tin cậy và có nguồn lực chưa?
- Người có thẩm quyền cũ có còn phù hợp không?

Giữ **lịch sử hạn gốc, số lần gia hạn, lý do và người duyệt**. Không âm thầm sửa `expires_at` để ticket biến khỏi dashboard quá hạn.

### 13.3. Ngoại lệ quá hạn là một sai lệch cần xử lý

Khi đã hết hiệu lực mà hoạt động vẫn chạy, quy trình cần cảnh báo, **xác định mức độ ảnh hưởng**, chuyển cấp và khắc phục. Nếu đã xử lý dữ liệu ngoài phạm vi có căn cứ, xem nghĩa vụ/sự cố có liên quan; không phê duyệt ngoại lệ hồi tố như cách “xóa lỗi”.

## 14. Trạng thái workflow ngoại lệ

Có thể dùng những trạng thái tham khảo sau:

| Trạng thái | Ý nghĩa | Điều kiện chuyển |
| --- | --- | --- |
| `draft` | Người đề nghị đang mô tả nhu cầu. | Có scope, lý do và policy/control. |
| `submitted` | Hồ sơ được nộp để đánh giá. | Đã có owner, thời hạn và tài liệu cơ bản. |
| `triage` | Kiểm tra nguồn nghĩa vụ và khả năng xem xét. | Phân loại thuộc policy, luật, hợp đồng hay sự cố. |
| `legal_review_required` | Cần xác định điều kiện pháp lý/ngoại lệ luật. | Có ý kiến hoặc yêu cầu bổ sung đúng phạm vi. |
| `risk_assessment` | Đang xem tác động và biện pháp. | Có scenario, phương án thay thế, control plan. |
| `decision_pending` | Chờ người có thẩm quyền quyết định. | Bằng chứng đủ để quyết định. |
| `approved_conditional` | Chấp thuận có điều kiện, chưa kích hoạt. | Kiểm soát cần thiết được kiểm chứng. |
| `active` | Ngoại lệ đang hiệu lực đúng phạm vi. | Theo dõi liên tục. |
| `suspended` | Tạm dừng vì trigger hoặc thiếu kiểm soát. | Khắc phục và có đánh giá phù hợp trước kích hoạt lại. |
| `revoked` | Quyền lệch khỏi kiểm soát đã bị thu hồi. | Dừng hoạt động, xử lý dữ liệu, ghi bằng chứng. |
| `expired` | Đã tới mốc hết hiệu lực. | Dừng/đóng hoặc xử lý sai lệch. |
| `closure_verification` | Đang kiểm tra khôi phục kiểm soát và dữ liệu. | Có kết quả đầy đủ theo phạm vi. |
| `closed` | Đã hoàn thành quy trình kết thúc và ghi nhận còn tồn nếu có. | Có người chịu trách nhiệm các phần tiếp theo. |
| `rejected` | Không được chấp thuận. | Không kích hoạt; thông tin phương án xử lý. |

Có thể thêm cờ **overdue** hoặc trạng thái nhiệm vụ phụ, nhưng **không dùng trạng thái “waiting for vendor” để tự kéo dài quyền hoạt động hoặc thời hạn pháp lý**.

### 14.1. State machine minh họa

~~~mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Submitted
    Submitted --> Triage
    Triage --> Rejected: Khong thuoc dien duyet
    Triage --> RiskReview: Du thong tin
    RiskReview --> DecisionPending
    DecisionPending --> Rejected
    DecisionPending --> ConditionalApproval
    ConditionalApproval --> Active: Da xac minh dieu kien
    ConditionalApproval --> Rejected: Khong du dieu kien
    Active --> Suspended: Control fail / scope changed
    Active --> Expired: Het han
    Active --> ClosureCheck: Ket thuc som
    Suspended --> RiskReview: Danh gia lai
    Suspended --> ClosureCheck: Thu hoi
    Expired --> ClosureCheck
    ClosureCheck --> Closed: Kiem chung xong
    Closed --> [*]
~~~

Sơ đồ chỉ mô tả luồng nội bộ; **ngoại lệ pháp luật, xử lý sự cố và thực hiện quyền chủ thể có quy trình riêng khi áp dụng**.

## 15. Sổ đăng ký ngoại lệ: nội dung tối thiểu

**Exception register** giúp tìm những hoạt động đang lệch khỏi chuẩn, điều kiện nào đã duyệt và khi nào phải kết thúc.

### 15.1. Các trường quan trọng

| Nhóm | Trường | Vì sao cần? |
| --- | --- | --- |
| Định danh | `exception_id`, phiên bản, liên kết ticket. | Truy vết và không sửa mất lịch sử. |
| Nguồn | `policy_id`, `control_id`, phiên bản chuẩn. | Biết đang lệch yêu cầu nào. |
| Bối cảnh | Tính năng/hệ thống, mục đích, dữ liệu, chủ thể. | Giới hạn phạm vi cụ thể. |
| Yêu cầu | Lý do, thời điểm, phương án tiêu chuẩn đã thử. | Chứng minh tính cần thiết. |
| Nghĩa vụ | Tham chiếu đánh giá luật, hợp đồng, quyền. | Không dùng waiver vượt điều kiện bắt buộc. |
| Rủi ro | Kịch bản, tác động, likelihood, rủi ro còn lại. | Ra quyết định có cơ sở. |
| Kiểm soát | Biện pháp bù đắp, owner, bằng chứng kiểm tra. | Không chỉ dựa lời hứa. |
| Phê duyệt | Người có thẩm quyền, quyết định, điều kiện, ngày. | Trách nhiệm giải trình. |
| Thời gian | Ngày bắt đầu, hết hiệu lực, rà soát tiếp theo. | Tránh tồn tại vô hạn. |
| Vận hành | Trạng thái, chỉ số giám sát, sai lệch, trigger thu hồi. | Phát hiện vượt phạm vi. |
| Kết thúc | Thu hồi quyền, xử lý bản sao, kết quả QA, phần tồn. | Đóng có bằng chứng. |
| Lịch sử | Các lần sửa, gia hạn, lý do và phiên bản. | Chống phê duyệt hồi tố hoặc chỉnh sửa âm thầm. |

### 15.2. Mẫu YAML giả lập

~~~yaml
exception_id: PRIV-EXC-DEMO-005
title: Temporary alternate test-data control for a learning feature
requester_role: learning-backend-team
business_owner: learning-product-owner
policy_ref:
  id: DATA-TEST-01
  version: illustrative-v2
control_ref: no_unreviewed_production_personal_data_in_test
scope:
  system: isolated-learning-staging
  purpose: reproduce_rare_nested_payload_bug
  people_affected: to_be_assessed
  data_categories:
    - lesson_payload_structure
  recipients:
    - authorized_debug_team_only
  allowed_operations: []
  prohibited_operations:
    - external_ai_upload
    - marketing_use
    - uncontrolled_export
  dataset_source: pending_minimization_review
necessity:
  alternatives_considered:
    - synthetic_test_records
    - schema_only_reproduction
    - masked_minimal_sample
  justification_ref: pending
legal_and_privacy_review:
  applicable_obligations_ref: pending
  lawful_processing_conditions_ref: pending_if_personal_data
  impact_assessment_ref: pending_if_required
risk:
  status: not_assessed
  residual_risk_ref: null
compensating_controls:
  - isolated_network
  - time_limited_access
  - approved_minimal_payload
  - verified_disposal_plan
approval:
  decision: not_approved
  approver_ref: null
  conditions_verified_at: null
lifecycle:
  planned_start: null
  expires_at: null
  review_at: null
  closure_evidence_ref: null
status: illustrative_not_approved
~~~

Đây là **mẫu học tập**, cố ý để trạng thái **chưa phê duyệt**. Nó không được dùng để hợp thức hóa việc sao chép dữ liệu thật; các tham chiếu `pending` phải được xác minh trong môi trường thật trước khi ra quyết định.

### 15.3. Mẫu JSON kết quả phê duyệt có điều kiện

~~~json
{
  "exception_id": "PRIV-EXC-DEMO-005",
  "decision": "conditionally_approved_for_a_narrow_scope",
  "conditions": [
    "The actual approved data subset is documented",
    "The legal requirements are confirmed separately",
    "Test access is restricted and monitored",
    "Disposal is verified before closure"
  ],
  "effective": false,
  "activation_requires_evidence": true,
  "approved_scope_ref": "DEMO-SCOPE-NOT-REAL",
  "approver_role": "authorized_policy_exception_approver",
  "expires_at": null,
  "review_due_at": null,
  "example_only": true
}
~~~

`decision` và `effective` tách riêng để minh họa: **“được xem xét chấp thuận về nguyên tắc” không có nghĩa hoạt động đã đủ điều kiện kích hoạt**.

## 16. Cơ chế kỹ thuật thực thi thời hạn và phạm vi ngoại lệ

Một hệ thống ngoại lệ có hiệu quả không chỉ tạo PDF phê duyệt. Trong những trường hợp thích hợp, có thể liên kết với **policy engine, quản lý quyền truy cập, CI/CD, data access gateway, quản lý vendor và hệ thống phát hiện thay đổi**.

### 16.1. Mô hình kiểm soát theo mục đích

Khi một worker muốn xử lý dữ liệu, cần xem:

- Hoạt động có nằm trong phạm vi policy chuẩn đã cho phép không?
- Nếu dựa trên ngoại lệ, **ID, phiên bản và trạng thái hiện tại** có hợp lệ không?
- Nguồn dữ liệu, người thực thi, hệ thống, mục đích và thao tác có khớp phạm vi không?
- Những điều kiện tiền đề đã được xác minh chưa?
- Ngoại lệ đã hết hạn, bị thu hồi hoặc có trigger phải dừng chưa?
- Có nghĩa vụ hoặc quyết định quyền chủ thể yêu cầu **chặn hoạt động** không?

Không được để client tự gửi `exception_approved=true` mà backend tin là đã được phê duyệt.

### 16.2. Pseudocode kiểm tra — minh họa, không phải máy ra quyết định pháp lý

~~~typescript
type GateDecision =
  | { action: "allow"; reason: string }
  | { action: "deny"; reason: string }
  | { action: "review"; reason: string };

type ExceptionScope = {
  approved: boolean;
  active: boolean;
  expiresAtMs: number;
  allowedPurposeIds: string[];
  allowedSystemIds: string[];
  conditionsVerified: boolean;
};

function evaluateExceptionUse(input: {
  scope: ExceptionScope | null;
  nowMs: number;
  purposeId: string;
  systemId: string;
  mandatoryRequirementCleared: boolean;
  subjectProcessingRestriction: boolean;
}): GateDecision {
  // Nghĩa vụ và quyết định quyền phải do quy trình tin cậy xác lập.
  if (!input.mandatoryRequirementCleared) {
    return { action: "deny", reason: "Mandatory requirement not cleared" };
  }
  if (input.subjectProcessingRestriction) {
    return { action: "deny", reason: "Subject-level restriction applies" };
  }
  const s = input.scope;
  if (s === null) {
    return { action: "review", reason: "No exception scope supplied" };
  }
  if (!s.approved || !s.active || !s.conditionsVerified) {
    return { action: "deny", reason: "Exception not effective" };
  }
  if (input.nowMs >= s.expiresAtMs) {
    return { action: "deny", reason: "Exception expired" };
  }
  if (!s.allowedPurposeIds.includes(input.purposeId)) {
    return { action: "deny", reason: "Purpose out of scope" };
  }
  if (!s.allowedSystemIds.includes(input.systemId)) {
    return { action: "deny", reason: "System out of scope" };
  }
  return { action: "allow", reason: "Within verified exception scope" };
}
~~~

Ví dụ chỉ nêu nguyên tắc. Hệ thống thật còn phải kiểm tra **định danh, phân quyền, loại dữ liệu, hành động, môi trường, nguồn trạng thái đáng tin cậy, race condition, thu hồi quyền, log tối thiểu, versioning và cách xử lý lỗi**. Hàm không tự đánh giá căn cứ pháp lý hoặc phán quyết về quyền chủ thể.

### 16.3. Công việc nền và phiên bản

Một job được enqueue khi ngoại lệ còn hiệu lực có thể chạy sau khi ngoại lệ bị thu hồi. Worker nên kiểm tra **trạng thái hiện tại khi xử lý** trong những tình huống cần thiết.

Khi restore hoặc phát lại event cũ, không được dùng bản ghi ngoại lệ đã hết hạn để mở lại quyền. Cần phiên bản, thứ tự sự kiện, quy trình đồng bộ và kiểm tra sau restore.

### 16.4. Giới hạn tính năng theo môi trường

Một ngoại lệ cho staging **không được âm thầm mở quyền production**, mở truy cập cloud account khác hoặc cho phép chuyển bản sao ra thiết bị cá nhân. Cần liên kết quyền vào **đúng môi trường và tập tài sản**; nên tự thu hồi tài khoản/key tạm khi hết hạn nếu kiến trúc cho phép.

## 17. Ngoại lệ trong tình huống khẩn cấp

Có trường hợp cần truy cập tạm thời để khôi phục dịch vụ hoặc ngăn thiệt hại đang diễn ra. Điều này không có nghĩa bỏ qua mọi đánh giá.

### 17.1. Phân biệt break-glass với quyền thường trực

**Break-glass** là cơ chế khẩn cấp cho phép người được ủy quyền thực hiện một số thao tác cần thiết, thường có thời gian ngắn và được ghi nhận. Nó có thể là một quy trình ngoại lệ chuyên biệt hoặc một kiểm soát chuẩn được thiết kế sẵn.

Các yếu tố nên có:

1. Tiêu chí kích hoạt khẩn cấp đã được xác định trước.
2. Người được cấp quyền và thẩm quyền quyết định theo phân cấp.
3. Phạm vi dữ liệu/hệ thống và mục đích tối thiểu cần dùng.
4. Xác thực mạnh, thời hạn ngắn, log và giám sát tương xứng.
5. Cơ chế thu hồi quyền tự động hoặc được kiểm chứng.
6. Đánh giá sau sự kiện: vì sao kích hoạt, đã truy cập gì, có sai lệch không?
7. Nếu cần, mở quy trình sự cố, pháp lý hoặc thông báo theo quy định áp dụng.

### 17.2. “Khẩn cấp” không tự tạo căn cứ

Một sự cố hạ tầng không tự cho phép xuất toàn bộ hồ sơ người học sang tài khoản AI cá nhân để debug. Cần đánh giá phương án ít dữ liệu hơn và cách ứng phó phù hợp.

Trong một số tình huống thật có căn cứ pháp lý/điều kiện khẩn cấp khác nhau, phải xác định **chính điều kiện đó**. Phê duyệt nội bộ không tự thay luật.

### 17.3. Hậu kiểm không đồng nghĩa phê duyệt hồi tố

Nếu quy trình khẩn cấp cho phép thực thi một hành động trước khi hoàn tất một bước kiểm tra nội bộ, phải có **thẩm quyền và tiêu chí định trước**. Hậu kiểm nhằm xem hoạt động có nằm trong phạm vi, hậu quả và điều kiện phù hợp, chứ không xóa bỏ vi phạm pháp lý hoặc hợp đồng đã xảy ra.

## 18. Tình huống xuyên suốt: debug lỗi dữ liệu học trong staging

### 18.1. Bối cảnh

Nền tảng có khoảng nhiều nhóm người học, gồm cả tài khoản nhân viên. Một lỗi chỉ xuất hiện với bài tập chứa câu trả lời dạng lồng nhau, ký tự đặc biệt và nhiều file đính kèm. Nhóm backend muốn:

- Sao chép toàn bộ database production sang staging.
- Cấp quyền cho các thành viên dự án trong hai tuần.
- Bật log toàn bộ request body để tìm lỗi.
- Gửi một số trường hợp sang dịch vụ AI bên ngoài nhằm phân tích lỗi.
- Xóa bản sao “khi sửa xong”.

Chính sách nội bộ cấm đưa dữ liệu cá nhân thật vào môi trường test nếu chưa có đánh giá và điều kiện phù hợp. Nhóm mở yêu cầu ngoại lệ.

### 18.2. Những câu hỏi sàng lọc

| Vấn đề | Câu hỏi phải trả lời |
| --- | --- |
| **Mục đích** | Có thật cần nội dung cá nhân hay chỉ cần cấu trúc JSON và metadata tệp? |
| **Dữ liệu** | Email, tiến độ, bài tập và thông tin người thứ ba có thật sự cần để tái hiện lỗi? |
| **Bên nhận** | Staging, kỹ sư và dịch vụ AI ngoài có phải các nơi xử lý đã đánh giá không? |
| **Căn cứ/điều kiện** | Có điều kiện hợp lệ cho hoạt động mới không? Những giới hạn nào áp dụng? |
| **Môi trường** | Staging có phân quyền, cô lập, logging và đường xuất tương đương yêu cầu không? |
| **Thời hạn** | Vì sao hai tuần, có trigger kết thúc sớm và xóa được xác minh không? |
| **Quyền chủ thể** | Nếu người dùng yêu cầu xóa/sửa hoặc phản đối theo điều kiện, dữ liệu thử nghiệm được cập nhật ra sao? |
| **Dữ liệu dẫn xuất** | Log, tệp debug, cache, queue, snapshot và AI có sinh bản sao mới không? |
| **Ngoại lệ có thể xem xét?** | Đang xin lệch kiểm soát nội bộ hay xin bỏ qua một nghĩa vụ bắt buộc? |

### 18.3. Đề xuất ban đầu chưa đủ điều kiện

Những điểm chưa hợp lý:

1. **Toàn bộ database** rộng hơn dữ liệu cần để tái tạo lỗi.
2. “Tất cả thành viên dự án” không thể hiện phân quyền theo nhiệm vụ.
3. Ghi nguyên request body tạo thêm bản sao dữ liệu nhạy cảm không cần thiết.
4. Công cụ AI ngoài là bên nhận/mục đích xử lý mới cần đánh giá.
5. “Xóa khi xong” không có mốc chắc chắn, owner hoặc cách kiểm chứng.
6. Không có phương án xử lý backup, log, tệp và dữ liệu người thứ ba.

Không nên phê duyệt đề xuất với điều kiện chung “nhóm đảm bảo an toàn”.

### 18.4. Phương án A — Không cần ngoại lệ

Nhóm tạo dữ liệu giả có cùng **cấu trúc bài tập, chuỗi ký tự và mối quan hệ khóa** nhưng không sao chép nội dung hoặc định danh người thật.

Các bước:

- Dùng schema và metadata đã được cho phép để xây test fixture.
- Tạo dữ liệu giả đủ đại diện cho trường hợp lồng nhau.
- Tự động hóa testcase tái tạo lỗi và xác nhận đã sửa.
- Không đưa dữ liệu người học thật sang staging hoặc AI.
- Lưu test case và kết quả để tránh phát sinh cùng nhu cầu ngoại lệ lần sau.

Nếu giải quyết được vấn đề, **không cần ngoại lệ cho việc dùng dữ liệu thật**; ngoại lệ trở thành không cần thiết.

### 18.5. Phương án B — Đề nghị ngoại lệ phạm vi hẹp, nếu thật sự cần

Giả sử các phương án giả lập không đủ để tái tạo lỗi, có thể cân nhắc một phương án **chưa được phép triển khai cho đến khi đánh giá**:

- Chỉ chọn mẫu dữ liệu cần thiết, ưu tiên giảm/che trường và xem khả năng nhận diện lại.
- Không xuất email, tên, nội dung ngoài phạm vi lỗi hoặc dữ liệu người thứ ba nếu không cần.
- Sử dụng môi trường cô lập có tài khoản và quyền hạn cụ thể.
- Chặn kết nối tới dịch vụ AI ngoài chưa được đánh giá.
- Chỉ log trường lỗi/metadata thật sự cần, không ghi nguyên bài tập.
- Có chính sách lưu/xóa cho tệp, log, snapshot, cache và queue.
- Cập nhật hồ sơ quyền trong phạm vi dữ liệu test khi có quyết định liên quan.
- Đặt mốc kết thúc rõ, người duyệt, owner và phương án kiểm chứng.
- Cung cấp bằng chứng các điều kiện pháp lý, hợp đồng và quyền riêng tư đã được xác định.

Cũng có thể cần **từ chối** nếu sau đánh giá không có cơ sở xử lý phù hợp hoặc không thể kiểm soát tác động. Một phương án hẹp **không tự trở nên hợp pháp chỉ vì ít dữ liệu hơn**.

### 18.6. Ma trận rủi ro và kiểm soát

| Kịch bản | Hệ quả với người học | Kiểm soát đề xuất | Kiểm chứng |
| --- | --- | --- | --- |
| Dữ liệu bị xem bởi thành viên không cần thiết. | Tiết lộ hoặc dùng ngoài mục đích. | Quyền tạm theo vai trò, cô lập môi trường. | Thử truy cập bằng vai trò không được phép. |
| Nội dung bài tập lọt vào log/APM. | Tạo thêm bản sao khó xóa. | Log allowlist, mask payload. | Kiểm tra thực tế luồng log. |
| Dữ liệu gửi sang AI ngoài. | Thêm bên nhận/mục đích khó kiểm soát. | Chặn egress hoặc chỉ dùng công cụ đã được đánh giá. | Network trace và cấu hình. |
| Còn dữ liệu sau mốc kết thúc. | Lưu giữ quá thời hạn, phát sinh dùng tiếp. | Job xóa, inventory bản sao, báo động quá hạn. | Disposal receipt và kiểm tra mẫu. |
| Restore làm dữ liệu test xuất hiện lại. | Bản sao tiếp tục tồn sau khi đã tuyên bố xóa. | Restore policy và danh mục quyết định xử lý. | Diễn tập khôi phục phù hợp. |
| Người học yêu cầu xóa nhưng bản test không cập nhật. | Quyền có thể không được thực thi đúng. | Liên kết scope dữ liệu test với DSAR workflow. | Test tình huống xóa/sửa trong phạm vi. |

### 18.7. Quyết định minh họa

> **Kết luận:** Không chấp thuận yêu cầu sao chép toàn bộ production database và gửi nội dung người học tới dịch vụ AI ngoài. Nhóm ưu tiên phương án test fixture giả. Nếu không thể tái tạo, đề nghị mới phải giới hạn dữ liệu và bên nhận, có đánh giá pháp lý/riêng tư phù hợp, biện pháp bù đắp đã kiểm chứng và kế hoạch xóa có bằng chứng. Chưa kích hoạt xử lý dữ liệu thật khi chưa có điều kiện cần thiết.

Đây là **ví dụ quyết định quản trị**, không phải phán quyết áp dụng cho một tổ chức cụ thể.

### 18.8. Nếu dự án đã sao chép dữ liệu trước khi xin?

Cần:

1. Ghi nhận thời điểm, dữ liệu, môi trường và người nhận thực tế.
2. Ngăn hoạt động tiếp theo khi cần để hạn chế tác động.
3. Đánh giá sai lệch/sự cố, nghĩa vụ pháp lý và quyền chủ thể.
4. Xác định các bản sao và khả năng dùng tiếp.
5. Thực thi khắc phục/xóa/hạn chế theo quyết định phù hợp.
6. Lưu timeline trung thực, không chỉnh approval date lùi về trước.
7. Xem xét ngoại lệ cho công việc tương lai **tách biệt khỏi xử lý sự kiện đã xảy ra**.

## 19. Các tình huống bổ sung

### 19.1. Yêu cầu giữ log an ninh lâu hơn

Nhóm security muốn tăng hạn giữ log để điều tra một chuỗi truy cập bất thường. Cần xác định:

- Loại trường thực sự cần và căn cứ/mục đích lưu.
- Dữ liệu cá nhân hoặc nhạy cảm có nằm trong log không?
- Mốc giữ và điều kiện kết thúc.
- Có thể giảm chi tiết hoặc giới hạn chỉ một tập sự kiện không?
- Ngoại lệ chính sách nội bộ có phù hợp luật và nghĩa vụ lưu giữ không?
- Ai xem được và khi nào phải xóa/hạn chế sau điều tra?

Không biến nhu cầu điều tra một sự kiện thành **lý do giữ mọi log vô thời hạn**.

### 19.2. Vendor chưa có bằng chứng kiểm tra theo mẫu

Nhà cung cấp email đã có hợp đồng và đáp ứng các điều kiện bắt buộc được xác định, nhưng thiếu báo cáo theo **đúng mẫu nội bộ**. Có thể đánh giá bằng chứng thay thế và ngoại lệ thủ tục có thời hạn.

Nếu thực tế **chưa có điều kiện xử lý hoặc thỏa thuận bắt buộc**, không thể dùng ngoại lệ mẫu giấy tờ để triển khai luồng dữ liệu.

### 19.3. Hệ thống cũ chưa tự động xóa theo TTL

Một dịch vụ legacy chưa hỗ trợ xóa tự động. Đội đề nghị dùng job có kiểm tra thủ công trong thời gian nâng cấp. Cần chứng minh:

- Các bản ghi thực tế được xử lý không muộn hơn quy tắc áp dụng khi yêu cầu.
- Có phân loại ngoại lệ giữ hợp lệ và tránh xóa nhầm chứng cứ.
- Có lịch chạy, chủ sở hữu, kết quả kiểm chứng và cảnh báo khi thất bại.
- Có ngày nâng cấp và điều kiện chấm dứt ngoại lệ.
- Không dùng tình trạng legacy làm lý do giữ quá hạn vô hạn.

### 19.4. Yêu cầu xóa gần hạn nhưng bên nhận chưa hoàn tất

Không nên dùng “ngoại lệ quy trình” để kéo dài thời hạn luật định theo ý mình. Phải đánh giá đúng quyền, hạn, điều kiện gia hạn/ngoại lệ nếu có, phối hợp bên nhận và phản hồi phù hợp. Compliance có thể theo dõi rủi ro chậm hạn, nhưng **không có quyền tự miễn nghĩa vụ pháp lý**.

### 19.5. Trẻ em trong dữ liệu thu gián tiếp

Một dữ liệu test xuất từ bài tập có hình người học nhỏ tuổi hoặc nội dung người thứ ba. Bất kể một biểu mẫu ngoại lệ được duyệt ở cấp kỹ thuật, cần xem yêu cầu pháp lý và biện pháp bảo vệ tương xứng. Không dựa vào sự đồng ý của người gửi tệp để tự coi mọi người có dữ liệu đã đồng ý.

### 19.6. Công cụ AI mới cần thử nghiệm

Đội sản phẩm muốn bật AI với dữ liệu cá nhân thật “chỉ trong một tuần”. Tính thời gian ngắn **không xóa rủi ro chia sẻ, huấn luyện, dữ liệu suy luận, bên nhận và nghĩa vụ pháp lý**. Hướng ưu tiên là dữ liệu giả, đánh giá mục đích, điều kiện vendor, kỹ thuật và PIA/DPIA khi cần.

### 19.7. Quyền export của quản trị viên khi ứng phó sự cố

Có thể cần quyền truy cập đặc biệt trong tình huống khẩn cấp. Hãy dùng cơ chế break-glass có giới hạn, log, thông tin chủ hồ sơ và rà soát hậu kiểm, thay vì cấp vai trò admin vĩnh viễn không có hạn.

### 19.8. Chính sách mới chưa thể triển khai đồng loạt

Một quy tắc mới yêu cầu phân quyền data product theo mục đích, nhưng các hệ thống cũ cần thời gian chuyển đổi. Có thể cần lộ trình chuyển đổi theo rủi ro, kiểm soát tạm và owner cho từng nguồn.

Nếu việc chậm triển khai làm một nghĩa vụ bắt buộc không được đáp ứng, **phải xử lý điều kiện pháp lý trước**, không dùng “ngoại lệ chuyển đổi” như giấy phép trì hoãn vô hạn.

## 20. RACI cho quy trình ngoại lệ

**RACI** mô tả trách nhiệm nội bộ:

- **R – Responsible:** trực tiếp thực hiện.
- **A – Accountable:** chịu trách nhiệm cuối cùng cho đầu ra/quyết định trong phạm vi được giao.
- **C – Consulted:** được tham vấn.
- **I – Informed:** được thông tin.

Bảng sau là **ví dụ có thể điều chỉnh**, không tự phân bổ trách nhiệm pháp lý hoặc thay yêu cầu về độc lập của DPO trong trường hợp áp dụng.

| Hoạt động | Requester/Product | Data/Engineering | Legal/Privacy | Compliance/Policy owner | Authorized approver |
| --- | --- | --- | --- | --- | --- |
| Xác định nhu cầu/giải pháp thay thế | **A/R** | C | C | I | I |
| Mô tả dữ liệu và luồng thực tế | C | **A/R** | C | C | I |
| Phân tích luật/hợp đồng và điều kiện | C | C | **A/R** về tư vấn chuyên môn | C | I |
| Đánh giá privacy risk và control plan | R | R | C | **A** cho điều phối theo ví dụ | I |
| Phê duyệt ngoại lệ nội bộ | C | C | C | R ghi hồ sơ | **A** |
| Triển khai kiểm soát bù đắp | A với nhu cầu | **R** | C | C/kiểm tra | I |
| Xác minh trước kích hoạt | C | R | C khi cần | **A/R** điều phối evidence | I |
| Theo dõi hạn và điều kiện | R khắc phục | R giám sát kỹ thuật | C | **A/R** theo dõi | I |
| Gia hạn/thu hồi | R đề xuất | C | C | R rà soát | **A** |
| Kết thúc và xử lý bản sao | A đối với phạm vi nghiệp vụ | **R** kỹ thuật | C | **A/R** điều phối | I |
| Kiểm toán độc lập khi phù hợp | I | C | C | C | A theo mô hình kiểm toán riêng |

### 20.1. Một người có thể kiêm nhiệm nhưng không xóa bỏ phân tách

Trong tổ chức nhỏ, cùng một người có thể vừa làm product vừa quản lý hệ thống. Cần có **cơ chế xem xét độc lập hoặc phân cấp khác** phù hợp rủi ro; không để người tạo yêu cầu tự giả định rằng ý kiến của mình là bằng chứng đã phê duyệt.

### 20.2. DPO không mặc nhiên là người chấp thuận rủi ro

Nếu pháp luật quy định nhiệm vụ hoặc tính độc lập của DPO, cần tôn trọng. Người phụ trách tư vấn/giám sát không nên trở thành **“người ký chuyển toàn bộ trách nhiệm”** cho quyết định xử lý của tổ chức.

## 21. Quản lý danh mục ngoại lệ ở cấp tổ chức

Ngoài từng hồ sơ, compliance cần xem **bức tranh tổng thể** để biết ngoại lệ có đang trở thành trạng thái vận hành thông thường hay không.

### 21.1. Các chỉ số đáng theo dõi

| Chỉ số | Điều giúp phát hiện | Giới hạn |
| --- | --- | --- |
| Số ngoại lệ đang có hiệu lực theo policy/control. | Những chuẩn nào thường xuyên không đáp ứng. | Số lượng không tự nói mức rủi ro. |
| Số ngoại lệ sắp hết hạn/quá hạn. | Nguy cơ vận hành tiếp sau mốc được duyệt. | Cần kiểm tra thực tế đã dừng chưa. |
| Số lần gia hạn và tổng thời gian ngoại lệ. | Ngoại lệ bị kéo dài thay cho khắc phục. | Một số vấn đề phức tạp vẫn cần xử lý có căn cứ. |
| Tỷ lệ ngoại lệ có biện pháp bù đắp đã test. | Chênh lệch lời hứa với triển khai. | Test cần sát điểm dữ liệu thực tế. |
| Tỷ lệ kết thúc có evidence xử lý dữ liệu. | Rủi ro bản sao còn tồn. | Chưa có inventory đủ có thể bỏ sót. |
| Số ngoại lệ liên quan trẻ em/AI/vendor. | Những nhóm có tác động đặc thù cần xem. | Không tự gán tất cả cùng mức rủi ro. |
| Số sai lệch phát hiện trong kỳ ngoại lệ. | Kiểm soát chưa hiệu quả hoặc vượt scope. | Phát hiện tăng cũng có thể do giám sát tốt hơn. |
| Số policy phải sửa vì ngoại lệ lặp lại. | Chuẩn có thể không phù hợp thực tế. | Không sửa chuẩn để che nghĩa vụ bắt buộc. |
| Số ngoại lệ thiếu owner hoặc ngày hết hạn. | Khoảng trống trách nhiệm. | Cần rà soát chất lượng hồ sơ và quyền hoạt động. |
| Số ngoại lệ bị từ chối/thu hồi có lý do rõ. | Kỷ luật quản trị và phương án thay thế. | Không dùng tỷ lệ từ chối như mục tiêu tự thân. |

### 21.2. Dashboard không nên hiển thị dữ liệu cá nhân thừa

Bảng quản trị thường chỉ cần mã ngoại lệ, policy, owner, nhóm dữ liệu, trạng thái, hạn, mức rủi ro và liên kết an toàn tới hồ sơ. Không đưa nguyên tên, email, giấy tờ, nội dung bài tập hoặc thông tin nhạy cảm của người học vào bảng chung.

### 21.3. Rà soát định kỳ danh mục

Có thể tổ chức xem xét:

- Ngoại lệ nào nên đóng ngay?
- Ngoại lệ nào lặp lại chứng tỏ thiếu nguồn lực hoặc policy bất hợp lý?
- Kiểm soát bù đắp nào không hoạt động như dự kiến?
- Có sự thay đổi luật, hợp đồng hoặc nhà cung cấp nào ảnh hưởng không?
- Có hệ thống nào đang vận hành dựa trên ngoại lệ đã hết hạn?
- Những phát hiện audit hoặc yêu cầu quyền nào cho thấy rủi ro cao hơn?
- Có thể đầu tư **một cải tiến nền tảng** để chấm dứt nhiều ngoại lệ cùng loại không?

Tần suất rà soát phải phù hợp mức rủi ro và mô hình tổ chức; không cần áp đặt lịch cố định cho mọi nhóm.

## 22. Kiểm tra và kiểm toán ngoại lệ

### 22.1. Bằng chứng nào quan trọng?

| Lời khẳng định | Bằng chứng có thể phù hợp |
| --- | --- |
| “Dữ liệu đã được giảm mức nhận diện.” | Mô tả phép biến đổi, kết quả kiểm thử nguy cơ liên kết và scope cụ thể. |
| “Chỉ đúng nhóm được truy cập.” | IAM policy, thử quyền, audit log và thời điểm cấp/thu hồi. |
| “Không gửi dữ liệu sang AI bên ngoài.” | Cấu hình egress, network trace, SDK/integration inventory. |
| “Job xóa đã chạy.” | Kết quả job và kiểm tra nguồn lưu tương ứng. |
| “Bản sao đã được xử lý.” | Inventory các nguồn, kết quả đối chiếu và ngoại lệ còn tồn. |
| “Vendor đã xóa.” | Xác nhận trạng thái/thực thi phù hợp vai trò và nghĩa vụ. |
| “Ngoại lệ đã hết hạn.” | Trạng thái hiệu lực, quyền bị thu hồi, công việc khắc phục. |
| “Rủi ro đã giảm.” | Kiểm thử biện pháp, so sánh kịch bản và rủi ro còn lại. |

Một bức ảnh màn hình nút “Delete successful” không đủ chứng minh warehouse, cache, queue hoặc backup đã được xử lý.

### 22.2. Lịch sử phải được bảo toàn

Lưu sự kiện:

- Ngày tạo và phiên bản scope.
- Người đánh giá và ý kiến pháp lý/tuân thủ.
- Quyết định, điều kiện và ngày hiệu lực.
- Những bằng chứng kích hoạt và kiểm tra.
- Thay đổi, sự cố, gia hạn, thu hồi.
- Kết quả kết thúc, phần còn tồn và khắc phục.

**Không backdate approval**, xóa mốc hết hạn gốc hoặc ghi “không có sai lệch” khi đã có bằng chứng ngược lại.

### 22.3. Hồ sơ ngoại lệ cũng có thời hạn lưu

Một hồ sơ có thể chứa sơ đồ hạ tầng, định danh tài khoản, log hoặc dữ liệu cá nhân. Cần bảo vệ quyền truy cập, lưu **tham chiếu thay vì sao chép dữ liệu nhạy cảm khi đủ**, áp dụng quy tắc giữ/xóa phù hợp.

Việc cần lưu bằng chứng quản trị không cho phép mặc định giữ toàn bộ dữ liệu gốc vô hạn.

## 23. Các ngộ nhận thường gặp

| Ngộ nhận | Vấn đề | Cách hiểu đúng |
| --- | --- | --- |
| “Có chữ ký compliance thì luật được miễn.” | Nội bộ không có quyền miễn nghĩa vụ bắt buộc. | Xác định nguồn yêu cầu; ngoại lệ luật phải theo luật. |
| “Ngoại lệ chỉ là thủ tục giấy tờ.” | Không kiểm soát xử lý thực tế. | Cần điều kiện, enforcement, giám sát và evidence. |
| “Dự án gấp thì tự coi là khẩn cấp.” | Chậm tiến độ không tự tạo căn cứ. | Đánh giá nhu cầu thực và phương án chuẩn trước. |
| “Cứ dùng toàn bộ production data cho dễ debug.” | Thu/chia sẻ thừa, tạo bản sao rủi ro. | Ưu tiên dữ liệu giả hoặc tập tối thiểu sau đánh giá. |
| “Bảo mật tốt nên không cần xem mục đích.” | An ninh không thay căn cứ/giới hạn xử lý. | Legal/privacy và data owner đánh giá riêng. |
| “Tạm thời nghĩa là không đáng lo.” | Một lần xuất hoặc công khai có thể khó đảo ngược. | Xem tác động, bên nhận, bản sao và thời gian kiểm soát. |
| “Approved = có thể kích hoạt ngay.” | Điều kiện tiền đề có thể chưa hoàn thành. | Tách phê duyệt có điều kiện và hiệu lực thực tế. |
| “Có ngoại lệ thì không cần đáp ứng DSAR.” | Quyền chủ thể có điều kiện luật riêng. | Quản lý yêu cầu quyền theo quy định, không dùng waiver nội bộ. |
| “Đã tắt tài khoản test là dữ liệu bị xóa.” | Các nguồn khác còn bản sao. | Disposal workflow và kiểm chứng. |
| “Gia hạn chỉ cần đổi ngày.” | Mất lịch sử và kéo dài rủi ro. | Tái đánh giá, phê duyệt mới, giữ mốc cũ. |
| “Đã hết hạn trên register nghĩa là hệ thống dừng.” | API/job cũ có thể vẫn chạy. | Enforcement và kiểm tra sau hết hạn. |
| “Legal hold cho phép giữ tất cả mãi mãi.” | Giữ vượt mục đích và thiếu rà soát. | Phạm vi, căn cứ, hạn và quyền sử dụng hạn chế. |
| “Có sự cố thì tạo exception hồi tố.” | Che lịch sử xử lý sai. | Incident/deviation workflow, remediation riêng. |
| “Rủi ro thấp thì được vi phạm yêu cầu bắt buộc.” | Điểm rủi ro không thay quy định. | Tuân thủ luật và quản trị rủi ro là hai điều kiện. |
| “Ngoại lệ càng nhiều càng linh hoạt.” | Có thể trở thành quản trị bằng waiver. | Xem nguyên nhân lặp lại và cải tiến kiểm soát gốc. |

## 24. Câu hỏi tự kiểm tra

**Câu 1.** Ngoại lệ chính sách có thể thay thế căn cứ pháp lý để dùng dữ liệu cá nhân thật trong kiểm thử không?

**Gợi ý:** Không. Phải xác định nghĩa vụ, mục đích và điều kiện theo luật; phê duyệt nội bộ chỉ có hiệu lực trong phạm vi kiểm soát thuộc thẩm quyền tổ chức.

**Câu 2.** Vì sao yêu cầu “tạm thời sao chép toàn bộ dữ liệu để debug” cần xem xét phương án giả lập?

**Gợi ý:** Toàn bộ dữ liệu có thể không cần thiết, tạo nhiều bản sao và rủi ro quyền riêng tư. Dữ liệu giả hoặc giảm trường có thể đáp ứng mục tiêu mà không cần lệch khỏi chuẩn.

**Câu 3.** Cần phân biệt `approved_conditional` và `active` ở điểm nào?

**Gợi ý:** Phê duyệt có điều kiện không có nghĩa điều kiện đã được kiểm chứng; chỉ kích hoạt khi đạt yêu cầu thực tế và nghĩa vụ liên quan.

**Câu 4.** Một người vừa đề nghị vừa tự phê duyệt ngoại lệ. Rủi ro quản trị là gì?

**Gợi ý:** Thiếu phân tách trách nhiệm, dễ thiên lệch hoặc che phần chưa rõ; phải xác định phân cấp và cơ chế review phù hợp.

**Câu 5.** Vì sao mã hóa dữ liệu trên staging chưa đủ chứng minh ngoại lệ được chấp thuận hợp lý?

**Gợi ý:** Mã hóa không giải quyết mục đích, sự cần thiết, quyền, thời hạn, người nhận và khả năng xử lý bản sao.

**Câu 6.** Yêu cầu quyền xóa đang quá hạn. Có thể tạo ngoại lệ compliance để “ngưng đếm ngày” không?

**Gợi ý:** Không. Thời hạn quyền và các điều kiện gia hạn/ngoại lệ chỉ được xác định theo pháp luật áp dụng; workflow nội bộ không tự thay đổi.

**Câu 7.** Khi ngoại lệ hết hạn nhưng worker vẫn chạy job cũ, kiểm soát nào còn thiếu?

**Gợi ý:** Enforcement tại thời điểm thực thi, phiên bản trạng thái, xử lý queue/retry và kiểm tra thu hồi.

**Câu 8.** Làm sao kiểm chứng dữ liệu test đã bị xóa?

**Gợi ý:** Kiểm tra scope nguồn thật, database, file, cache, queue, log, snapshot, bên nhận và phương án restore theo quyết định; không chỉ nhìn UI.

**Câu 9.** Ngoại lệ đã được gia hạn lần thứ năm. Điều gì cần xem xét ngoài việc đổi hạn?

**Gợi ý:** Nguyên nhân gốc, kiểm soát hiện tại, luật/hợp đồng, rủi ro tăng, kế hoạch nguồn lực và khả năng sửa tiêu chuẩn hoặc dừng hoạt động.

**Câu 10.** Tại sao không được dùng ngoại lệ hồi tố để xử lý việc đã gửi dữ liệu cho vendor sai phạm vi?

**Gợi ý:** Phải ghi nhận sai lệch/sự cố, xác định nghĩa vụ và khắc phục; phê duyệt sau không thay đổi sự thật đã xảy ra.

**Câu 11.** Một báo cáo tổng hợp theo nhóm rất nhỏ có thể vẫn là dữ liệu cá nhân không?

**Gợi ý:** Có thể, nếu có khả năng liên kết/tái nhận diện. Cần xem ngữ cảnh và nguồn dữ liệu bổ trợ.

**Câu 12.** Tại sao một exception register cần cả `expires_at` và `closure_evidence_ref`?

**Gợi ý:** Ngày hết hạn chỉ là mốc quyền hoạt động; bằng chứng đóng cho thấy đã dừng, thu hồi, xử lý bản sao và quản lý phần còn tồn.

**Câu 13.** Có thể dùng một bảng ngoại lệ chung để tự động cho phép truy cập với mọi mục đích không?

**Gợi ý:** Không. Phải ràng buộc scope, mục đích, loại dữ liệu, môi trường, người thực thi và trạng thái hiện hành từ nguồn tin cậy.

**Câu 14.** Khi nào một ngoại lệ thủ tục về cách nộp báo cáo nhà cung cấp có thể được cân nhắc?

**Gợi ý:** Khi vẫn đáp ứng các yêu cầu pháp lý/hợp đồng và kiểm soát thực chất, bằng chứng thay thế đủ và có phê duyệt/thời hạn phù hợp.

**Câu 15.** Vì sao một biện pháp bù đắp chỉ viết trong kế hoạch chưa giảm được rủi ro còn lại?

**Gợi ý:** Phải triển khai và kiểm chứng biện pháp ở luồng dữ liệu thực tế, có owner và khả năng phát hiện lỗi.

**Câu 16.** Khi nào cần xử lý như một sự cố thay vì chỉ xin ngoại lệ?

**Gợi ý:** Khi đã có hoạt động xử lý trái phạm vi hoặc sự kiện có thể phát sinh nghĩa vụ theo luật/hợp đồng; cần xác định sự việc, ảnh hưởng và khắc phục, không backdate approval.

## 25. Checklist quy trình ngoại lệ

Trước khi phê duyệt, kích hoạt và kết thúc một ngoại lệ:

### A. Xác định và sàng lọc

- [ ] Đã xác định chính xác policy/control, phiên bản và phần không thể đáp ứng.
- [ ] Đã phân biệt nghĩa vụ pháp lý/hợp đồng với yêu cầu nội bộ có thể xem xét ngoại lệ.
- [ ] Không dùng waiver nội bộ để bỏ qua quyền chủ thể hoặc nghĩa vụ bắt buộc.
- [ ] Đã kiểm tra đề nghị có liên quan sai lệch/sự cố xảy ra trước đó không.
- [ ] Đã xác định nhu cầu thật và các phương án chuẩn/ít dữ liệu hơn.
- [ ] Đã nêu lý do tại sao những phương án khác chưa phù hợp.
- [ ] Đã xác định phạm vi người có dữ liệu, loại dữ liệu, hệ thống và bên nhận.
- [ ] Có đánh giá dữ liệu nhạy cảm, trẻ em, người lao động và người thứ ba khi liên quan.
- [ ] Có người chịu trách nhiệm nghiệp vụ, hệ thống, đánh giá và phê duyệt.

### B. Đánh giá và phê duyệt

- [ ] Mục đích, căn cứ, thông báo, quyền, chia sẻ và lưu giữ được xem xét theo luật áp dụng.
- [ ] Đã xem điều kiện hợp đồng hoặc chuyển dữ liệu khi liên quan.
- [ ] Đã lập kịch bản rủi ro với hệ quả đối với con người, không chỉ tiến độ dự án.
- [ ] Các kiểm soát bù đắp có mục tiêu, owner, phạm vi và phương pháp test.
- [ ] Đã xem PIA/DPIA hoặc đánh giá chuyên sâu nếu nghĩa vụ/rủi ro yêu cầu.
- [ ] Người đề nghị không tự phê duyệt nếu cần phân tách trách nhiệm.
- [ ] Có người có thẩm quyền quyết định, lý do và phiên bản hồ sơ.
- [ ] Quyết định ghi điều kiện, phạm vi, ngày hiệu lực và ngày hết hạn hữu hạn.
- [ ] Các điều kiện phải hoàn thành trước kích hoạt đã được kiểm chứng.
- [ ] Trường hợp chưa rõ hoặc thiếu điều kiện bắt buộc không bị tự động chuyển “approved”.

### C. Vận hành và giám sát

- [ ] Hệ thống thực thi đúng scope mục đích, dữ liệu, môi trường, người truy cập.
- [ ] Cảnh báo khi sắp hết hạn, quá hạn hoặc thay đổi phạm vi.
- [ ] Job/queue/API kiểm tra trạng thái hiện hành khi có yêu cầu.
- [ ] Có kiểm tra nhà cung cấp, SDK, log, data export và bên nhận mới.
- [ ] Có quy trình thu hồi trước hạn nếu kiểm soát lỗi hoặc có tác động mới.
- [ ] Có kênh điều phối quyền chủ thể và sự cố liên quan.
- [ ] Cập nhật đánh giá rủi ro khi điều kiện thay đổi, không chỉ theo lịch cố định.
- [ ] Bằng chứng giám sát được bảo vệ và không sao chép dữ liệu cá nhân thừa.

### D. Hết hạn và cải tiến

- [ ] Quyền truy cập, key, token, job và luồng xử lý tạm đã được thu hồi/điều chỉnh theo phạm vi.
- [ ] Đã xử lý dữ liệu và bản sao trong DB, file, log, cache, queue, warehouse, backup hoặc vendor khi cần.
- [ ] Kết quả đã được kiểm chứng; phần chưa xử lý có owner và kế hoạch phù hợp.
- [ ] Không tự sửa mốc gốc hoặc backdate phê duyệt.
- [ ] Gia hạn được xem như quyết định mới, có đánh giá lại và giới hạn.
- [ ] Ngoại lệ lặp lại được phân tích nguyên nhân để sửa năng lực hoặc chính sách đúng cách.
- [ ] Hồ sơ đã được đóng có quyết định, bằng chứng và thời hạn lưu phù hợp.
- [ ] Sổ đăng ký và dashboard phản ánh đúng trạng thái thực tế của hoạt động.

Checklist hỗ trợ chất lượng quản trị ngoại lệ, **không phải giấy phép sử dụng dữ liệu hoặc bằng chứng tự thân về việc tuân thủ pháp luật**.

## 26. Kết luận

**Quy trình ngoại lệ là cách quản trị những tình huống chưa thể đáp ứng một yêu cầu nội bộ mà vẫn giữ ranh giới rõ về mục đích, dữ liệu, thời gian, trách nhiệm và rủi ro.** Nó không phải cơ chế “ký giấy bỏ qua luật”, không hợp thức hóa sai phạm đã xảy ra và không biến một kiểm soát tạm thành quyền hoạt động vĩnh viễn.

Trong module **SECURITY_DATA_PROTECTION_PRIVACY**, ngoại lệ phải gắn với **quản trị chính sách, Privacy by Design, tối thiểu hóa dữ liệu, minh bạch, căn cứ xử lý, quyền chủ thể, quản lý bên nhận, lưu giữ, xóa và đánh giá tác động**. Một hồ sơ ngoại lệ tốt không kết thúc bằng chữ **Approved**, mà bằng **điều kiện được thực thi, rủi ro được giám sát, quyền hoạt động được thu hồi đúng lúc và dữ liệu được xử lý có bằng chứng**.

**Trước khi xin hoặc duyệt một ngoại lệ, hãy hỏi: “Chúng ta đang muốn lệch khỏi kiểm soát nội bộ nào, có được phép về mặt nghĩa vụ hay không, có cách ít dữ liệu hơn không, ai chịu trách nhiệm và bằng chứng nào chứng minh ngoại lệ đã chấm dứt đúng phạm vi?”**
