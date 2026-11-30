# Giới hạn và ngoại lệ cần được xem xét

> **Chương:** Quyền của chủ thể dữ liệu  
> **Phạm vi:** Nhận diện, đánh giá và xử lý giới hạn hoặc ngoại lệ khi một cá nhân thực hiện quyền đối với dữ liệu của mình. Nội dung kết hợp giới hạn mục đích, tối thiểu hóa, minh bạch, Privacy by Design, căn cứ xử lý, quản lý chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **điều kiện áp dụng của một quyền**, **giới hạn/ngoại lệ do pháp luật xác lập**, **các quyền và lợi ích cần cân bằng** và **khó khăn kỹ thuật không phải ngoại lệ pháp lý**.
2. Đánh giá yêu cầu truy cập, sửa, xóa, hạn chế xử lý, phản đối, rút đồng ý, di chuyển dữ liệu và quyền liên quan quyết định tự động mà không giả định quyền nào cũng tuyệt đối.
3. Lập hồ sơ đánh giá từng trường dữ liệu, từng mục đích, từng hệ thống và từng ngoại lệ; ưu tiên **đáp ứng một phần** thay vì từ chối toàn bộ nếu chỉ một phần bị giới hạn.
4. Thiết kế quy trình tiếp nhận, xác minh chủ thể, xác minh người đại diện, rà soát căn cứ, phối hợp bộ phận có trách nhiệm, trả lời và ghi bằng chứng phù hợp.
5. Biết cách xử lý dữ liệu của người khác trong hồ sơ, nghĩa vụ lưu trữ, legal hold, bí mật được bảo vệ, dữ liệu nghiên cứu, bản sao lưu và dữ liệu tại bên nhận.
6. Xây dựng kiểm soát và kiểm thử Java/SQL minh họa cho hệ thống quản lý yêu cầu quyền của chủ thể dữ liệu (DSAR/DSR).

## 1. Quyền của chủ thể quan trọng nhưng không phải mọi yêu cầu đều có cùng kết quả

Một khách hàng gửi yêu cầu: “Tôi muốn xóa tất cả dữ liệu về tôi ngay lập tức”. Nền tảng có nhiều loại dữ liệu:

- Email được dùng cho bản tin tùy chọn.
- Hồ sơ đơn hàng đã hoàn tất.
- Chứng từ phải lưu theo nghĩa vụ cụ thể đã được xác minh.
- Nhật ký bảo mật có định danh kỹ thuật.
- Dữ liệu trong kho phân tích, queue, archive, backup và tại nhà cung cấp.

Nếu hệ thống xóa tất cả mà không kiểm tra nghĩa vụ hợp lệ, tổ chức có thể làm mất chứng từ phải giữ. Nếu từ chối toàn bộ vì “có nghĩa vụ lưu hóa đơn”, tổ chức có thể tiếp tục giữ dữ liệu bản tin không còn mục đích. **Cả hai cách đều có thể sai.**

Cách đánh giá có trách nhiệm là chia yêu cầu theo **quyền đang được thực hiện, hoạt động xử lý, tập dữ liệu, căn cứ pháp lý và ngoại lệ cụ thể**; sau đó đáp ứng phần phù hợp, giải thích phần cần giữ hoặc không thể thực hiện và cung cấp kênh xử lý tiếp theo theo quy định áp dụng.

> **Nguyên tắc trung tâm:** Ngoại lệ không phải “nút từ chối”. Ngoại lệ là một điều kiện phải được **xác minh, áp dụng hẹp, ghi nhận lý do và rà soát lại**. Phần không thuộc ngoại lệ vẫn phải được xử lý theo quyền tương ứng khi điều kiện được đáp ứng.

### 1.1. Phạm vi pháp luật

Các khung pháp luật như GDPR của Liên minh châu Âu có những quyền, điều kiện và ngoại lệ cụ thể. Luật tại Việt Nam, luật chuyên ngành, quy định có hiệu lực tại thời điểm xử lý và vai trò của các bên có thể có cấu trúc khác. Bài học **không mặc định sao chép GDPR vào mọi hệ thống ở Việt Nam**, không tuyên bố một ngoại lệ luôn hợp lệ trong mọi ngành và không thay thế đánh giá của Privacy/Legal.

Trong ví dụ luật, hãy tách ba việc:

1. **Xác định luật áp dụng:** quốc gia, thời điểm, đối tượng, vai trò tổ chức, loại dữ liệu và hoạt động xử lý.
2. **Kiểm tra điều khoản cụ thể:** quyền phát sinh khi nào, ngoại lệ có điều kiện gì, nghĩa vụ giải thích và phương thức khiếu nại ra sao.
3. **Chuyển kết luận thành kiểm soát kỹ thuật:** trường được xử lý, kho cần sửa/xóa/giữ, ai phê duyệt, bằng chứng và hạn rà soát.

Không nên dùng những nhãn như `LEGAL_EXCEPTION`, `SECURITY` hoặc `PUBLIC_INTEREST` mà không có tham chiếu và giải trình cụ thể.

## 2. Phân loại đúng các loại giới hạn

Nhiều tranh luận xuất phát từ việc gọi mọi trở ngại là “ngoại lệ”. Hãy phân biệt:

| Loại | Câu hỏi | Ví dụ | Cách xử lý |
| --- | --- | --- | --- |
| **Điều kiện phạm vi quyền** | Quyền này có áp dụng cho loại xử lý và dữ liệu cụ thể không? | Một số chế độ di chuyển dữ liệu chỉ áp dụng cho xử lý có căn cứ và cách thức xác định | Kiểm tra phạm vi quyền trước khi quyết định |
| **Ngoại lệ/hạn chế do luật** | Luật có điều khoản cho phép hoặc yêu cầu giới hạn quyền này trong tình huống này không? | Giữ một loại chứng từ theo nghĩa vụ được xác minh | Ghi rõ căn cứ, phạm vi trường và thời gian |
| **Quyền của người khác** | Việc đáp ứng có làm lộ dữ liệu hoặc ảnh hưởng quyền hợp pháp của cá nhân khác không? | Email hỗ trợ chứa thông tin riêng của khách B | Che phần của B, cân nhắc cung cấp phần của A |
| **Lợi ích hoặc nghĩa vụ cần cân bằng** | Có hoạt động xử lý hợp lệ khác tiếp tục được không? | Dữ liệu giao dịch cần cho nghĩa vụ riêng dù người dùng rút đồng ý bản tin | Tách mục đích, không giữ thừa các dữ liệu khác |
| **Vấn đề xác minh** | Đã biết người yêu cầu là đúng chủ thể hoặc đại diện hợp lệ chưa? | Người lạ yêu cầu xuất hồ sơ có địa chỉ | Xác minh tương xứng, chưa tiết lộ khi chưa đủ |
| **Khó khăn vận hành/kỹ thuật** | Có chậm, lỗi đồng bộ hoặc dữ liệu phân tán không? | Backup không thể xóa từng bản ghi ngay | Lập kế hoạch, áp dụng kiểm soát phục hồi; không tự viện thành ngoại lệ |
| **Yêu cầu có dấu hiệu lạm dụng** | Pháp luật áp dụng có điều kiện xử lý yêu cầu vô căn cứ/rõ ràng quá mức không? | Yêu cầu trùng lặp với mục tiêu gây cản trở, sau đánh giá cụ thể | Quyết định theo tiêu chí và nghĩa vụ áp dụng, không suy từ số lượng đơn thuần |

**Vấn đề nguồn lực không tự tạo ra ngoại lệ.** “Hệ thống cũ khó tìm dữ liệu”, “vendor chưa hỗ trợ API xóa” hoặc “tốn thời gian” là các rủi ro vận hành cần khắc phục; không được tự biến thành căn cứ pháp lý để từ chối.

### 2.1. Phân biệt quyền và cơ sở xử lý

Đồng ý, hợp đồng, nhiệm vụ công, nghĩa vụ pháp lý hoặc các căn cứ tương ứng theo luật áp dụng là **điều kiện xử lý**, không phải những quyền của chủ thể. Quyền của chủ thể có thể hoạt động khác nhau tùy căn cứ.

Ví dụ rút đồng ý có ý nghĩa trực tiếp đối với hoạt động dựa vào đồng ý. Nó không nhất thiết xóa mọi dữ liệu dùng cho giao dịch có căn cứ độc lập. Ngược lại, tổ chức không thể viện một nghĩa vụ lưu chứng từ để tiếp tục gửi bản tin khi người dùng đã rút đồng ý cho bản tin.

## 3. Khung ra quyết định cho từng yêu cầu

Một DSAR/DSR (Data Subject Access Request / Data Subject Request, thường dùng để chỉ các yêu cầu quyền) nên được phân tích theo đơn vị nhỏ hơn “một hồ sơ khách hàng”.

**Đơn vị đánh giá gợi ý:**

```text
(request_id, right_type, processing_activity,
 data_category_or_record, system_or_recipient)
```

Một yêu cầu xóa có thể dẫn đến nhiều kết luận: `DELETE`, `RESTRICT`, `RETAIN_WITH_JUSTIFICATION`, `REDACT`, `PROVIDE_COPY`, `NOT_APPLICABLE` hoặc `NEEDS_LEGAL_REVIEW`.

### 3.1. Sáu câu hỏi bắt buộc trước khi dùng ngoại lệ

1. **Quyền nào** đang được thực hiện, và điều kiện áp dụng của quyền theo luật nào?
2. **Dữ liệu nào** nằm trong phạm vi: nguồn, trường, bản suy luận, bản sao, bên nhận?
3. **Hoạt động và căn cứ nào** liên quan đến từng nhóm dữ liệu?
4. **Ngoại lệ cụ thể nào** được nêu trong điều khoản hoặc quy định thực sự áp dụng?
5. **Có cách đáp ứng hẹp hơn không?** Cung cấp một phần, che dữ liệu bên thứ ba, giữ chứng từ nhưng xóa dữ liệu tiếp thị, hạn chế truy cập?
6. **Quyết định được kiểm chứng và giải thích như thế nào?** Owner, Legal/Privacy, mốc rà soát và phản hồi cho chủ thể?

Chỉ khi trả lời đủ, nhóm mới nên chốt một quyết định có ảnh hưởng đến quyền của cá nhân.

### 3.2. Lưu đồ tổng quát

```mermaid
flowchart TD
    A[Nhận yêu cầu quyền chủ thể] --> B[Phân loại quyền, luật và thời hạn áp dụng]
    B --> C{Đủ căn cứ xác minh người yêu cầu?}
    C -->|Chưa| C1[Yêu cầu xác minh tối thiểu, bảo vệ dữ liệu]
    C1 --> C
    C -->|Có| D[Khám phá dữ liệu và các mục đích/bên nhận]
    D --> E[Phân rã theo quyền, tập dữ liệu và hoạt động]
    E --> F{Có giới hạn hoặc ngoại lệ cụ thể?}
    F -->|Không| G[Thực hiện quyền trong phạm vi áp dụng]
    F -->|Có thể có| H[Privacy/Legal xác minh căn cứ, tính cần và phạm vi]
    H --> I{Áp dụng hợp lệ cho phần nào?}
    I -->|Không| G
    I -->|Một phần| J[Giữ/che/hạn chế đúng phần ngoại lệ]
    I -->|Toàn phần có căn cứ| K[Quyết định giới hạn, ghi lý do]
    J --> L[Thực hiện phần còn lại]
    K --> M[Phê duyệt và phản hồi theo quy định]
    L --> M
    G --> M
    M --> N[Đối soát hệ thống, đối tác, bằng chứng]
    N --> O[Đóng yêu cầu và lịch rà soát ngoại lệ]
```

Lưu đồ minh họa phương pháp, không tự quyết định liệu một điều khoản cụ thể có hợp lệ hay không. **Thời hạn pháp lý của yêu cầu tiếp tục cần được theo dõi** trong cả giai đoạn xác minh/đánh giá; không tùy tiện dừng đồng hồ hoặc kéo dài thời hạn ngoài điều kiện luật cho phép.

## 4. Quyền truy cập: giới hạn khi có dữ liệu của người khác

Một yêu cầu truy cập có thể bao gồm dữ liệu cá nhân của người yêu cầu ở cơ sở dữ liệu, email, ticket hỗ trợ, log, bản ghi cuộc gọi, điểm suy luận hoặc tài liệu đính kèm. Tuy nhiên, tài liệu có thể chứa thông tin của **người khác** hoặc bí mật được bảo vệ.

**Ví dụ:** Khách A yêu cầu bản sao một ticket tranh chấp. Trong ticket có:

- Tên, email và lời phản ánh của A.
- Địa chỉ liên hệ của khách B vô tình xuất hiện do lỗi nhân viên.
- Ghi chú nội bộ về xử lý khiếu nại.
- Thông tin về điều tra gian lận, dữ liệu người cung cấp tin và dữ liệu kỹ thuật.

Việc tự động xuất nguyên ticket có thể làm lộ dữ liệu của B hoặc thông tin được bảo vệ. Nhưng từ chối toàn bộ chỉ vì ticket “có ghi chú nội bộ” cũng có thể quá rộng. Cần xác định **thông tin nào liên quan A, có ngoại lệ nào áp dụng, và có thể che phần cần bảo vệ không**.

### 4.1. Các phương án xử lý

| Nội dung | Cân nhắc | Quyết định có thể phù hợp nếu luật cho phép |
| --- | --- | --- |
| Dữ liệu về A | Thuộc phạm vi quyền truy cập nếu đủ điều kiện | Cung cấp bản sao hoặc mô tả phù hợp |
| Email/số điện thoại B | Dữ liệu người khác không cần thiết để đáp ứng A | Che/loại bỏ trước khi xuất |
| Ghi chú nội bộ có dữ liệu về A | Không tự loại khỏi quyền chỉ vì “nội bộ” | Rà soát từng phần và ngoại lệ cụ thể |
| Bí mật nghề nghiệp hoặc thông tin được pháp luật bảo vệ | Có thể có hạn chế hợp lệ | Phân loại có căn cứ, che phần hoặc giới hạn theo luật |
| Mã truy cập, token, secret | Xuất ra có thể gây hại bảo mật cho tổ chức/người khác | Không gửi bí mật; xem cách cung cấp thông tin cá nhân mà không lộ secret |
| Dữ liệu suy luận về A | Có thể vẫn là dữ liệu cá nhân | Không loại khỏi kiểm kê chỉ vì được tính bởi thuật toán |

Trong GDPR, Điều 15(4) có giới hạn liên quan quyền và tự do của người khác khi cung cấp bản sao; cách cân bằng và kết quả phải được đánh giá theo hoàn cảnh cụ thể. Điều này **không phải giấy phép từ chối mọi yêu cầu truy cập** khi hệ thống có bất kỳ dữ liệu nội bộ nào.

### 4.2. Quy trình redaction

1. Xác định phần dữ liệu thuộc A và các chủ thể/bên liên quan.
2. Xem có điều khoản giữ bí mật hoặc quyền của người khác cần bảo vệ không.
3. Thử **trích xuất theo trường**, tách trang hoặc che vùng thông tin thay vì từ chối tài liệu toàn bộ.
4. Kiểm tra redaction đã thực sự loại bỏ dữ liệu trong file gốc, metadata, lớp text và attachment; **tô một hình chữ nhật đen lên PDF không chắc đã xóa text bên dưới**.
5. Xem lại bản xuất như người nhận thực tế, bảo đảm không lộ dữ liệu qua tên file, URL, log hoặc danh sách đính kèm.
6. Ghi lý do và phạm vi phần được che, cung cấp giải thích phù hợp nếu được phép.

Một bản sao được che thông tin vẫn phải **có ích và có thể hiểu được** trong phạm vi quyền áp dụng; không được che đến mức nội dung thực tế bị vô hiệu hóa mà không có căn cứ.

## 5. Quyền sửa dữ liệu: phân biệt thông tin sai và dữ liệu có tranh chấp

Người dùng yêu cầu đổi ngày sinh, địa chỉ, kết quả đánh giá hoặc ghi chú về mình. Trường hợp phổ biến:

- **Thông tin thực tế sai:** có thể cần sửa sau khi xác minh.
- **Thông tin không đầy đủ:** có thể cần bổ sung hoặc ghi nhận tuyên bố của chủ thể khi quyền áp dụng.
- **Dữ liệu lịch sử đúng tại thời điểm ghi:** không phải lúc nào sửa thành giá trị mới cũng đúng.
- **Dữ liệu do một bên khác cung cấp:** cần kiểm tra nguồn, quyền sửa và trách nhiệm giữa các bên.
- **Ý kiến/chuyên môn hoặc đánh giá đang tranh chấp:** cần phân biệt đánh giá chủ quan, dữ liệu sai, quy trình khiếu nại và yêu cầu bổ sung thông tin theo luật áp dụng.

Ví dụ địa chỉ giao hàng ở đơn đã hoàn tất là **địa chỉ đã dùng tại thời điểm giao**. Nếu người mua chuyển nhà, không nhất thiết sửa chứng từ lịch sử thành địa chỉ mới; có thể cập nhật hồ sơ địa chỉ hiện tại và lưu giải thích lịch sử chính xác theo nghĩa vụ phù hợp.

Không nên lấy lý do “đã lưu trong archive” để từ chối mọi correction; nếu không thể thay bản gốc vì yêu cầu bảo toàn, có thể xem cách ghi **bản đính chính hoặc bổ sung liên kết** và hiển thị cho người có quyền.

### 5.1. Kiểm soát lan truyền sửa đổi

Với dữ liệu đã gửi sang bên nhận, việc sửa phải được đánh giá về **ai cần được thông báo hoặc cập nhật** theo luật, hợp đồng và tính cần thiết. Ví dụ địa chỉ giao hàng đang dùng phải được truyền đến bên vận chuyển đúng đơn, nhưng không cần gửi địa chỉ mới cho mọi đối tác trước đây.

Phải phân biệt:

- Sửa **dữ liệu gốc**.
- Cập nhật **bản sao đang hoạt động**.
- Ghi chú **bản ghi lịch sử không được thay đổi** vì tính toàn vẹn/điều kiện lưu giữ.
- Cung cấp **phản hồi kết quả và phần không thể sửa** với lý do phù hợp.

## 6. Quyền xóa: ngoại lệ không cho phép giữ tất cả

Quyền xóa thường tạo nhiều tình huống phải cân nhắc vì dữ liệu có thể phục vụ nhiều mục đích.

### 6.1. Những nhóm vấn đề cần đánh giá

- Dữ liệu không còn cần thiết cho mục đích ban đầu.
- Người dùng rút đồng ý và không có căn cứ xử lý độc lập phù hợp cho phần đó.
- Có nghĩa vụ lưu chứng từ hoặc hồ sơ theo quy định.
- Dữ liệu có liên quan đến xác lập, thực hiện hoặc bảo vệ yêu cầu pháp lý trong trường hợp luật cho phép.
- Dữ liệu thuộc hoạt động vì nhiệm vụ công, sức khỏe cộng đồng, nghiên cứu, lưu trữ hoặc thống kê khi pháp luật áp dụng có điều kiện giới hạn riêng.
- Dữ liệu đã được chia sẻ cho nhà cung cấp hoặc sao chép vào hệ thống phụ.
- Còn bản sao backup phục vụ phục hồi, có lịch xóa riêng.
- Dữ liệu đã được ẩn danh hóa thật sự hay chỉ bí danh hóa bằng ID vẫn liên kết được?

Ví dụ trong GDPR, Điều 17(3) nêu một số trường hợp không áp dụng quyền xóa khi xử lý cần thiết trong các điều kiện cụ thể, bao gồm một số nghĩa vụ pháp lý/nhiệm vụ công, quyền tự do biểu đạt và thông tin, lĩnh vực sức khỏe cộng đồng, mục đích lưu trữ/nghiên cứu/thống kê kèm điều kiện, và yêu cầu pháp lý. **Không được sao chép tên ngoại lệ như một checklist tự động** mà bỏ qua các điều kiện và sự cần thiết trong điều luật.

### 6.2. Ví dụ phân tích theo mục đích

| Dữ liệu | Mục đích/căn cứ cần xem xét | Khi có yêu cầu xóa | Sai lầm cần tránh |
| --- | --- | --- | --- |
| Email trong danh sách bản tin | Tiếp thị theo điều kiện áp dụng | Ngừng xử lý và xóa/giảm dữ liệu khi đủ điều kiện, kiểm tra suppression cần thiết | Giữ lại để tiếp thị vì email cũng có ở đơn hàng |
| Hồ sơ đơn hàng hoàn tất | Giao dịch và các căn cứ liên quan | Xem phần đã hết mục đích, nghĩa vụ/ngoại lệ riêng | Xóa chứng từ bắt buộc mà không rà soát |
| Chứng từ kế toán | Nghĩa vụ lưu được xác minh | Chỉ bảo toàn trường và thời hạn cần | Giữ toàn bộ dữ liệu CRM vì chứng từ phải lưu |
| Log bảo mật | Phòng ngừa/điều tra sự cố trong phạm vi được phép | Rà soát tính cần, hạn lưu, mức định danh | Coi mọi log phải giữ vô thời hạn |
| Ticket hỗ trợ đã đóng | Hỗ trợ, giải quyết tranh chấp, nghĩa vụ nếu có | Xem phần cần giữ và phần có thể xóa/ẩn danh hóa | Giữ ảnh chụp giấy tờ trong ticket mãi mãi |
| Hồ sơ trong legal hold | Bảo toàn chứng cứ thuộc phạm vi vụ việc hợp lệ | Khoanh vùng, hạn chế truy cập và rà soát khi hold kết thúc | Đặt hold lên toàn bộ khách hàng không có căn cứ |
| Số liệu tổng hợp thật sự không nhận diện | Thống kê | Xác định còn là dữ liệu cá nhân không trước khi xử lý | Gọi UUID hoặc email băm là ẩn danh |

**Quy tắc thực hành:** Retention phải gắn với **mục đích + loại dữ liệu + hệ thống + nghĩa vụ**, không gắn một nhãn “legal” cho toàn bộ tài khoản.

### 6.3. Legal hold không phải lệnh đóng băng vĩnh viễn

Một legal hold hợp lệ, khi được áp dụng, cần:

- Chỉ rõ vụ việc/cơ sở và người có thẩm quyền quyết định.
- Khoanh vùng hồ sơ, thời gian, loại trường và những bản sao cần bảo toàn.
- Hạn chế truy cập, tránh sử dụng ngoài mục đích bảo toàn.
- Có ngày/rule rà soát và cơ chế giải phóng hold.
- Sau khi giải phóng, đánh giá lại các nghĩa vụ lưu độc lập rồi thực hiện disposition.

Không tự xóa dữ liệu dưới hold; cũng không giữ các dữ liệu tiếp thị, GPS hoặc token không liên quan chỉ vì chủ thể có một hồ sơ đang tranh chấp.

## 7. Backup, archive và dữ liệu đã phát tán

Một yêu cầu xóa có thể khó thực hiện ngay trên backup bất biến, bản sao offline, kho archive hoặc tại bên nhận. **Khó về kỹ thuật không tự tạo ra ngoại lệ pháp lý.** Cần kiểm tra nghĩa vụ, rủi ro và thiết kế để bảo vệ quyền trong phạm vi thực tế cho phép.

### 7.1. Chiến lược kiểm soát vòng đời

| Vị trí | Cần kiểm tra | Biện pháp kỹ thuật/biên bản |
| --- | --- | --- |
| Database chính | Bản ghi và quan hệ liên quan | Xóa/giảm dữ liệu có kiểm soát, log tối thiểu |
| Cache và search index | Dữ liệu có thể tiếp tục hiển thị | Invalidation, cập nhật hoặc xóa theo scope |
| Queue/retry/DLQ | Payload cũ có thể tái xử lý | Lọc hoặc ngăn sử dụng, purge khi phù hợp, TTL |
| Analytics warehouse | Định danh trực tiếp/gián tiếp và bản suy luận | Truy xuất lineage, xóa/ẩn danh hóa khi đúng điều kiện |
| Bên nhận/processor | Vai trò, mục đích và nghĩa vụ hợp đồng/luật | Gửi yêu cầu phù hợp, theo dõi ACK và xác nhận thực tế |
| Archive | Hồ sơ có nghĩa vụ và thời hạn riêng | Retention schedule, hạn chế truy cập, disposition |
| Backup | Không thể thao tác từng bản ghi trong một số thiết kế | Vòng đời backup, chống truy cập thông thường, áp lại danh sách xóa sau restore |
| Client/export | Bản sao đã trả, file tải xuống | Giới hạn phát tán từ đầu; xác định phạm vi có thể kiểm soát, không hứa điều không thể xác minh |

**Ví dụ restore:** Backup ngày 01/11 chứa tài khoản của A. A yêu cầu xóa hợp lệ ngày 10/11. Nếu backup ngày 01/11 được phục hồi ngày 20/11, hệ thống cần **tái áp dụng các quyết định xóa đã có** trước khi cho phép luồng bị ảnh hưởng hoạt động trở lại, theo thiết kế được kiểm soát.

Đừng tuyên bố “đã xóa toàn bộ” nếu chỉ xóa DB chính mà bên nhận còn dữ liệu. Nhưng cũng không nên trả lời “không thể xóa vì có backup” mà không xem chiến lược retention, cách cô lập backup và hành vi khi phục hồi.

### 7.2. Sự khác nhau giữa xóa, ẩn danh hóa và bí danh hóa

- **Xóa:** loại bỏ dữ liệu trong phạm vi được xác định.
- **Ẩn danh hóa thực sự:** không còn khả năng nhận diện hợp lý theo bối cảnh và kỹ thuật liên quan; cần đánh giá nguy cơ ghép nguồn.
- **Bí danh hóa:** thay định danh trực tiếp bằng mã hoặc token nhưng vẫn có thể liên kết về cá nhân; thường **vẫn là dữ liệu cá nhân**.
- **Hạn chế xử lý:** giữ dữ liệu nhưng giới hạn một số hành động trong phạm vi quyền/điều kiện áp dụng, không đồng nghĩa xóa.

Không gọi `SHA256(email)` là dữ liệu ẩn danh chỉ vì chuỗi không có ký tự `@`: email băm có thể được đối chiếu hoặc liên kết lại.

## 8. Quyền hạn chế xử lý và quyền phản đối

Hai quyền này cần được phân biệt với xóa.

### 8.1. Hạn chế xử lý

Trong các khuôn khổ có quyền hạn chế xử lý, chủ thể có thể yêu cầu tạm giới hạn một số hoạt động trong những điều kiện được quy định, ví dụ khi có tranh chấp về tính chính xác của dữ liệu. Tổ chức cần hiểu chính xác:

- Những hoạt động nào phải tạm dừng hoặc giới hạn?
- Dữ liệu có cần được giữ để xác minh, thay vì xóa ngay không?
- Ai có quyền thay đổi trạng thái hạn chế, căn cứ và thời điểm nào?
- Hệ thống bên nhận và các tác vụ nền có tuân thủ hạn chế không?
- Có cần thông báo cho chủ thể trước khi gỡ hạn chế theo quy định áp dụng không?

**Trạng thái `RESTRICTED` trong DB không đủ** nếu worker gửi bản tin, analytics và API export vẫn đọc dữ liệu như trước.

### 8.2. Phản đối xử lý

Quyền phản đối và hậu quả pháp lý có thể khác nhau theo **căn cứ và mục đích xử lý**.

Ví dụ theo cấu trúc GDPR, phản đối việc xử lý để **tiếp thị trực tiếp** có hậu quả riêng, khác với cân nhắc phản đối một số hoạt động dựa trên nhiệm vụ công hoặc lợi ích chính đáng. Không dùng một công thức “có lý do mạnh hơn nên tiếp tục mọi tiếp thị” khi quy định áp dụng cấm cách xử lý đó.

Một bảng quyết định:

| Mục đích | Khi chủ thể phản đối | Cần tránh |
| --- | --- | --- |
| Tiếp thị trực tiếp trong khung có quyền phản đối tương ứng | Thực thi ngừng hoạt động theo yêu cầu luật | Tiếp tục gửi vì “chiến dịch đã lên lịch” |
| Hoạt động dựa trên một căn cứ có quyền phản đối có điều kiện | Kiểm tra các điều kiện, lý do và cân bằng theo luật | Bỏ qua yêu cầu vì tổ chức tự thấy có lợi ích |
| Xử lý bắt buộc bởi nghĩa vụ độc lập | Xác định nghĩa vụ, quyền và ngoại lệ thực sự | Lấy nghĩa vụ đó làm cớ tiếp tục các mục đích phụ |
| Phân tích chỉ dùng số liệu tổng hợp không nhận diện | Xác định dữ liệu còn thuộc phạm vi quyền không | Tự tuyên bố ẩn danh nếu vẫn liên kết được |

Cơ sở pháp lý của hoạt động ban đầu phải được xác định **đúng từ đầu**; không tự đổi nhãn căn cứ sau khi chủ thể phản đối hoặc rút đồng ý chỉ để tiếp tục xử lý.

## 9. Rút lại đồng ý: hiệu lực khác với xóa mọi dữ liệu

Khi xử lý dựa vào đồng ý, việc rút lại cần có hiệu lực theo quy định áp dụng đối với **các hoạt động tương lai** trong phạm vi bị rút. Trong GDPR, việc rút lại không làm mất tính hợp pháp của xử lý dựa trên đồng ý trước khi rút. Các khung pháp luật khác cần xem quy định tương ứng.

Ví dụ:

```text
10:00  Người dùng đồng ý nhận bản tin
10:10  Một email bản tin hợp lệ đã gửi
11:00  Người dùng rút đồng ý
11:01  Job gửi bản tin đang chờ phải kiểm tra trạng thái mới nhất
11:05  Dữ liệu cho vé giao dịch được đánh giá theo căn cứ độc lập
```

Không suy diễn rằng rút đồng ý bản tin đòi hoàn tác email đã gửi lúc 10:10. Tuy nhiên, không tiếp tục gửi email mới dựa trên sự đồng ý bị rút. Cần phân biệt rõ thao tác gửi, quyền yêu cầu xóa danh sách tiếp thị và bất kỳ chứng từ giao dịch còn phải lưu theo nghĩa vụ riêng.

### 9.1. Sai lầm cần tránh

- Xóa toàn bộ consent history làm mất khả năng chứng minh đã rút và dẫn đến gửi lại.
- Coi `consent=false` là lý do ngừng mọi giao dịch còn cơ sở độc lập hợp lệ.
- Sử dụng `consent=true` cho mọi mục đích, không lưu phiên bản thông báo/bằng chứng.
- Bỏ qua lựa chọn rút ở thiết bị khác hoặc từ liên kết unsubscribe.
- Dùng cache cũ để tiếp tục xử lý sau khi nguồn trạng thái đã ghi rút lại.

## 10. Quyền di chuyển dữ liệu: không phải xuất mọi hồ sơ nội bộ

**Data portability** trong một số khung pháp luật có điều kiện về **căn cứ xử lý, cách xử lý tự động và loại dữ liệu**. Đây không nhất thiết là quyền nhận toàn bộ tài liệu, nhận xét, dữ liệu dự đoán hoặc công thức thuật toán ở định dạng doanh nghiệp đang dùng.

Ví dụ theo GDPR Điều 20, quyền di chuyển có điều kiện đối với dữ liệu do chủ thể cung cấp, được xử lý bằng phương tiện tự động và dựa trên một số căn cứ cụ thể. **Không được suy ra mọi dữ liệu cá nhân đều được chuyển theo quyền này.** Quyền truy cập có phạm vi khác và có thể vẫn cần được xử lý độc lập.

| Dữ liệu | Câu hỏi kiểm tra |
| --- | --- |
| Thông tin do người dùng nhập | Có thuộc phạm vi quyền di chuyển và điều kiện xử lý không? |
| Dữ liệu được quan sát từ sử dụng dịch vụ | Luật/diễn giải áp dụng có bao gồm loại dữ liệu này không? |
| Điểm suy luận nội bộ | Có thuộc quyền di chuyển hay quyền khác, hoặc ngoại lệ nào? |
| Dữ liệu của người khác trong tập chung | Có thể tách/che để bảo vệ bên thứ ba không? |
| Lịch sử giao dịch | Có phần nào phải cung cấp theo quyền tương ứng không? |
| Metadata nghiệp vụ/secret | Có nghĩa vụ cung cấp hay cần bảo vệ quyền/bí mật riêng? |

Một cách triển khai an toàn là **export schema được duyệt theo quyền**, không dump toàn bộ database hoặc entity JPA. Có thể chọn định dạng máy đọc được, các trường cần và cơ chế truyền an toàn theo nghĩa vụ áp dụng, xác minh đích đến và chống lộ dữ liệu bên thứ ba.

## 11. Quyền liên quan quyết định tự động và profiling

Một số hệ thống tự động chấm điểm hồ sơ, phát hiện gian lận, gợi ý giá hoặc phân loại rủi ro. Các quyền và ngoại lệ liên quan **quyết định tự động** phụ thuộc điều kiện pháp lý, mức tác động lên cá nhân và loại hoạt động.

**Đừng nhầm** việc một mô hình AI tham gia hỗ trợ với mọi quyết định đều tự động hoàn toàn và có hiệu lực pháp lý giống nhau. Cần xác định:

- Hệ thống **gợi ý** hay **tự đưa ra quyết định**?
- Có con người rà soát thực chất và có quyền thay đổi kết quả không?
- Quyết định ảnh hưởng đáng kể đến quyền lợi/cơ hội của cá nhân không?
- Dữ liệu đầu vào có chính xác, cần thiết và có nguy cơ phân biệt đối xử không?
- Chủ thể có được giải thích hoặc yêu cầu xem xét lại trong trường hợp luật áp dụng không?
- Có điều kiện/ngoại lệ và biện pháp bảo vệ cụ thể nào?

Việc hệ thống dùng một số quy tắc hoặc mô hình không cho phép từ chối tất cả yêu cầu bằng câu “bí mật thuật toán”. Có thể phải cung cấp **thông tin có ý nghĩa về xử lý** trong phạm vi quyền mà vẫn bảo vệ bí mật và quyền của người khác khi pháp luật cho phép.

Với xử lý rủi ro cao, PIA/DPIA và rà soát pháp lý/kỹ thuật có thể cần thiết. Một bản giải thích chung “AI giúp tối ưu dịch vụ” là không đủ để đánh giá tính minh bạch.

## 12. Nghiên cứu, lưu trữ, thống kê và lợi ích công: không mặc nhiên miễn quyền

Một tổ chức lưu dữ liệu phục vụ nghiên cứu khoa học, lưu trữ vì lợi ích công, thống kê, y tế công cộng hoặc nhiệm vụ công có thể phải áp dụng **điều kiện và ngoại lệ đặc thù** theo luật.

Để cân nhắc cần hỏi:

1. Mục đích có được xác định thật sự là nghiên cứu/lưu trữ/thống kê theo luật, hay chỉ là tên một dashboard?
2. Điều khoản nào cho phép giới hạn **quyền nào** trong tình huống này?
3. Việc đáp ứng quyền có thực sự khiến mục tiêu bị cản trở nghiêm trọng hoặc không thể đạt theo tiêu chí luật không?
4. Có biện pháp bảo vệ và giảm dữ liệu nào được yêu cầu?
5. Có thể đáp ứng một phần hoặc cung cấp thông tin thay vì xuất/xóa cả tập không?
6. Ai phê duyệt và khi nào phải rà soát lại?

**Ví dụ:** Báo cáo số lượng người tham dự theo địa bàn có thể thực hiện từ dữ liệu tổng hợp thay vì giữ họ tên và số điện thoại vĩnh viễn. Việc nhóm gọi kho dữ liệu là “nghiên cứu” không tự tạo điều kiện lưu toàn bộ định danh và từ chối mọi yêu cầu xóa.

Trong GDPR có những điều kiện liên quan mục đích lưu trữ/nghiên cứu/thống kê và biện pháp bảo vệ (ví dụ Điều 89), nhưng **không áp dụng cơ học tên điều khoản cho mọi dữ liệu và mọi quyền**. Việc hạn chế phải dựa trên quy định cụ thể và phạm vi áp dụng.

## 13. Yêu cầu từ người đại diện, trẻ em và người dễ bị tổn thương

Yêu cầu quyền có thể do chủ thể trực tiếp gửi hoặc thông qua người đại diện hợp lệ theo luật áp dụng. Các tình huống cần thận trọng:

- Phụ huynh yêu cầu dữ liệu trẻ em.
- Người giám hộ hoặc người được ủy quyền yêu cầu hồ sơ.
- Luật sư gửi yêu cầu thay khách hàng.
- Tài khoản gia đình có nhiều người sử dụng.
- Nhân viên muốn xem hồ sơ của đồng nghiệp với tư cách “quản lý”.
- Người gửi yêu cầu đang trong tranh chấp về quyền đại diện.

Không tự mặc định người có cùng địa chỉ, số điện thoại hoặc thiết bị được xem hồ sơ của nhau. **Quyền đại diện phải được xác minh theo quy định và mục đích cụ thể**.

### 13.1. Xác minh tương xứng, không thu thêm dữ liệu quá mức

Một DSAR có thể chứa dữ liệu rất nhạy cảm. Không nên gửi bản sao cho một người chỉ vì họ biết email của chủ thể. Nhưng cũng không tự động buộc mọi người gửi ảnh hai mặt giấy tờ và ảnh selfie khi một phiên đăng nhập đã xác thực đủ cho loại yêu cầu.

Nên thiết kế:

- Mức xác minh theo **rủi ro của yêu cầu và dữ liệu sẽ tiết lộ**, không theo thói quen một mẫu chung.
- Kênh an toàn và biện pháp chống chiếm tài khoản.
- Kiểm tra người đại diện và phạm vi đại diện nếu có.
- Thời hạn lưu/đường xóa cho tài liệu dùng để xác minh.
- Cách xử lý yêu cầu khi chưa đủ xác minh mà vẫn theo dõi thời hạn và nghĩa vụ áp dụng.
- Phương án hỗ trợ người không có thiết bị số hoặc cần trợ giúp tiếp cận.

**Không lấy danh nghĩa bảo vệ dữ liệu để đặt rào cản phi lý** khiến chủ thể không thể thực hiện quyền.

## 14. Yêu cầu lặp lại, quá rộng hoặc có dấu hiệu lạm dụng

Một tổ chức có thể nhận nhiều yêu cầu từ cùng một người, ví dụ yêu cầu lại bản sao trong vài ngày, yêu cầu xuất tất cả hồ sơ của nhiều năm hoặc yêu cầu có phạm vi chưa rõ.

Phản ứng không nên là tự động đánh dấu `ABUSIVE`. Tùy luật áp dụng, có thể có quy định về yêu cầu **rõ ràng vô căn cứ hoặc quá mức**, cơ chế làm rõ phạm vi, phí hợp lý hoặc từ chối trong điều kiện nhất định. Điều kiện, nghĩa vụ chứng minh và quyết định thuộc khung pháp lý tương ứng.

### 14.1. Quy trình đánh giá

1. Kiểm tra lịch sử yêu cầu, quyền đang thực hiện và dữ liệu bị ảnh hưởng.
2. Xem chủ thể đã nhận câu trả lời đầy đủ chưa, hoặc có dữ liệu mới/sai sót chưa được xử lý.
3. Nếu yêu cầu rộng/khó hiểu, **trao đổi làm rõ** theo phương thức hợp lệ, không tự xóa khỏi hệ thống.
4. Xem công cụ hỗ trợ tìm dữ liệu, xuất theo nhóm, chia giai đoạn hoặc tự phục vụ.
5. Nếu cân nhắc phí/từ chối, yêu cầu **tiêu chí luật và phê duyệt**; không dựa vào cảm tính hay kết luận từ một chỉ số duy nhất.
6. Ghi bằng chứng phù hợp và giải thích cơ chế tiếp tục yêu cầu/khiếu nại theo nghĩa vụ.

**Nhiều yêu cầu không đồng nghĩa lạm dụng.** Người dùng có thể phải gửi lại vì tổ chức phản hồi thiếu, dữ liệu thay đổi hoặc một vấn đề chưa được sửa. Không nên phạt người dùng vì lỗi trong quy trình của chính mình.

## 15. Thời hạn xử lý, gia hạn và phản hồi

Các khuôn khổ có thể quy định **thời hạn trả lời, điều kiện gia hạn, yêu cầu phản hồi khi không thực hiện và quyền khiếu nại** khác nhau. Không ấn định “mọi yêu cầu đều phải hoàn tất trong 30 ngày” nếu chưa xác định luật áp dụng.

### 15.1. Mỗi yêu cầu nên có timeline riêng

| Mốc | Câu hỏi vận hành |
| --- | --- |
| `received_at` | Yêu cầu được nhận khi nào và từ kênh nào? |
| `applicable_rule` | Quy định nào tạo thời hạn cho loại yêu cầu? |
| `due_at` | Hạn phản hồi được tính theo quy tắc nào? |
| `identity_status` | Xác minh đã đủ chưa; ảnh hưởng hạn theo luật như thế nào? |
| `scope_clarification` | Có cần làm rõ? Những tác động hợp lệ tới timeline? |
| `review_deadline` | Khi nào Legal/Privacy phải trả kết luận cho ngoại lệ? |
| `recipient_follow_up` | Các bên nhận phải xác nhận gì, trong giới hạn nào? |
| `responded_at` | Người yêu cầu đã được trả lời đúng kênh chưa? |
| `closure_evidence` | Những hành động nào đã hoàn thành và được kiểm tra? |
| `exception_review_at` | Nghĩa vụ/hold/ngoại lệ còn hiệu lực tới khi nào? |

Trong GDPR, thời hạn phản hồi yêu cầu có cấu trúc riêng tại Điều 12(3) với các điều kiện cụ thể về gia hạn. **Đó chỉ là ví dụ về việc phải thiết kế bộ tính hạn theo luật**, không phải quy tắc mặc định cho mọi hệ thống ở Việt Nam.

### 15.2. Không đánh đồng trạng thái của job với quyền đã được thực hiện

`QUEUED_FOR_DELETION` không phải `DELETED`; `NOTICE_PREPARED` không phải `RESPONDED`; và `SENT_TO_VENDOR` không phải `VENDOR_CONFIRMED`.

Phản hồi phải trung thực về:

- Phần đã được thực hiện.
- Phần bị giới hạn và căn cứ giải thích phù hợp.
- Phần đang chờ xác minh/đối soát khi luật cho phép.
- Thời hạn và kênh liên hệ tiếp theo.
- Phương thức khiếu nại hoặc xem xét lại khi quy định yêu cầu.

Nếu luật đòi thông báo từ chối với nội dung và thời điểm nhất định, phải thực hiện đúng; không để request ở `CLOSED` nội bộ mà không gửi phản hồi.

## 16. RACI và điểm kiểm soát quyết định ngoại lệ

| Vai trò | Trách nhiệm |
| --- | --- |
| **DSAR/Privacy Operations** | Tiếp nhận, phân loại, theo dõi hạn, phối hợp và phản hồi |
| **Legal/Privacy/DPO hoặc đầu mối tương ứng** | Xác minh luật, điều kiện quyền, ngoại lệ và nội dung giải trình |
| **Data/Processing Owner** | Nêu mục đích, nhu cầu lưu hoặc sử dụng và bản đồ dữ liệu |
| **Technical Custodian** | Tìm bản ghi, thực hiện truy xuất/sửa/xóa/giới hạn tại hệ thống |
| **Security** | Xác minh, quyền truy cập, truyền an toàn, redaction và audit |
| **Records/Retention Owner** | Xác minh lịch lưu, chứng từ, archive và legal hold |
| **Vendor Management** | Phối hợp yêu cầu với bên nhận/nhà cung cấp và kiểm tra xác nhận |
| **Approver được chỉ định** | Quyết định cuối theo phân quyền tổ chức khi có ngoại lệ hoặc từ chối |
| **Audit/QA** | Kiểm tra hồ sơ quyết định và hành vi thực tế, không thay thế quyền phê duyệt |

Với yêu cầu đơn giản có thể tự động thực hiện theo rule đã phê duyệt. Nhưng **từ chối hoặc giới hạn quyền dựa trên ngoại lệ phức tạp** không nên được quyết định bởi một điều kiện `if` tự tạo mà thiếu tham chiếu và cấp duyệt phù hợp.

## 17. Hồ sơ quyết định theo từng phần dữ liệu

Một bản ghi quyết định phải đủ để người kiểm tra hiểu **phần nào được xử lý, phần nào giữ/che, lý do và khi nào rà soát lại**.

### 17.1. Ví dụ YAML quản trị

```yaml
request_id: dsr-example-017
right_type: ERASURE
subject_reference: pseudonymous-subject-ref
received_at: "2026-11-30T02:00:00Z"
applicable_law_reference: pending-legal-confirmation
request_status: UNDER_REVIEW
items:
  - data_category: newsletter_contact
    purpose_id: optional_newsletter
    decision: DELETE_IF_ELIGIBLE
    reason_reference: purpose-and-basis-review
    owner: marketing-data-owner
  - data_category: statutory_record
    purpose_id: approved-records-retention
    decision: RETAIN_PENDING_VALIDATION
    potential_exception_reference: legal-retention-review-required
    owner: records-owner
    next_review_at: null
  - data_category: support_ticket
    purpose_id: support-dispute-handling
    decision: PARTIAL_REDACTION_REVIEW
    potential_exception_reference: third-party-and-claims-review
    owner: support-data-owner
response_status: NOT_SENT
approval_status: DRAFT
```

Các giá trị `pending`, `DRAFT`, `REVIEW` là **trạng thái minh họa chưa kết luận pháp lý**. Không được lấy file này làm căn cứ giữ chứng từ thật mà chưa xác nhận điều khoản, loại dữ liệu, thời hạn và phê duyệt.

### 17.2. Nguyên tắc minimization cho audit

Không lưu nguyên bản scan giấy tờ, nội dung hồ sơ bệnh án hoặc email riêng tư trong mọi event để “có bằng chứng”. Có thể dùng tham chiếu có kiểm soát, mô tả nhóm dữ liệu, phiên bản chính sách, quyết định và kết quả thực thi. Chính hồ sơ DSAR cũng có thể chứa dữ liệu cá nhân rất nhạy cảm và cần **quyền truy cập, hạn lưu và cơ chế xóa riêng**.

## 18. Java/Spring Boot: không cho mã tự phát minh ngoại lệ

Để thực hành, giả sử ứng dụng Java 17, Spring Boot có bảng metadata về hoạt động xử lý và yêu cầu quyền. Các ví dụ sau là **lát cắt kiến trúc**, không phải mã production độc lập hay công cụ tư vấn pháp lý.

### 18.1. Mô hình quyền và quyết định

```java
public enum SubjectRight {
    ACCESS,
    RECTIFICATION,
    ERASURE,
    RESTRICTION,
    OBJECTION,
    PORTABILITY,
    WITHDRAW_CONSENT,
    AUTOMATED_DECISION_REVIEW
}

public enum ItemDecision {
    FULFILL,
    PARTIAL_FULFILL,
    RETAIN_WITH_REVIEWED_EXCEPTION,
    NOT_APPLICABLE,
    NEEDS_LEGAL_REVIEW
}
```

Các enum chỉ để phân loại thao tác. Không được coi `RETAIN_WITH_REVIEWED_EXCEPTION` là một cơ sở hợp lệ nếu không có rule và phê duyệt cụ thể.

### 18.2. Record giải trình cho một tập dữ liệu

```java
import java.time.Instant;
import java.util.UUID;

public record RightItemAssessment(
    UUID requestId,
    SubjectRight right,
    String processingActivityId,
    String dataCategory,
    ItemDecision decision,
    String exceptionLegalReference,
    String rationale,
    String approvedBy,
    Instant approvedAt,
    Instant reviewAt
) {}
```

`exceptionLegalReference` phải trỏ đến nguồn/quyết định đã được người có thẩm quyền xem xét. Chỉ có chuỗi `"security"` hoặc `"legal"` không đủ. Trường `approvedBy` và `approvedAt` là metadata, không tự xác minh liệu người phê duyệt có đúng thẩm quyền.

### 18.3. Gate kiểm tra trước khi từ chối hoặc giữ

```java
public final class RightsDecisionGuard {

    public void requireReviewedException(RightItemAssessment assessment) {
        boolean isRestrictedDecision =
            assessment.decision() == ItemDecision.PARTIAL_FULFILL
            || assessment.decision()
                == ItemDecision.RETAIN_WITH_REVIEWED_EXCEPTION;

        if (isRestrictedDecision) {
            if (assessment.exceptionLegalReference() == null
                    || assessment.exceptionLegalReference().isBlank()
                    || assessment.rationale() == null
                    || assessment.rationale().isBlank()
                    || assessment.approvedBy() == null
                    || assessment.approvedBy().isBlank()
                    || assessment.approvedAt() == null) {
                throw new IllegalStateException(
                    "Reviewed exception required before limiting a right");
            }
        }
    }
}
```

Đây là **kiểm tra độ đầy đủ metadata**, không xác nhận căn cứ thật sự đúng. Một tham chiếu có thể lỗi thời, không phù hợp hoặc bị lạm dụng; vì vậy các rule phải gắn với **phiên bản đánh giá và người được quyền phê duyệt**, có quy trình review và kiểm thử.

### 18.4. Response cho người yêu cầu không lộ chi tiết nội bộ

```java
import java.util.List;
import java.util.UUID;

public record RightItemResult(
    String dataCategory,
    String outcome,
    String explanation,
    String nextStep
) {}

public record SubjectRightsResponse(
    UUID requestId,
    String overallStatus,
    List<RightItemResult> items
) {}
```

Response có thể trình bày:

```json
{
  "requestId": "33333333-3333-4333-8333-333333333333",
  "overallStatus": "PARTIALLY_FULFILLED",
  "items": [
    {
      "dataCategory": "newsletter_contact",
      "outcome": "DELETED",
      "explanation": "Thông tin cho bản tin đã được xử lý theo yêu cầu.",
      "nextStep": "Không cần hành động thêm."
    },
    {
      "dataCategory": "statutory_record",
      "outcome": "RETAINED_WITH_REVIEWED_REASON",
      "explanation": "Một phần chứng từ cần tiếp tục được lưu trong phạm vi nghĩa vụ được xác nhận.",
      "nextStep": "Liên hệ đầu mối quyền riêng tư để được giải thích và xem xét theo quyền áp dụng."
    }
  ]
}
```

Đây là câu chữ giả định, chỉ dùng khi **kết quả và lý do đã được xác minh**. Trong trường hợp có hạn chế giải thích một số thông tin theo luật, cần cung cấp mức thông tin phù hợp mà không làm lộ bí mật của người khác hoặc dữ liệu có giới hạn cung cấp.

### 18.5. Controller lấy chủ thể từ nguồn tin cậy

```java
import java.util.UUID;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/me/rights")
public class SubjectRightsController {

    private final SubjectRightsService service;

    public SubjectRightsController(SubjectRightsService service) {
        this.service = service;
    }

    @GetMapping("/{requestId}")
    public SubjectRightsResponse getStatus(
        @PathVariable UUID requestId,
        @AuthenticationPrincipal AppPrincipal principal
    ) {
        // Service phải kiểm tra request thuộc chủ thể hoặc
        // người đại diện hợp lệ, không chỉ biết requestId.
        return service.findAuthorizedStatus(
            requestId, principal.subjectId());
    }
}
```

`SubjectRightsService` và `AppPrincipal` là kiểu giả định. **Không cho truy cập trạng thái/yêu cầu DSAR của người khác** bằng cách đoán request ID. Các endpoint gửi dữ liệu qua email, link tải file hoặc webhook cũng phải kiểm tra quyền riêng.

## 19. SQL minh họa: quyết định riêng cho từng mục dữ liệu

Một mô hình quan hệ có thể lưu yêu cầu, danh sách mục cần xử lý, kết luận theo từng phần và lịch kiểm tra ngoại lệ.

```sql
CREATE TABLE subject_right_request (
    request_id UUID PRIMARY KEY,
    subject_reference TEXT NOT NULL,
    right_type TEXT NOT NULL,
    received_at TIMESTAMPTZ NOT NULL,
    due_at TIMESTAMPTZ,
    status TEXT NOT NULL,
    applicable_rule_reference TEXT NOT NULL
);

CREATE TABLE subject_right_item (
    item_id UUID PRIMARY KEY,
    request_id UUID NOT NULL
        REFERENCES subject_right_request(request_id),
    processing_activity_id TEXT NOT NULL,
    data_category TEXT NOT NULL,
    source_system TEXT NOT NULL,
    decision TEXT NOT NULL,
    exception_reference TEXT,
    rationale TEXT,
    approved_by TEXT,
    approved_at TIMESTAMPTZ,
    next_review_at TIMESTAMPTZ
);

CREATE TABLE subject_right_action (
    action_id UUID PRIMARY KEY,
    item_id UUID NOT NULL REFERENCES subject_right_item(item_id),
    action_type TEXT NOT NULL,
    target_system TEXT NOT NULL,
    execution_status TEXT NOT NULL,
    completed_at TIMESTAMPTZ,
    result_reference TEXT
);
```

Schema là **mô hình học tập**; cần bổ sung kiểm soát trạng thái, ràng buộc decision/exception, identity, tenant, lịch sử sửa, phân quyền, encryption phù hợp, retention, audit và xử lý tranh chấp phiên bản.

### 19.1. Truy vấn tìm ngoại lệ thiếu phê duyệt

```sql
SELECT request_id, data_category, source_system, decision
FROM subject_right_item
WHERE decision IN ('RETAIN_WITH_REVIEWED_EXCEPTION',
                   'PARTIAL_FULFILL')
  AND (exception_reference IS NULL
       OR approved_by IS NULL
       OR approved_at IS NULL);
```

Truy vấn chỉ cảnh báo **metadata chưa đầy đủ**, không kết luận các trường hợp còn lại đều hợp pháp. Bằng chứng phê duyệt phải gắn với đúng phiên bản luật/quy định, phạm vi xử lý và người có thẩm quyền.

### 19.2. Truy vấn tìm hành động chưa được xác nhận

```sql
SELECT r.request_id, i.data_category,
       a.target_system, a.execution_status
FROM subject_right_request AS r
JOIN subject_right_item AS i ON i.request_id = r.request_id
JOIN subject_right_action AS a ON a.item_id = i.item_id
WHERE r.status IN ('IN_PROGRESS', 'PARTIAL')
  AND a.execution_status <> 'CONFIRMED_COMPLETE';
```

`CONFIRMED_COMPLETE` phải có ý nghĩa vận hành rõ; không được tự đặt khi mới gửi message vào queue hoặc bên nhận chưa xác nhận phần việc phải thực hiện.

## 20. Trả lời khi chỉ có thể đáp ứng một phần

**Mục tiêu giao tiếp** là giải thích **phần đã làm, phần chưa thể làm, lý do được phép thông báo, quyền tiếp theo và kênh hỏi lại**. Không dùng thông điệp chung “Yêu cầu không hợp lệ” nếu có nhiều tập dữ liệu khác nhau.

Ví dụ nội dung mẫu:

> Chúng tôi đã xử lý yêu cầu đối với dữ liệu dùng để gửi bản tin theo phạm vi nêu trong xác nhận. Một số hồ sơ giao dịch có thể phải tiếp tục được lưu theo nghĩa vụ cụ thể đã được rà soát; dữ liệu này không được dùng để gửi bản tin. Bạn có thể liên hệ kênh quyền riêng tư để biết phạm vi, thời hạn hoặc tiêu chí lưu giữ áp dụng và các cách yêu cầu xem xét theo quy định.

Bản trả lời chính thức cần thay các cụm “có thể” bằng **kết luận đã được xác minh**, diễn đạt đủ thông tin theo luật mà không làm lộ bí mật của bên khác. Khi phải nêu điều khoản, thời hạn, cơ quan khiếu nại hoặc căn cứ từ chối cụ thể, dùng tham chiếu đã được Legal/Privacy xác nhận.

### 20.1. Tình huống chưa xác minh được người yêu cầu

Không gửi ngay bản xuất dữ liệu chi tiết cho người chưa được xác minh. Có thể thông báo:

> Để bảo vệ thông tin, chúng tôi cần xác minh quyền gửi yêu cầu trước khi cung cấp bản sao dữ liệu. Vui lòng thực hiện phương thức xác minh được nêu qua kênh an toàn. Chúng tôi chỉ thu thông tin cần thiết cho việc xác minh này và xử lý theo quy định áp dụng.

Không dùng lời yêu cầu xác minh để **thu ảnh giấy tờ nhạy cảm không cần thiết**, hoặc tạo vòng lặp vô hạn khiến yêu cầu không được thực hiện.

## 21. Bốn tình huống thường bị áp dụng ngoại lệ quá rộng

### Tình huống A — “Chúng tôi phải lưu hóa đơn nên không thể xóa tài khoản”

**Vấn đề:** Nghĩa vụ lưu một tập chứng từ bị gộp thành quyền giữ mọi trường và tiếp tục mọi mục đích.

**Cách phân tích:** Xác minh đúng chứng từ và hạn, giới hạn quyền truy cập; xóa/giảm dữ liệu tiếp thị và dữ liệu không còn cần; tách tài khoản hoạt động khỏi archive chứng từ; rà soát khi hết nghĩa vụ.

### Tình huống B — “Tài liệu có email người khác nên không cho truy cập”

**Vấn đề:** Một phần dữ liệu bên thứ ba khiến tổ chức từ chối toàn bộ.

**Cách phân tích:** Xem có thể che email và phần nhận diện của người khác, cung cấp phần thuộc phạm vi quyền, giải thích lý do phần bị che khi phù hợp.

### Tình huống C — “Backup bất biến nên không xử lý quyền xóa”

**Vấn đề:** Giới hạn kiến trúc bị dùng như ngoại lệ pháp lý.

**Cách phân tích:** Xác định nghĩa vụ cụ thể, vòng đời backup, bảo vệ bản sao khỏi truy cập thông thường, chiến lược xóa khi hết vòng đời và **áp lại quyết định xóa sau restore**; đánh giá khoảng trống kỹ thuật cần khắc phục.

### Tình huống D — “Yêu cầu thứ ba trong tháng chắc chắn lạm dụng”

**Vấn đề:** Quyết định cảm tính theo số lần.

**Cách phân tích:** Xem lý do gửi lại, thay đổi dữ liệu, chất lượng câu trả lời trước, tiêu chí luật áp dụng và các phương án làm rõ/phân kỳ; không từ chối mà thiếu chứng cứ.

## 22. Trường hợp đặc biệt: quyền của người khác và bảo vệ bí mật

Đánh giá ngoại lệ không chỉ liên quan **người yêu cầu và tổ chức** mà còn quyền của người khác:

- **Dữ liệu cá nhân bên thứ ba:** trộn trong email, chat, tài liệu chung, danh sách, recording.
- **Bí mật nghề nghiệp, thông tin bảo mật theo luật:** có thể giới hạn việc tiết lộ những phần cụ thể.
- **Bí mật thương mại và quyền sở hữu trí tuệ:** có thể cần cân bằng theo quyền áp dụng, không tự gạt bỏ toàn bộ dữ liệu của chủ thể.
- **Dữ liệu phục vụ điều tra/sự cố:** có thể có điều kiện pháp lý hạn chế cung cấp trong một số trường hợp.
- **An toàn hệ thống:** không xuất mật khẩu, khóa, token hoặc thông tin cho phép chiếm quyền.

**Cách phù hợp thường là phân đoạn thông tin**: xuất những gì chủ thể có quyền biết và che phần có căn cứ cần bảo vệ. Quyền riêng tư của người khác không nên bị viện dẫn một cách trừu tượng khi tổ chức chưa thử phương án tách dữ liệu.

### 22.1. Dữ liệu về nhiều người trong một bản ghi

Một ảnh nhóm, đoạn chat có nhiều người hoặc cuộc gọi chung có thể chứa dữ liệu của nhiều chủ thể. Không mặc định người yêu cầu “sở hữu” toàn bộ bản ghi; cũng không vì vậy mà từ chối phần dữ liệu họ có quyền.

Kỹ thuật có thể gồm cắt đoạn, che khuôn mặt/thông tin liên hệ, trích xuất transcript theo phạm vi, tổng hợp hoặc cung cấp mô tả theo luật áp dụng. Cần kiểm tra redaction thực sự hiệu quả và không tái nhận diện qua metadata.

## 23. Kiểm thử quy trình ngoại lệ và thực thi phần còn lại

Một cơ chế DSAR không thể được xem là hoàn chỉnh chỉ vì có nút `Approve` và `Reject`.

### 23.1. Ma trận kiểm thử

| Tình huống | Kết quả mong muốn |
| --- | --- |
| Người chưa xác minh yêu cầu bản sao hồ sơ | Không lộ dữ liệu; đưa phương án xác minh tương xứng |
| Chủ thể yêu cầu xóa dữ liệu bản tin và chứng từ bắt buộc | Dừng/xóa phần bản tin khi đủ điều kiện; chứng từ đánh giá riêng |
| Hồ sơ có dữ liệu người thứ ba | Có quy trình redaction hoặc giải thích giới hạn hợp lệ; không tự từ chối toàn bộ |
| Yêu cầu sửa địa chỉ giao hàng đang xử lý | Cập nhật bản ghi và bên nhận đúng phạm vi |
| Hóa đơn lịch sử cần giữ nguyên giá trị cũ | Ghi rõ bản ghi lịch sử và cách đính chính phù hợp |
| Legal hold chỉ áp dụng một tập chứng cứ | Không khóa tất cả dữ liệu của chủ thể |
| Hold kết thúc | Rà soát các nghĩa vụ khác và disposition khi đủ điều kiện |
| Request lặp lại do câu trả lời trước thiếu | Không tự phân loại lạm dụng |
| Xử lý rút đồng ý bản tin | Job chờ và sender không tiếp tục dùng trạng thái cũ |
| Đối tác chưa xác nhận xóa | Không báo hoàn thành phần đó nếu nghĩa vụ đòi xác nhận |
| Backup cũ được phục hồi | Không làm sống lại dữ liệu đã được xóa hợp lệ trong hệ thống hoạt động |
| Người đại diện không đủ quyền | Không tiết lộ dữ liệu; xử lý xác minh theo luật |
| Tài liệu chứa dữ liệu sức khỏe và quyết định tự động | Rà soát điều kiện riêng và khả năng PIA/DPIA khi phù hợp |
| Code mới thêm trường nhạy cảm | Field không tự xuất vào DSAR response hoặc vendor payload |
| Request bị giới hạn một phần | Phản hồi tách phần thực hiện, phần giữ/che, lý do và kênh liên hệ |
| Hết hạn phản hồi | Cảnh báo, escalation và thủ tục theo quy định; không im lặng đóng request |

### 23.2. Unit test cho guard minh họa

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Instant;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class RightsDecisionGuardTest {

    private final RightsDecisionGuard guard =
        new RightsDecisionGuard();

    @Test
    void cannotLimitRightWithoutReviewedReason() {
        var assessment = new RightItemAssessment(
            UUID.randomUUID(),
            SubjectRight.ERASURE,
            "order-record-retention",
            "invoice",
            ItemDecision.RETAIN_WITH_REVIEWED_EXCEPTION,
            null,
            "Potential retention obligation",
            null,
            null,
            null
        );

        assertThrows(IllegalStateException.class,
            () -> guard.requireReviewedException(assessment));
    }

    @Test
    void completeMetadataPassesStructuralGuard() {
        var assessment = new RightItemAssessment(
            UUID.randomUUID(),
            SubjectRight.ERASURE,
            "order-record-retention",
            "invoice",
            ItemDecision.RETAIN_WITH_REVIEWED_EXCEPTION,
            "verified-policy-reference",
            "Records obligation reviewed for this category",
            "authorized-reviewer",
            Instant.parse("2026-11-30T02:00:00Z"),
            Instant.parse("2027-01-01T00:00:00Z")
        );

        assertDoesNotThrow(
            () -> guard.requireReviewedException(assessment));
    }
}
```

**Điểm phải nhớ:** Kiểm thử thứ hai chỉ xác nhận **đủ trường metadata về cấu trúc**, không xác nhận `verified-policy-reference` thực sự hợp lệ. Trong production phải có integration test với **policy registry, phân quyền approver, phiên bản hiệu lực và workflow thực thi**.

### 23.3. Kiểm thử kênh phản hồi

- Phản hồi chỉ đến đúng chủ thể hoặc đại diện hợp lệ.
- Email không đính kèm hồ sơ nhạy cảm không mã hóa theo cách không phù hợp.
- Link tải có phạm vi, hết hạn, chống đoán, kiểm tra quyền tại mỗi lần truy cập.
- Log/trace không lưu bản copy toàn bộ hồ sơ xuất.
- Tài liệu đã redaction không còn lớp text/metadata tiết lộ phần bị che.
- Ngôn ngữ phản hồi thể hiện rõ **phạm vi phần đáp ứng và căn cứ phần giới hạn**.
- Cơ chế khiếu nại/liên hệ hiển thị đúng theo pháp luật áp dụng.

## 24. Chỉ số vận hành và rà soát ngoại lệ

| Chỉ số | Mục đích | Lưu ý |
| --- | --- | --- |
| Tỷ lệ request có luật và hạn xử lý được xác định | Tránh dùng SLA chung sai | Có timestamp chưa chắc tính đúng hạn |
| Tỷ lệ ngoại lệ có điều khoản/lý do/approver | Kiểm soát chất lượng quyết định | Một chuỗi tham chiếu không chứng minh tính hợp pháp |
| Tỷ lệ đáp ứng một phần có giải trình rõ | Phát hiện xu hướng từ chối quá rộng | Phải kiểm tra nội dung thực tế |
| Số request chờ xác minh quá lâu | Phát hiện rào cản ảnh hưởng quyền | Không biến xác minh thành cách trì hoãn |
| Số hold/ngoại lệ quá hạn rà soát | Ngăn giữ dữ liệu vô thời hạn | Rà soát phải dẫn đến quyết định thật |
| Tỷ lệ hành động tại các hệ thống/đối tác đã xác nhận | Phát hiện lỗ hổng data lineage | ACK vận chuyển không tương đương hoàn thành xóa |
| Số bản ghi hồi sinh sau restore | Kiểm tra hiệu quả quy trình xóa | Cần thử diễn tập phục hồi |
| Tỷ lệ xuất dữ liệu đã redaction được QA | Bảo vệ người khác | Không chỉ dựa vào kiểm tra ảnh xem trước |
| Số yêu cầu bị từ chối do lý do kỹ thuật | Định vị nợ kỹ thuật cần khắc phục | Khó kỹ thuật không tự là ngoại lệ pháp lý |

**Không dùng “tỷ lệ từ chối thấp” hay “thời gian xử lý nhanh” làm chỉ số duy nhất.** Một hệ thống nhanh nhưng tiết lộ dữ liệu người khác hoặc xóa chứng từ phải lưu vẫn không đúng. Chất lượng gồm **quyết định đúng, minh bạch, đúng hạn và được thực thi trong thực tế**.

## 25. PIA/DPIA và cải tiến hệ thống để giảm ngoại lệ không cần thiết

Một **Privacy Impact Assessment (PIA)** hoặc **Data Protection Impact Assessment (DPIA)** khi được pháp luật hoặc rủi ro yêu cầu có thể xem xét:

1. Quyền của chủ thể nào dễ bị ảnh hưởng bởi kiến trúc dữ liệu?
2. Những bản sao nào không thể tìm/xóa/sửa do thiếu data lineage?
3. Có lưu dữ liệu trong cùng bảng dù mục đích và thời hạn hoàn toàn khác nhau không?
4. Nhân viên có thể xuất dữ liệu người khác khi xử lý yêu cầu truy cập không?
5. Có hệ thống AI tạo dữ liệu suy luận hoặc quyết định tự động làm tăng phạm vi yêu cầu quyền?
6. Legal hold hoặc retention exception có quản lý theo tập trường, chủ thể, vụ việc và ngày rà soát không?
7. Quy trình bên nhận, cloud, nhà thầu phụ hoặc backup có nguy cơ cản trở thực thi quyền?
8. Người dùng có thể hiểu lý do được/không được đáp ứng, và tiếp cận cơ chế khiếu nại không?
9. Có phương án giảm dữ liệu từ đầu để giảm xung đột quyền và nghĩa vụ không?
10. Owner nào chịu trách nhiệm từng rủi ro, thử nghiệm và đánh giá định kỳ?

**Privacy by Design không chỉ xây một cổng nhận yêu cầu sau khi dữ liệu đã phát tán.** Thiết kế nên cho phép phân tách mục đích, lưu hạn riêng, giới hạn trường được truyền, định danh bản sao, thiết lập quyền theo đối tượng và thực hiện các hành động quyền mà không phải giải quyết thủ công hàng trăm ngoại lệ.

## 26. Bài tập tình huống

### Bài tập 1 — Xóa tài khoản nhưng còn nghĩa vụ lưu chứng từ

**Bối cảnh:** Khách đã hủy tài khoản, rút đồng ý tiếp thị và yêu cầu xóa toàn bộ thông tin. Doanh nghiệp có chứng từ phải lưu theo nghĩa vụ đã được xác minh, còn một bản email trong chiến dịch quảng cáo.

**Yêu cầu:** Lập bảng quyết định theo dữ liệu, nêu phần xóa, phần giữ có giới hạn, owner, bằng chứng cần kiểm tra và nội dung phản hồi.

**Gợi ý:** Không dùng chứng từ làm lý do giữ email tiếp thị. Tách CRM, chứng từ, log, archive, queue và vendor; áp dụng thời hạn/nội dung nghĩa vụ cụ thể, xử lý phần bản tin và đối soát.

### Bài tập 2 — Dữ liệu người khác trong bản ghi hỗ trợ

**Bối cảnh:** Khách A yêu cầu bản sao toàn bộ trao đổi. Ticket chứa số điện thoại của khách B, tên nhân viên và đoạn đánh giá về A.

**Yêu cầu:** Chỉ ra vùng cần xem xét quyền của người khác, cách redaction và vì sao không nên tự từ chối toàn bộ.

**Gợi ý:** Xác định phần dữ liệu thuộc A, rà soát quyền/bí mật hợp lệ, che thông tin B khi cần, xem phần nội dung về A có thuộc quyền hay không, kiểm thử file xuất.

### Bài tập 3 — Yêu cầu sửa dữ liệu lịch sử

**Bối cảnh:** Người dùng muốn thay địa chỉ trong mọi hóa đơn cũ bằng địa chỉ hiện tại. Hóa đơn ghi đúng địa chỉ tại thời điểm phát hành và có yêu cầu bảo toàn chứng từ.

**Yêu cầu:** Phân biệt sửa dữ liệu hiện tại, đính chính thông tin sai và bảo toàn bản gốc; đề xuất phản hồi.

**Gợi ý:** Xem nghĩa vụ liên quan chứng từ, không sửa lịch sử đúng thành sai; cập nhật địa chỉ hiện tại và cân nhắc phụ lục/đính chính khi thực sự có sai sót theo luật.

### Bài tập 4 — Backup bất biến

**Bối cảnh:** Database chính đã xóa bản ghi theo yêu cầu. Backup bất biến 30 ngày còn dữ liệu; một bản restore từ backup được dùng trên môi trường thử nghiệm.

**Yêu cầu:** Phân tích rủi ro, nghĩa vụ và biện pháp kỹ thuật.

**Gợi ý:** Không tự coi backup là ngoại lệ; kiểm soát truy cập, vòng đời backup, chính sách sau restore và danh sách quyết định xóa; không dùng dữ liệu thực trái phạm vi trên môi trường thử nghiệm.

### Bài tập 5 — Phản đối hoạt động tiếp thị

**Bối cảnh:** Người dùng phản đối quảng cáo qua email nhưng hệ thống giữ job đã lên lịch và giải thích “còn lợi ích kinh doanh”.

**Yêu cầu:** Phân tích ranh giới giữa tiếp thị trực tiếp và các mục đích khác, trách nhiệm sender và cách kiểm chứng.

**Gợi ý:** Kiểm tra quyền theo luật áp dụng, dừng những hoạt động thuộc phạm vi phản đối, đối soát queue/vendor, không dùng lý do chung “đã lên lịch” để tiếp tục.

### Bài tập 6 — Nhà cung cấp chưa xác nhận xóa

**Bối cảnh:** DSAR đã xóa DB chính và gửi request xóa đến đối tác. Đối tác chưa ACK nhưng hệ thống báo `COMPLETED`.

**Yêu cầu:** Thiết kế trạng thái công việc và câu trả lời trung thực; nêu kiểm tra data lineage cần có.

**Gợi ý:** Tách `SENT`, `ACCEPTED`, `CONFIRMED_COMPLETE`, `FAILED`, có retry/escalation; không hứa hoàn tất khi bằng chứng chưa đủ.

### Bài tập 7 — Yêu cầu từ người đại diện

**Bối cảnh:** Một người biết email và ngày sinh của học sinh yêu cầu xuất hồ sơ, tự nhận là phụ huynh.

**Yêu cầu:** Nêu bước xác minh đại diện phù hợp, giới hạn dữ liệu cần thu để xác minh, nguy cơ khi tiết lộ sai.

**Gợi ý:** Không coi biết thông tin là có quyền; xác minh theo luật và mức rủi ro, không yêu cầu giấy tờ quá mức, bảo vệ dữ liệu trẻ em.

### Bài tập 8 — Nghiên cứu dùng dữ liệu cá nhân

**Bối cảnh:** Nhóm phân tích muốn giữ toàn bộ hồ sơ định danh vô thời hạn vì “nghiên cứu”, rồi từ chối mọi yêu cầu xóa.

**Yêu cầu:** Liệt kê điều kiện cần xác minh trước khi viện ngoại lệ và phương án ít xâm lấn hơn.

**Gợi ý:** Kiểm tra nghiên cứu có thực sự thuộc phạm vi luật, quyền nào có điều kiện giới hạn, tính cần và các biện pháp bảo vệ; ưu tiên dữ liệu tổng hợp hoặc ẩn danh hóa đúng nghĩa nếu đáp ứng mục tiêu.

## 27. Checklist trước khi đóng yêu cầu có giới hạn hoặc ngoại lệ

- [ ] Xác định đúng **quyền**, chủ thể, vai trò tổ chức, luật và thời hạn áp dụng.
- [ ] Xác minh chủ thể/người đại diện tương xứng; không thu thông tin định danh thừa.
- [ ] Đã phân rã yêu cầu theo **hoạt động, tập dữ liệu, hệ thống, bản sao và bên nhận**.
- [ ] Xác định mục đích/căn cứ độc lập cho từng nhóm dữ liệu; không dùng một nhãn chung.
- [ ] Mỗi ngoại lệ có **điều khoản/điều kiện được xác minh**, người phê duyệt và lý do cụ thể.
- [ ] Đánh giá tính cần và phạm vi hẹp; không biến ngoại lệ của một chứng từ thành quyền giữ cả tài khoản.
- [ ] Đã xem các phương án **đáp ứng một phần, redaction, hạn chế xử lý hoặc đính chính**.
- [ ] Quyền và dữ liệu của người khác được bảo vệ khi cung cấp bản sao.
- [ ] Không dùng khó khăn kỹ thuật, backup hoặc thiếu nhân sự như ngoại lệ pháp lý tự thân.
- [ ] Nếu cân nhắc yêu cầu quá mức/vô căn cứ, đã kiểm tra tiêu chí luật và bằng chứng; không từ chối cảm tính.
- [ ] Có kế hoạch giữ/xóa theo retention và rà soát giải phóng legal hold, nếu có.
- [ ] Queue, log, archive, analytics, backup, bên nhận và nhà thầu phụ đã được xem xét đúng phạm vi.
- [ ] Các hành động kỹ thuật được xác nhận thật, không đánh đồng queued với completed.
- [ ] Dữ liệu đã xóa không bị hồi sinh sau restore/replication.
- [ ] Phản hồi đúng người, đúng kênh, đúng hạn và giải thích phần thực hiện/giới hạn theo nghĩa vụ áp dụng.
- [ ] Hướng dẫn kênh yêu cầu thêm hoặc khiếu nại/xem xét lại khi quy định yêu cầu.
- [ ] Hồ sơ quyết định/audit được tối thiểu hóa, bảo vệ và có hạn lưu riêng.
- [ ] Trường hợp phức tạp hoặc rủi ro cao đã có Legal/Privacy và PIA/DPIA khi cần.
- [ ] Có trigger rà soát ngoại lệ khi thời hạn, vụ việc, mục đích hoặc quy định thay đổi.

## 28. Tổng kết

1. **Quyền của chủ thể không phải lúc nào cũng tuyệt đối**, nhưng giới hạn hoặc ngoại lệ chỉ được áp dụng khi **quy định và điều kiện cụ thể** cho phép.
2. **Không từ chối toàn bộ vì chỉ một phần có ngoại lệ.** Phân rã theo quyền, mục đích, trường dữ liệu và hệ thống; đáp ứng phần còn lại.
3. **Quyền của người khác, chứng từ pháp lý, nghiên cứu, nhiệm vụ công và dữ liệu nhạy cảm** đều cần cân nhắc có căn cứ và trong phạm vi hẹp, không phải danh sách lý do từ chối mặc định.
4. **Backup, thiếu công cụ và dữ liệu phân tán là bài toán thiết kế vận hành**, không tự tạo ngoại lệ pháp lý; cần data lineage, retention và kiểm soát khôi phục.
5. **Thực thi và minh bạch phải đi đôi:** trả lời đúng thời hạn, nêu kết quả và lý do được phép, kiểm chứng bên nhận và lưu bằng chứng tối thiểu.
6. **Privacy by Design giảm xung đột về sau:** tách dữ liệu theo mục đích, tối thiểu hóa thu/đưa ra ngoài, quản lý thời hạn và lập sẵn workflow quyền của chủ thể.

> **Câu hỏi cần đặt trước mọi quyết định hạn chế quyền:** “Quy định nào cho phép giới hạn *quyền này* đối với *tập dữ liệu này*, vì *mục đích và hoàn cảnh này*; có thể thực hiện **phần còn lại** mà vẫn bảo vệ nghĩa vụ và quyền của người khác không; ai đã phê duyệt, khi nào phải rà soát và người yêu cầu sẽ được giải thích ra sao?”
