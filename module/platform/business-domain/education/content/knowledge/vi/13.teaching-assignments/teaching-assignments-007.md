# Thay giảng viên giữa kỳ và bàn giao trách nhiệm

> **Trọng tâm bài học:** Phân tích việc thay giảng viên như một chuyển giao trách nhiệm có phạm vi, mốc hiệu lực và bằng chứng tiếp nhận, không phải thao tác đổi tên trên lớp học phần. **Nguyên tắc cốt lõi:** Bảo toàn người đã thực hiện công việc, lần đăng ký và lần thi; chỉ chuyển quyền cùng công việc đúng quyết định, đúng cơ sở đào tạo và phiên bản chính sách áp dụng.

## Mục tiêu học tập

- Phân biệt thay phân công dạy chính với chuyển việc chấm bài, phúc khảo và quyền quyết định điểm.
- Xác định người chịu trách nhiệm tại mốc chuyển giao mà không sửa lịch sử buổi học đã diễn ra.
- Lập gói bàn giao có số lượng hồ sơ, người nhận, hạn xử lý và ngoại lệ kiểm chứng được.
- Đối chiếu khối lượng đã xác nhận với khối lượng còn dự kiến, kể cả buổi dạy bù.
- Thiết kế tiêu chí nghiệm thu bảo toàn đăng ký, chương trình theo khóa và hồ sơ đánh giá khi đổi giảng viên.

## 1. Vấn đề nghiệp vụ cần giải quyết

Thay giảng viên giữa kỳ không chỉ là đổi tên trên lịch học. Cơ sở đào tạo phải duy trì việc dạy và học, xác định ai được quyết định từng việc từ thời điểm nào, đồng thời giữ được bằng chứng về những gì đã diễn ra trước khi thay đổi.

Một yêu cầu như “từ tuần sau thầy Bình dạy thay cô An” còn thiếu nhiều thông tin:

- Thay toàn bộ hay chỉ một phần công việc của lớp học phần?
- Ai dạy các buổi còn lại và các buổi trước đây chưa thực hiện?
- Ai chấm bài đã nộp, giải quyết điểm chưa hoàn tất và tiếp nhận phúc khảo?
- Ai chịu trách nhiệm công bố thông tin cho người học?
- Quyền của giảng viên cũ hết ngay hay còn một phạm vi xử lý chuyển tiếp?
- Khối lượng giảng dạy được tính theo phân công mới hay theo buổi thực tế đã thực hiện?

Mục tiêu của phân tích nghiệp vụ là làm cho mỗi câu hỏi có câu trả lời kiểm chứng được. Không được để “giảng viên mới chịu trách nhiệm tất cả” trở thành lý do xóa lịch sử, thay đổi cách tính điểm hoặc bỏ sót công việc đang dang dở.

Bài này thuộc phạm vi quản lý đào tạo của **BUSINESS_DOMAIN_EDUCATION**, tập trung vào liên hệ giữa phân công giảng dạy, tổ chức lớp, lịch học, đánh giá và quyền xử lý hồ sơ học tập. Các nguyên tắc BA cơ bản không được trình bày lại.

> Mọi mã cơ sở, chính sách, con số và thời hạn trong tình huống dưới đây đều là dữ liệu học tập giả định. Chúng không mô tả quy định của một trường thật và không phải quy định áp dụng chung cho giáo dục đại học.

## 2. Xác định đúng đối tượng được thay đổi

### 2.1. Phân biệt học phần, lớp học phần và các lần tham gia

| Đối tượng | Ý nghĩa trong nghiệp vụ | Khi thay giảng viên |
|---|---|---|
| Học phần | Đơn vị kiến thức trong chương trình, có mã, tín chỉ và phiên bản đề cương | Không tự sinh học phần mới hoặc đổi mã học phần |
| Lớp học phần | Một lần tổ chức giảng dạy học phần trong một kỳ, có lịch, người học và phân công cụ thể | Thường là phạm vi trực tiếp của quyết định thay người |
| Kỳ học | Khoảng tổ chức hoạt động học tập của cơ sở đào tạo | Dùng để giới hạn phân công và kiểm tra lịch, khối lượng |
| Lần đăng ký | Hồ sơ một người học đăng ký một lớp học phần, gồm trạng thái và quan hệ với kế hoạch học tập | Không tạo lại chỉ vì người dạy thay đổi |
| Lần thi | Một lần người học tham gia hoặc được ghi nhận dự thi theo quy trình đánh giá | Không đồng nhất với lớp học phần hoặc với một lần đăng ký |
| Phân công giảng dạy | Quan hệ giữa giảng viên, lớp học phần, vai trò, phạm vi và thời gian hiệu lực | Là hồ sơ cần kết thúc, bổ sung hoặc thay thế có kiểm soát |
| Buổi học thực tế | Việc đã diễn ra: ai dạy, nội dung nào, thời lượng bao nhiêu | Giữ nguyên người thực hiện, kể cả sau ngày thay giảng viên |

Ví dụ: học phần Cơ sở dữ liệu có lớp lý thuyết CSDL-01 và hai nhóm thực hành TH-A, TH-B. Quyết định thay giảng viên lớp CSDL-01 không mặc nhiên thay người phụ trách hai nhóm thực hành nếu các nhóm có phân công riêng.

Cần chốt cơ sở đào tạo đang quản lý “nhóm thực hành” như một thành phần của lớp hay một lớp học phần riêng. Dù cách tổ chức dữ liệu khác nhau, phạm vi quyết định phải gọi đúng mã đối tượng, không suy từ tên môn học.

### 2.2. Chương trình áp dụng vẫn theo người học và khóa đào tạo

Một lớp học phần có thể tiếp nhận người học thuộc nhiều khóa hoặc chương trình. Việc thay người dạy không phải căn cứ để áp một chương trình mới cho toàn bộ danh sách lớp.

Các thông tin cần tiếp tục được bảo toàn:

- Chương trình, phiên bản chương trình áp dụng cho từng người học hoặc khóa.
- Học phần mà lần đăng ký đang đáp ứng trong chương trình đó.
- Kết quả kiểm tra tiên quyết, học trước hoặc điều kiện đăng ký đã được ghi nhận.
- Quan hệ của lần đăng ký hiện tại với các lần học lại trước đó.
- Quyết định công nhận tín chỉ, miễn học hoặc miễn một thành phần đánh giá, nếu có.

Nếu cần rà soát một sai sót học vụ phát hiện trong lúc bàn giao, phải mở hồ sơ xử lý riêng theo đúng chính sách của cơ sở. Không gộp việc hủy đăng ký hoặc thu hồi công nhận tín chỉ vào thao tác thay giảng viên.

## 3. Chốt căn cứ chính sách trước khi thiết kế quy trình

Không có một bộ quy tắc thay giảng viên dùng cho mọi cơ sở đào tạo. Khi phân tích một trường thật, cần xác định ít nhất:

| Nội dung cần làm rõ | Câu hỏi phải trả lời |
|---|---|
| Phạm vi áp dụng | Cơ sở, đơn vị đào tạo, hệ đào tạo, kỳ học nào? |
| Phiên bản chính sách | Quy định nào có hiệu lực cho quyết định này? Có điều khoản chuyển tiếp không? |
| Thẩm quyền | Ai đề xuất, ai duyệt người thay, ai duyệt lịch và ai duyệt quyền xử lý điểm? |
| Điều kiện người thay | Chuyên môn, năng lực phụ trách, tải công việc và các điều kiện nội bộ nào cần kiểm chứng? |
| Điều kiện đánh giá | Đề cương và phương án đánh giá nào đã được duyệt cho lớp/người học? |
| Tình huống khẩn cấp | Ai được cho phép tạm thời, trong phạm vi nào, và cần hoàn thiện hồ sơ gì? |
| Bàn giao không đầy đủ | Ai được tiếp nhận với ngoại lệ, ai chịu trách nhiệm xử lý phần thiếu? |
| Khối lượng và chi trả | Cách xác nhận buổi thực tế, dạy bù, chấm thi và khoản điều chỉnh nào được phép? |

Cần phân biệt **ngày ký**, **ngày có hiệu lực**, **ngày ghi nhận vào hệ thống** và **ngày thông báo**. Bốn mốc này có thể khác nhau. Nếu ghi nhận chậm, lịch sử vẫn phải thể hiện ai đã dạy và ai đã phê duyệt; không “lùi ngày” dữ liệu để che khuất việc phê duyệt muộn.

Nếu chính sách thay đổi giữa kỳ, không tự chọn bản mới nhất để áp cho mọi việc. Hồ sơ phải thể hiện điều khoản nào quyết định phiên bản áp dụng cho phân công, đánh giá và xử lý điểm.

## 4. Bàn giao trách nhiệm theo từng phạm vi, không theo một nhãn chung

### 4.1. Các phạm vi thường phải tách riêng

| Phạm vi | Cần quyết định khi bàn giao | Điều không được mặc nhiên suy ra |
|---|---|---|
| Dạy các buổi tương lai | Ai dạy, từ buổi nào, theo lịch nào? | Người mới đã dạy các buổi quá khứ |
| Dạy bù buổi còn thiếu | Buổi gốc nào chưa hoàn thành, ai dạy bù, lịch nào đã duyệt? | Buổi chưa dạy là khối lượng đã hoàn thành của người cũ |
| Nội dung và tiến độ | Phần nào đã dạy, chưa dạy, người học cần hỗ trợ gì? | Đã qua tuần học nghĩa là đã hoàn thành nội dung |
| Bài tập đang mở | Ai trả lời câu hỏi, chấm, phản hồi và xử lý nộp muộn? | Đổi giảng viên cho phép đổi hạn nộp tùy ý |
| Bài đã chấm/công bố | Ai quản lý hồ sơ và ai có quyền sửa khi có căn cứ? | Người mới được ghi đè điểm đã công bố |
| Thi và đánh giá cuối kỳ | Ai ra đề, duyệt đề, coi thi, chấm, tổng hợp? | Người dạy thay tự động nhận mọi vai trò thi |
| Phúc khảo | Ai tiếp nhận, ai thẩm định/chấm lại, ai duyệt kết quả? | Người tiếp nhận bàn giao đồng thời là người được duyệt phúc khảo |
| Hồ sơ và liên lạc | Ai công bố thông tin, trả lời thắc mắc, lưu chứng cứ? | Chỉ cần gửi một tin nhắn là đã bàn giao xong |

“Chủ nhiệm lớp học phần”, “người dạy”, “người nhập điểm” và “người duyệt điểm” có thể là các vai trò khác nhau. Phân tích phải dùng tên vai trò thực tế của cơ sở, kèm quyền và phạm vi tương ứng.

### 4.2. Tách người điều phối khỏi người quyết định chuyên môn

Người tiếp quản lớp có thể chịu trách nhiệm theo dõi việc hoàn tất điểm, nhưng chưa chắc được tự quyết mọi điểm đang chờ. Ví dụ:

- Bài tập chưa chấm được giao cho giảng viên mới theo rubric đã duyệt.
- Kết quả đã công bố chỉ được điều chỉnh qua quy trình sửa điểm.
- Đơn phúc khảo đã tiếp nhận được chuyển cho người có thẩm quyền theo chính sách phúc khảo.
- Quyết định xử lý vắng thi thuộc đúng đầu mối học vụ, không tự biến thành điểm không khi bàn giao.
- Miễn một thành phần đánh giá vẫn dựa trên quyết định đã phê duyệt, không dựa trên lời xác nhận miệng của người dạy mới.

Mỗi đầu việc cần có một đầu mối chịu trách nhiệm chính, người thực hiện, hạn hoàn tất và trạng thái. Nếu thực sự cần đồng phụ trách, phải nêu rõ phạm vi của từng người; “cả hai cùng chịu trách nhiệm” mà không phân việc là một khoảng trống quản lý.

## 5. Quản lý thời điểm hiệu lực và khoảng chuyển tiếp

### 5.1. Không sửa đè phân công cũ

Ví dụ, với cùng vai trò dạy chính của lớp CSDL-01:

- Cô An phụ trách trước 00:00 ngày 18/10/2027.
- Thầy Bình phụ trách từ 00:00 ngày 18/10/2027.
- Múi giờ nghiệp vụ của cơ sở giả định: Asia/Ho_Chi_Minh.

Có thể mô tả các khoảng bằng quy ước đầu bao gồm, cuối không bao gồm:

```text
Phân công An:   [bắt đầu kỳ, 2027-10-18 00:00)
Phân công Bình: [2027-10-18 00:00, kết thúc phạm vi được duyệt)
```

Quy ước này giúp xác định người phụ trách tại đúng mốc cắt. Với cơ sở quản lý theo buổi thay vì theo ngày, quyết định phải chỉ rõ buổi cuối của người cũ và buổi đầu của người mới.

Không được dùng ngày cập nhật cơ sở dữ liệu thay cho ngày hiệu lực. Cũng không được suy người dạy thực tế chỉ bằng cách tra giảng viên đang phụ trách lớp ở hiện tại.

### 5.2. Chuyển tiếp có phạm vi khác với phân công dạy chính

Cô An có thể thôi dạy chính từ 18/10 nhưng còn nhiệm vụ cung cấp giải trình cho hai hồ sơ phúc khảo đến 25/10. Đây là một phạm vi công việc chuyển tiếp riêng, không phải hai người cùng dạy chính toàn bộ lớp.

Hồ sơ cần thể hiện:

1. Phạm vi được giữ lại.
2. Danh sách công việc hoặc hồ sơ được truy cập.
3. Người tiếp nhận kết quả.
4. Thời hạn kết thúc.
5. Cách xử lý nếu người cũ không thể tiếp tục.

Nếu mô hình đồng giảng cho phép hai người cùng tham gia một buổi, phải ghi rõ phần nội dung/thời lượng và quy tắc tính khối lượng. Không áp quy tắc “không được chồng lấn” một cách máy móc cho mọi vai trò, nhưng mọi phần chồng lấn phải có ý nghĩa và căn cứ phê duyệt.

### 5.3. Thay đổi sau khi quyết định đã được duyệt

Có thể xảy ra hai đề xuất thay thế đồng thời hoặc một lịch học bị đổi sau khi đã kiểm tra người thay. Trước khi kích hoạt, cần kiểm tra lại phiên bản phân công và lịch đang có hiệu lực.

Nếu một quyết định khác đã được áp dụng:

- Không tự ghi đè chỉ vì đề xuất này được nhập sau.
- Xác định quyết định nào thay thế hoặc hủy quyết định nào.
- Kiểm tra lại lịch, khối lượng và các đầu việc đã giao.
- Chỉ thông báo lại phần thay đổi có hiệu lực, tránh để người học nhận hai danh sách giảng viên mâu thuẫn.

## 6. Quy trình nghiệp vụ từ đề xuất đến kết thúc bàn giao

```mermaid
flowchart TD
    A["Đề xuất: lớp, vai trò, mốc thay người"] --> B["Đối chiếu chính sách và phân công hiện hành"]
    B --> C{"Người thay và lịch đáp ứng điều kiện?"}
    C -->|Chưa đạt| D["Bổ sung hồ sơ hoặc điều chỉnh phương án"]
    D --> B
    C -->|Đạt| E["Lập gói bàn giao và phân việc tồn đọng"]
    E --> F{"Đúng thẩm quyền phê duyệt?"}
    F -->|Chưa| D
    F -->|Có| G["Đối chiếu tiếp nhận và ngoại lệ"]
    G --> H{"Đủ điều kiện vận hành?"}
    H -->|Chưa| I["Xin phương án tạm thời có kiểm soát"]
    I --> G
    H -->|Đủ| J["Kích hoạt đúng mốc, cập nhật quyền và thông báo"]
    J --> K["Kiểm tra đồng bộ và người nhận từng việc"]
    K --> L{"Đủ bằng chứng nghiệm thu bàn giao?"}
    L -->|Chưa| K
    L -->|Đủ| M["Đóng bàn giao, tiếp tục theo dõi hồ sơ học vụ riêng"]
```

Sơ đồ phân biệt duyệt quyết định, đủ điều kiện vận hành và đóng bàn giao. Nếu đề xuất bị từ chối hoặc bị hủy, kết thúc đề xuất theo quyết định tương ứng, không đi tiếp sang kích hoạt phân công; hồ sơ thi và phúc khảo đã có vẫn giữ vòng đời riêng.

### Bước 1: Xác định nhu cầu và phạm vi

Ghi nhận lý do theo mức cần thiết cho quản lý: nghỉ dài ngày, điều chuyển, không thể tiếp tục, điều chỉnh tổ chức hoặc lý do đã được đơn vị có thẩm quyền xác nhận.

Không đưa chi tiết sức khỏe, nhân sự hoặc hồ sơ nội bộ không cần thiết vào thông báo cho người học. Trong hồ sơ quản lý có thể dùng mã lý do và tài liệu hạn chế truy cập.

Đề xuất phải chỉ rõ lớp, vai trò, buổi/mốc chuyển giao, người dự kiến tiếp nhận và các thành phần không thay đổi.

### Bước 2: Kiểm tra khả năng tiếp nhận

Kiểm tra theo chính sách áp dụng:

- Người thay đáp ứng điều kiện phụ trách học phần và thành phần giảng dạy được giao.
- Không xung đột với lịch giảng, lịch thi hoặc nhiệm vụ khác có ràng buộc.
- Có thể thực hiện phần nội dung còn lại và phần dạy bù.
- Khối lượng sau điều chỉnh nằm trong phạm vi được duyệt hoặc có quyết định ngoại lệ.
- Việc thay người không làm mất giảng viên bắt buộc cho nhóm thực hành, phòng thí nghiệm hoặc hoạt động chuyên biệt.
- Công cụ giảng dạy và quyền truy cập cần thiết có thể được cấp đúng hạn.

Kiểm tra lịch phải tính đến tuần học, buổi học bù, cơ sở/phòng học và các ràng buộc di chuyển do cơ sở quy định, không chỉ so hai tên thứ trong tuần.

### Bước 3: Lập phương án tiếp tục giảng dạy và đánh giá

Đối chiếu đề cương được duyệt với tiến độ thực tế. Lập danh sách:

- Nội dung đã dạy và chứng cứ.
- Nội dung chưa dạy hoặc cần củng cố.
- Buổi thiếu, buổi đã đổi, buổi dự kiến dạy bù.
- Bài tập, bài thi, điểm hoặc đơn đề nghị đang chờ xử lý.
- Việc đã có quyết định nhưng chưa hoàn tất trên hệ thống.

Thay giảng viên không tự động cho phép giảm nội dung, đổi chuẩn đầu ra, đổi trọng số hoặc thay hình thức thi. Nếu cần thay phương án đánh giá, phải tách thành yêu cầu thay đổi học vụ có thẩm quyền và quy tắc chuyển tiếp riêng.

### Bước 4: Phê duyệt quyết định và phương án chuyển tiếp

Hồ sơ phê duyệt cần gắn:

- Người cũ, người mới, vai trò và phạm vi.
- Mốc hiệu lực.
- Căn cứ chính sách và phiên bản.
- Phân công xử lý tồn đọng.
- Người duyệt theo từng loại quyền.
- Điều kiện phải hoàn thành trước khi người mới bắt đầu.

Việc duyệt người thay không đồng nghĩa duyệt lịch mới, phương án đánh giá mới hay quyền sửa điểm. Nếu các quyết định được quản lý riêng, phải dẫn chiếu trạng thái của từng quyết định.

### Bước 5: Bàn giao và tiếp nhận có đối chiếu

Người nhận kiểm tra danh mục hồ sơ, số lượng, khả năng mở tài liệu và các ngoại lệ. “Đã gửi thư mục” chưa chứng minh được rằng tài liệu đủ, đúng phiên bản và truy cập được.

Có thể tiếp nhận theo hai mức nếu chính sách cho phép:

- **Đủ điều kiện vận hành:** đủ thông tin để tiếp tục dạy, liên lạc và xử lý các việc đến hạn.
- **Hoàn tất bàn giao:** mọi mục đã được kiểm tra, hoặc phần thiếu đã có chủ sở hữu, quyết định xử lý và bằng chứng kết thúc.

Nếu thiếu dữ liệu trọng yếu, không ký xác nhận “đủ” chỉ để kịp ngày bắt đầu. Đơn vị có thẩm quyền phải chọn phương án tạm thời cụ thể.

### Bước 6: Kích hoạt phân công và thông báo

Khi điều kiện hiệu lực được đáp ứng:

- Cập nhật lịch và đầu mối lớp theo quyết định.
- Cấp quyền người mới, thu hẹp hoặc thu hồi quyền người cũ theo phạm vi chuyển tiếp.
- Thông báo cho người học về người phụ trách, mốc áp dụng, kênh liên lạc và phần lịch thực sự thay đổi.
- Đồng bộ các nơi sử dụng thông tin phân công: cổng đào tạo, LMS, danh sách lớp, đầu mối thi.
- Đối chiếu trường hợp một nơi đã cập nhật nhưng nơi khác chưa cập nhật.

Nếu cấp quyền LMS thất bại, ghi nhận việc chưa hoàn tất và đầu mối xử lý. Không thông báo “bàn giao hoàn tất” khi người mới chưa thể tiếp cận hồ sơ cần dùng.

### Bước 7: Theo dõi sau bàn giao và đóng hồ sơ

Đối chiếu buổi đầu tiên sau chuyển giao, tiến độ chấm bài, thông tin đến người học và các ngoại lệ. Đóng hồ sơ khi các tiêu chí bàn giao được đáp ứng, không nhất thiết đợi kết thúc cả kỳ.

Một đơn phúc khảo có thể tiếp tục theo vòng đời riêng sau khi hồ sơ thay giảng viên đã đóng, nếu việc chuyển trách nhiệm đã được xác nhận và có liên kết theo dõi. Ngược lại, không đóng bàn giao nếu đơn vẫn chưa có người nhận xử lý.

## 7. Gói bàn giao tối thiểu cần kiểm chứng

| Nhóm hồ sơ | Nội dung cần có | Dấu hiệu chưa đủ |
|---|---|---|
| Nhận diện lớp | Mã học phần, phiên bản đề cương, mã lớp, kỳ, nhóm liên quan | Chỉ ghi tên môn, không biết lớp nào |
| Người học | Danh sách có mốc chốt, trạng thái lần đăng ký và các trường hợp đặc biệt cần xử lý | Tệp danh sách cũ không biết đã rút học phần hay chưa |
| Tiến độ dạy | Buổi đã dạy, người dạy thực tế, nội dung, thời lượng, buổi thiếu | Chỉ có số tuần đã trôi qua |
| Học liệu | Tài liệu đúng phiên bản, phạm vi được phép sử dụng và quyền truy cập | Chỉ có đường dẫn cá nhân người nhận không mở được |
| Đánh giá | Đề bài, hạn nộp, rubric, trọng số, bài đã nhận, trạng thái chấm | Có bảng điểm nhưng thiếu căn cứ chấm |
| Điểm và kết quả | Điểm nháp, điểm đã duyệt/công bố, lịch sử điều chỉnh, tình trạng vắng thi | Trộn điểm nháp và điểm chính thức vào một cột |
| Công việc đang mở | Mã hồ sơ, người nhận, hạn, bước tiếp theo và quyết định đã có | Ghi “còn vài em cần xử lý” |
| Lịch tương lai | Buổi còn lại, buổi bù, phòng, giảng viên, trạng thái duyệt | Có buổi dạy bù chưa được kiểm tra trùng lịch |
| Xác nhận | Ai giao, ai nhận, thời điểm, danh sách thiếu và người duyệt ngoại lệ | Chỉ có một dấu “đã nhận” không gắn phạm vi |

Điểm, bài làm và thông tin cá nhân chỉ được chuyển qua kênh được cơ sở cho phép, theo phạm vi công việc. Không chia sẻ mật khẩu của người cũ để giải quyết nhanh việc truy cập.

Đề thi chưa sử dụng cần được quản lý theo quyền riêng. Được dạy lớp không có nghĩa được nhận toàn bộ ngân hàng đề hoặc hồ sơ của các lớp khác.

Nếu người cũ không thể tham gia, người được đơn vị chỉ định tiếp nhận phải lập biên bản kiểm kê, nêu rõ nguồn dữ liệu và khoảng thiếu. Không tạo chữ ký hoặc xác nhận thay cho người vắng mặt.

## 8. Sản phẩm mẫu: thay giảng viên CSDL-01 từ đề xuất đến nghiệm thu

### 8.1. Dữ kiện và chính sách giả định

Cơ sở đào tạo giả định **CSĐT Minh Học**, mã MH, tổ chức kỳ **HK1-2027-2028**. Các mốc dưới đây dùng múi giờ Asia/Ho_Chi_Minh.

| Dữ kiện | Giá trị |
|---|---|
| Học phần | CSDL210, Cơ sở dữ liệu, 3 tín chỉ |
| Lớp học phần | CSDL-01 |
| Chương trình của nhóm người học trong tình huống | CT-CNTT-K2026, phiên bản 1.2 |
| Phương án đánh giá đã duyệt | DG-CSDL210-K2026-1.2: bài tập 20%, giữa kỳ 30%, cuối kỳ 50% |
| Phân công ban đầu | Cô An dạy chính 45 tiết trong 15 tuần, mỗi tuần 3 tiết |
| Mốc thay người | Thầy Bình dạy chính từ 18/10/2027, bắt đầu tuần 7 |
| Danh sách lớp | 40 lần đăng ký đang học, sức chứa 40; có 3 người trong danh sách chờ |
| Thực hành | TH-A và TH-B có người phụ trách riêng, không thuộc phạm vi thay người lần này |

Các quy tắc của tình huống được đặt tại **MH-QĐGD-2027.1**, áp dụng cho kỳ nêu trên:

1. Trưởng bộ môn đề xuất; Phòng đào tạo phê duyệt phân công thay thế và các thay đổi lịch thuộc phạm vi quản lý.
2. Người thay phải có xác nhận đủ điều kiện phụ trách học phần và không trùng các buổi được giao.
3. Quyết định thay người không thay phương án đánh giá DG-CSDL210-K2026-1.2.
4. Điểm đã công bố không được sửa trực tiếp bằng quyền nhập điểm thông thường.
5. Phúc khảo giữa kỳ do người thẩm định được chỉ định giải quyết; người đã chấm bài không tự phê duyệt kết quả phúc khảo của chính bài đó.
6. Khối lượng dạy trong ví dụ tính theo tiết thực tế đã được xác nhận. Chấm bài và công việc đánh giá được theo dõi riêng, không quy đổi thêm vào 45 tiết ở đây.
7. Giai đoạn bổ sung đăng ký đã đóng. Việc đổi giảng viên không mở lại đăng ký và không tự chuyển người trong danh sách chờ vào lớp.
8. Cô An được cung cấp giải trình cho các hồ sơ được nêu đích danh đến hết 25/10; ngoài phạm vi đó, quyền lớp của cô được kết thúc theo mốc thay người.
9. Việc sửa điểm và công bố kết quả phúc khảo cần quyết định của đầu mối được quy định trong quy trình đánh giá của MH; phân công dạy chính không thay thế quyết định đó.

Đây là bộ giả định để giải bài, không phải mẫu quy chế để áp dụng nguyên xi cho trường khác.

### 8.2. Hiện trạng tại thời điểm chuẩn bị bàn giao

Bản đối chiếu ngày 17/10 tổng hợp được:

- Tuần 1–6 theo kế hoạch có 18 tiết. Cô An thực dạy 15 tiết, đã xác nhận.
- Một buổi 3 tiết ngày 14/10 chưa thực hiện và chưa có khối lượng được xác nhận.
- Tuần 7–15 còn 27 tiết theo lịch.
- Có 8 nhóm bài tập, mỗi nhóm 5 người. Năm nhóm đã chấm và trả kết quả, ba nhóm chưa chấm.
- Bài giữa kỳ ngày 15/10 có 39 người dự thi; 39 kết quả được công bố ngày 16/10.
- Một người vắng thi, đang chờ quyết định xử lý; không có điểm số được tự suy ra trong bài này.
- Hai đơn phúc khảo được tiếp nhận ngày 17/10 trước mốc thay người.
- Người phụ trách TH-A và TH-B giữ nguyên.

Tổng số người trong tám nhóm là (8 × 5 = 40). Số người đã dự thi cộng số vắng là (39 + 1 = 40). Đây là hai cách phân nhóm cùng một danh sách lớp, không phải hai nhóm người học để cộng dồn.

### 8.3. Phương án bàn giao có thể phê duyệt

| Công việc | Người/phạm vi tiếp nhận | Điều kiện và bằng chứng |
|---|---|---|
| Dạy chính từ tuần 7 | Thầy Bình | Phân công có hiệu lực 18/10, lịch 27 tiết đã kiểm tra |
| Dạy bù buổi thiếu 14/10 | Thầy Bình | Phòng đào tạo duyệt lịch bù 3 tiết; buổi bù dẫn chiếu buổi gốc |
| Chấm ba nhóm còn lại | Thầy Bình | Nhận đủ 3 hồ sơ nộp nhóm gắn với 15 người học, rubric và bài mẫu đã phản hồi |
| Quản lý kết quả năm nhóm đã trả | Thầy Bình làm đầu mối tiếp nhận thắc mắc | Không chấm lại chỉ vì đổi người dạy; điều chỉnh đi theo quy trình được phép |
| Xử lý hai đơn phúc khảo | Giảng viên C được chỉ định thẩm định | Cô An cung cấp căn cứ chấm trong phạm vi được cấp đến 25/10; kết quả chờ phê duyệt theo quy trình |
| Hồ sơ một người vắng thi | Đầu mối học vụ có thẩm quyền | Thầy Bình theo dõi việc nhận quyết định, không tự nhập 0 hoặc tự tạo lần thi mới |
| Đánh giá cuối kỳ | Theo các phân công đánh giá được duyệt riêng | Không suy từ phân công dạy chính sang người duyệt đề, coi thi hoặc duyệt điểm |
| Các nhóm thực hành | Giữ nguyên | Không sửa phân công hoặc quyền của TH-A, TH-B |

Với bài tập nộp theo nhóm, đơn vị phải bàn giao đúng số **hồ sơ nộp nhóm** và quan hệ đến người học. Ba nhóm chưa chấm tương ứng 15 người học, không mặc định là 15 tệp nộp riêng. Nếu có thay đổi thành viên hoặc điểm cá nhân, cần bàn giao chi tiết ngoại lệ đó.

Để giảm chênh lệch chấm, người mới có thể đối chiếu rubric với một số bài đã được chấm và lưu kết quả thống nhất cách áp dụng. Việc này không cho phép sửa điểm năm nhóm đã công bố ngoài quy trình.

### 8.4. Đối chiếu khối lượng

```text
Kế hoạch học phần:                         45 tiết
Cô An đã dạy, được xác nhận:               15 tiết
Thầy Bình dự kiến dạy tuần 7–15:           27 tiết
Thầy Bình dự kiến dạy bù phần còn thiếu:    3 tiết

Khối lượng dự kiến hoàn thành: 15 + 27 + 3 = 45 tiết
```

Không tính 18 tiết cho cô An chỉ vì sáu tuần đã qua. Nếu tính 18 cho cô An và 30 cho thầy Bình, tổng sẽ là 48 tiết, bao gồm 3 tiết chưa được dạy nhưng bị ghi nhận hai lần.

Ba mươi tiết của thầy Bình ở thời điểm phê duyệt vẫn là **dự kiến được giao**, chưa phải khối lượng hoàn thành. Khi kết thúc phải đối chiếu buổi thực tế, các buổi bị hủy và quyết định điều chỉnh tiếp theo.

Nếu cơ sở khác có quy tắc thù lao không trùng với khối lượng dạy thực tế, phải tính theo chính sách của cơ sở đó và giữ rõ hai loại số liệu. Bài này không suy mức chi trả từ số tiết.

### 8.5. Thông báo cho người học

Nội dung thông báo phù hợp cho tình huống:

> Từ ngày 18/10/2027, thầy Bình phụ trách giảng dạy lớp CSDL-01. Nội dung học phần và phương án đánh giá đã công bố không thay đổi. Lịch bù buổi 14/10 sẽ được công bố sau khi phê duyệt. Các bài đã nộp và kết quả đã công bố được giữ nguyên trạng thái; các hồ sơ đang xử lý tiếp tục theo đầu mối được thông báo trên cổng đào tạo.

Thông báo cuối cùng cần kèm kênh liên lạc chính thức và chỉ công bố lịch bù như một lịch đã chốt khi đã được duyệt. Không đăng kèm lý do nhân sự chi tiết, danh sách người phúc khảo hoặc tình trạng cá nhân của người vắng thi.

### 8.6. Bộ quy tắc nghiệm thu và kết quả đầu-cuối

Đầu ra phân tích của tình huống là **phương án ở mục 8.3, bảng quy tắc dưới đây và biên bản nghiệm thu có chứng cứ**, không phải chỉ một danh sách người dạy. Các điều kiện áp dụng trong phạm vi MH-QĐGD-2027.1 và CT-CNTT-K2026 phiên bản 1.2:

| Mã | Điều kiện đầu vào | Kết quả phải ghi nhận | Bằng chứng nghiệm thu |
|---|---|---|---|
| BG-01 | Quyết định được Phòng đào tạo duyệt, Bình đủ điều kiện và lịch 27 tiết đã kiểm tra | An kết thúc dạy chính trước mốc 18/10; Bình bắt đầu từ mốc đó; không sửa các buổi An đã dạy | Quyết định, hai khoảng phân công và đối chiếu buổi thực tế |
| BG-02 | Buổi 14/10 thiếu 3 tiết, lịch bù chưa duyệt | Giữ công việc dạy bù ở trạng thái chờ duyệt lịch, chưa công bố giờ cố định và chưa tính hoàn thành | Hồ sơ buổi gốc, đề xuất lịch bù, đầu mối theo dõi là Bình |
| BG-03 | Có 3 hồ sơ nộp nhóm chưa chấm | Bình nhận đúng 3 hồ sơ gắn với 15 người học, rubric và hạn xử lý đã thống nhất | Danh mục hồ sơ mở được và xác nhận nhận việc |
| BG-04 | Có 5 nhóm đã có kết quả và 39 kết quả giữa kỳ đã công bố | Giữ kết quả và người chấm lịch sử; chỉ sửa qua quy trình có thẩm quyền | Bản đối chiếu trước/sau và lịch sử kết quả |
| BG-05 | Hai đơn phúc khảo và một hồ sơ vắng thi đang mở | C nhận thẩm định 2 đơn; đầu mối học vụ nhận hồ sơ vắng; Bình theo dõi, không tự phê duyệt | Liên kết hồ sơ gốc, người nhận, hạn và bước tiếp theo |
| BG-06 | An còn nhiệm vụ giải trình đến hết 25/10 | Chỉ cấp phạm vi hai hồ sơ được chỉ định; hết hạn thì kết thúc quyền chuyển tiếp | Danh mục quyền theo hồ sơ, thời hạn và kiểm tra thu hồi |
| BG-07 | Quyết định thay người đã duyệt nhưng LMS chưa cấp quyền cho Bình | Phân công có căn cứ nhưng bàn giao chưa đạt điều kiện vận hành nếu thiếu kênh thay thế được duyệt | Sự cố cấp quyền, người xử lý và phương án tạm thời nếu có |
| BG-08 | Danh sách 40/40, 3 người chờ, TH-A và TH-B không đổi | Giữ nguyên mã và trạng thái 40 lần đăng ký; không nhận người chờ; không đổi hai nhóm thực hành | Đối chiếu danh sách, hàng chờ, nhóm và CT-CNTT-K2026 phiên bản 1.2 |

**Nhánh hoàn tất minh họa.** Giả định sau bước chuẩn bị, Phòng đào tạo đã duyệt phương án thay người và lịch bù 3 tiết; kiểm tra lịch có cả Bình và người học, không còn xung đột chưa xử lý. Người nhận xác nhận mở được đủ hồ sơ; Bình nhận 3 bài nhóm, C nhận 2 đơn và đầu mối học vụ nhận hồ sơ vắng, mỗi việc có hạn và bước tiếp theo trong sổ công việc. Quyền LMS được kiểm tra thành công, quyền An đã thu hẹp đúng phạm vi, thông báo chính thức có kênh liên lạc và lịch bù đã duyệt. Biên bản có thể ghi:

| Nội dung kết luận | Giá trị trong biên bản mẫu |
|---|---|
| Căn cứ và phạm vi | MH-QĐGD-2027.1; CSDL-01, HK1-2027-2028; chỉ thay vai trò dạy chính từ 18/10/2027 |
| Trách nhiệm đã chuyển | Bình nhận dạy chính, 27 tiết còn lại, 3 tiết bù và 3 hồ sơ nhóm; các việc đánh giá khác có người nhận theo BG-05 |
| Số liệu được bảo toàn | An đã xác nhận 15 tiết; Bình được giao dự kiến 30 tiết; 40 lần đăng ký, 3 người chờ, TH-A/TH-B và phương án 20%–30%–50% không đổi |
| Chứng cứ đã kiểm tra | Quyết định, lịch duyệt, danh mục hồ sơ, sổ công việc có người nhận/hạn, kết quả thử quyền và thông báo chính thức |
| Kết luận | Đủ điều kiện vận hành và đóng hồ sơ bàn giao khi người nghiệm thu có thẩm quyền xác nhận toàn bộ chứng cứ trên |
| Việc tiếp tục theo vòng đời riêng | Chấm bài, dạy bù thực tế, phúc khảo và xử lý vắng thi; hoàn tất bàn giao không đồng nghĩa các việc này đã hoàn thành |

Đây là **mẫu kết luận khi các giả định nhánh hoàn tất đã được chứng minh**, không được dùng để ký nghiệm thu từ bản chuẩn bị còn thiếu lịch bù hoặc quyền truy cập ở mục 8.2. Khi triển khai, từng chứng cứ phải dẫn đến hồ sơ thật, có người xác nhận và thời điểm đối chiếu; không chỉ đánh dấu chung “đã đủ”.

**Bốn điểm phân tích thiết kế:**

1. Tách hiệu lực phân công khỏi buổi thực tế để người mới phụ trách tương lai nhưng không nhận công của người cũ; phép tính 15 + 30 không bị hiểu thành 45 tiết đã hoàn thành.
2. Tách người điều phối, người chấm và người duyệt để một quyền dạy chính không trở thành quyền sửa điểm hoặc tự duyệt phúc khảo.
3. Tách nghiệm thu chuyển trách nhiệm khỏi hoàn tất việc học vụ để có thể đóng bàn giao sau khi từng việc có người nhận hợp lệ, trong khi đơn phúc khảo vẫn đang xử lý.
4. Tách đăng ký và chương trình theo khóa khỏi phân công để việc đổi người không vô tình giải phóng suất, thay tiên quyết hay mất quyết định công nhận tín chỉ.

**Nhánh ngoại lệ:** Nếu C không mở được một bài thi gốc, không xác nhận BG-05 đã đủ. Ghi rõ hồ sơ thiếu, người khôi phục chứng cứ và hạn xử lý; đơn vị có thẩm quyền quyết định phương án tiếp nhận ngoại lệ. Không chuyển quyền chấm/duyệt sang Bình chỉ vì Bình đã tiếp quản lớp, không đóng bàn giao khi chưa có phương án và xác nhận nhận việc hợp lệ.

## 9. Những tác động không được làm lan ngoài phạm vi

### 9.1. Đăng ký học phần, suất cuối và danh sách chờ

Thay giảng viên không phải một lần mở đăng ký mới. Trong tình huống MH:

- Bốn mươi lần đăng ký tiếp tục tồn tại, không xóa rồi tạo lại.
- Không giải phóng một suất vì thao tác kết thúc phân công của cô An.
- Ba người trong danh sách chờ không được tự nhận vào lớp.
- Không yêu cầu người học đang giữ suất xác nhận lại để tránh bị mất chỗ.
- Nếu đồng thời có yêu cầu rút/đổi lớp, xử lý theo hồ sơ và chính sách đăng ký riêng; không dùng trạng thái bàn giao để quyết định ai giành được suất cuối.

Nếu người học được quyền đổi lớp khi đổi giảng viên tại một cơ sở cụ thể, phải nêu điều khoản, thời hạn, cách bảo đảm sức chứa và thứ tự danh sách chờ. Không mặc định quyền đó tồn tại ở mọi trường.

### 9.2. Học lại, lần thi và công nhận tín chỉ

Người học đang học lại vẫn giữ lần đăng ký hiện tại và lịch sử lần học trước. Đổi người dạy không làm tăng số lần học, không xóa điểm trước và không tạo thêm lần thi.

Hồ sơ vắng thi, thi lại hoặc thi bổ sung cần quyết định theo chính sách của kỳ học/lần đánh giá tương ứng. Bàn giao chỉ chuyển trách nhiệm xử lý, không tự kết luận người học đủ điều kiện dự một lần thi khác.

Tín chỉ đã được công nhận hoặc miễn một phần hoạt động học tập không mất hiệu lực vì đổi giảng viên. Nếu quyết định miễn có phạm vi riêng, người mới phải nhận đúng phạm vi ấy, thay vì miễn toàn bộ lớp hoặc buộc người học thực hiện lại mọi hoạt động.

### 9.3. Lịch, học phí và kết quả học tập

Nếu đổi người mà giữ lịch, không cần đổi lịch người học. Nếu phát sinh lịch mới hoặc lịch bù, phải kiểm tra xung đột theo danh sách đăng ký đang có và chính sách của cơ sở, không chỉ kiểm tra lịch người dạy.

Thay giảng viên không tự động làm phát sinh học phí mới, khoản hoàn phí hoặc điều chỉnh công nợ. Nếu cơ sở có chính sách liên quan đến thay đổi dịch vụ đào tạo, phải xử lý bằng hồ sơ có căn cứ riêng.

Kết quả học tập vẫn thuộc đúng người học, lần đăng ký, thành phần đánh giá và lần thi. Người phụ trách hiện tại là thông tin trách nhiệm, không phải căn cứ để tái gán mọi kết quả quá khứ sang tên người mới.

## 10. Các hồ sơ nghiệp vụ cần liên kết được

Không bắt buộc mọi cơ sở có cùng cấu trúc hệ thống, nhưng người phân tích cần chứng minh được các liên hệ sau:

```text
Quyết định thay giảng viên
  ├─ Cơ sở + chính sách/phiên bản áp dụng
  ├─ Lớp học phần + kỳ học + vai trò/phạm vi
  ├─ Phân công cũ kết thúc phạm vi nào
  ├─ Phân công mới bắt đầu phạm vi nào
  ├─ Lịch và buổi học bị tác động
  ├─ Gói bàn giao + biên bản tiếp nhận + ngoại lệ
  ├─ Công việc tồn đọng + người nhận + hạn
  └─ Thông báo + trạng thái cấp/thu hồi quyền
```

Đối với mỗi hồ sơ điểm hoặc phúc khảo, vẫn phải truy được:

```text
Người học → lần đăng ký → lớp học phần
                     └→ thành phần đánh giá/lần thi liên quan
                          └→ người thực hiện → quyết định → lịch sử kết quả
```

Các trường thông tin quan trọng gồm mã quyết định, nguồn phê duyệt, thời điểm hiệu lực, thời điểm ghi nhận, phạm vi trách nhiệm, phiên bản chính sách và liên kết chứng cứ.

Tránh thiết kế chỉ có một trường “giảng viên của lớp” rồi dùng trường đó cho lịch sử, quyền truy cập, người chấm và tính khối lượng. Cách làm này không thể phân biệt người đang phụ trách với người đã thực hiện công việc.

### Trạng thái cần theo dõi riêng

| Đối tượng | Ví dụ trạng thái |
|---|---|
| Đề xuất thay người | Nháp, chờ duyệt, yêu cầu bổ sung, được duyệt, bị từ chối, bị hủy |
| Phân công | Chờ hiệu lực, đang hiệu lực, hết hiệu lực, bị thay thế |
| Bàn giao | Chưa giao, đã giao chờ kiểm tra, nhận có ngoại lệ, hoàn tất |
| Công việc chuyển tiếp | Chưa có người nhận, đã nhận, đang xử lý, chờ quyết định, hoàn thành |
| Cập nhật quyền/thông tin | Chưa thực hiện, thành công, thất bại cần xử lý |

Đây là gợi ý phân tách để thống nhất với cơ sở, không phải danh sách trạng thái bắt buộc. Một đề xuất được duyệt có thể đi cùng bàn giao chưa hoàn tất. Một phân công đã hết hiệu lực không có nghĩa mọi nhiệm vụ chuyển tiếp đã hoàn thành.

## 11. Tình huống biên cần kiểm chứng

| Tình huống | Kết quả nghiệp vụ cần làm rõ hoặc bảo đảm |
|---|---|
| Người thay có lịch trùng một buổi bù | Không coi kiểm tra lịch thường kỳ là đủ; cần phương án lịch/người dạy được duyệt |
| Người cũ không thể bàn giao | Có người được chỉ định kiểm kê; ghi rõ dữ liệu thiếu, không giả xác nhận của người cũ |
| Chỉ thay nhóm thực hành TH-A | Chỉ thay phạm vi TH-A; lớp lý thuyết và TH-B không tự đổi |
| Bài đã nộp trước mốc cắt nhưng chấm sau mốc cắt | Người chấm theo phân công công việc, không suy chỉ từ ngày nộp hoặc người dạy hiện tại |
| Hai quyết định cùng thay một vai trò, cùng mốc | Xác định quan hệ thay thế/hủy; không để cả hai kích hoạt do cập nhật sau cùng |
| Quyết định được nhập sau ngày hiệu lực | Giữ ngày hiệu lực, ngày ghi nhận và bằng chứng xử lý chậm; không viết lại người dạy thực tế |
| Điểm đã công bố còn đơn phúc khảo | Giữ kết quả và lịch sử; chuyển đơn đúng người có thẩm quyền |
| Người mới muốn đổi trọng số giữa kỳ | Không sửa qua phân công; mở yêu cầu riêng theo chính sách áp dụng |
| Người mới chưa có quyền LMS | Phân công có thể đã duyệt nhưng điều kiện vận hành chưa hoàn tất; cần xử lý và theo dõi |
| Người cũ quay lại sớm | Có quyết định điều chỉnh tiếp theo; không tự khôi phục quyền cũ hoặc xóa thời gian người thay đã làm |
| Đề xuất bị hủy sau khi đã thông báo | Hủy đúng hồ sơ chưa hiệu lực hoặc lập điều chỉnh nếu đã hiệu lực; thông báo đính chính có căn cứ |
| Dạy bù bị hủy lần nữa | Chưa ghi nhận hoàn thành; giữ quan hệ với phần nội dung/thời lượng còn thiếu |
| Người học yêu cầu đổi lớp vì không thích người thay | Xử lý theo chính sách chuyển lớp, sức chứa và thời hạn; không cam kết ngoài thẩm quyền |

Các tình huống này cần được kiểm chứng trên một cơ sở và một phiên bản chính sách cụ thể. Kết quả mong đợi không phải lúc nào cũng là từ chối; có thể là chờ duyệt ngoại lệ, đổi lịch hoặc phân công một người khác.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Đổi tên An thành Bình ngay trên mọi buổi của kỳ | Dùng người phụ trách hiện tại làm lịch sử; mất dấu 15 tiết An đã dạy | Giữ buổi thực tế gắn An, kết thúc phân công dạy chính cũ và tạo phạm vi mới từ đúng mốc |
| Giao Bình toàn quyền điểm vì đã nhận lớp | Đồng nhất dạy, chấm và duyệt; có thể sửa kết quả công bố ngoài thẩm quyền | Lập bảng người nhận từng loại việc, giữ C thẩm định phúc khảo và đầu mối duyệt theo chính sách |
| Ghi An hoàn thành 18 tiết vì sáu tuần đã qua | Lấy lịch kế hoạch thay bằng chứng thực hiện; cộng với 30 tiết Bình thành 48 tiết | Ghi An đã xác nhận 15; 3 tiết chưa dạy là việc bù; 30 tiết của Bình còn là dự kiến |
| Xóa và nhập lại đăng ký để sửa đồng bộ LMS | Gắn đăng ký với người dạy thay vì quyền tham gia học; làm đứt điểm, lần học lại và thứ tự giữ suất | Giữ mã lần đăng ký, điều chỉnh phân công/quyền và xử lý đồng bộ; không chuyển 3 người chờ vào lớp |
| Nhận 3 nhóm chưa chấm nhưng đếm là 15 bài nộp | Nhầm đơn vị hồ sơ nhóm với số người hưởng kết quả; báo thiếu hoặc phát sinh việc chấm giả | Đối chiếu 3 hồ sơ nộp nhóm và quan hệ tới 15 người; chỉ tách điểm cá nhân khi có căn cứ |
| Ký “đủ hồ sơ” ngay sau khi nhận đường dẫn | Không thử truy cập và không đối chiếu danh mục; người mới không mở được rubric hoặc bài thi | Kiểm tra mở tài liệu theo quyền người nhận, ghi thiếu/phiên bản, chỉ nghiệm thu khi đủ hoặc có ngoại lệ hợp lệ |
| Công bố lịch bù chỉ vì giảng viên mới rảnh | Chỉ kiểm lịch người dạy, bỏ qua người học và trạng thái duyệt; có người học trùng buổi khác | Kiểm danh sách đăng ký, lịch các bên và điều kiện cơ sở; duyệt lịch trước khi thông báo giờ cố định |
| Cho An giữ toàn quyền đến khi phúc khảo xong | Không giới hạn nhiệm vụ chuyển tiếp; truy cập thừa toàn lớp và kéo dài quá hạn | Chỉ cấp hai hồ sơ chỉ định đến hết 25/10; gia hạn nếu có phải có quyết định, không tự kéo dài |

## Bài thực hành

Bốn ca dưới đây **độc lập**, dùng cơ sở giả định MH và nguyên tắc MH-QĐGD-2027.1; không cộng số liệu với lớp CSDL-01 hoặc với ca khác. Mọi thời điểm dùng Asia/Ho_Chi_Minh.

### Bài 1. Xác định người phụ trách tại mốc cắt

Lớp MH-T1 có cô Lan dạy chính trước 00:00 ngày 10/11/2027, thầy Nam từ đúng mốc đó theo quyết định đã duyệt. Lan đã dạy 12 tiết được xác nhận. Hệ thống ghi nhận quyết định lúc 09:00 ngày 10/11. Lan còn nhiệm vụ giải trình hồ sơ PK-T1 đến hết 12/11, không có quyền sửa điểm đã công bố.

**Đầu ra:** Viết hai khoảng phân công; xác định người dạy chính lúc 23:59 ngày 09/11 và 00:00 ngày 10/11; nêu cách lưu 12 tiết và phạm vi quyền Lan còn giữ. Giải thích tại sao 09:00 không phải mốc bắt đầu dạy chính của Nam.

### Bài 2. Thẩm định lịch bù có xung đột

Lớp MH-T2 còn 24 tiết thường kỳ và 3 tiết bù. Người thay đã được xác nhận rảnh 24 tiết thường kỳ. Phương án bù duy nhất được gửi là 13:00–15:15 ngày 20/11/2027; người thay có nhiệm vụ thi được duyệt 14:00–16:00 cùng ngày và 5 người trong danh sách lớp có buổi học bắt buộc 13:30–15:00. Theo chính sách giả định MH, lịch bù phải kiểm tra cả người dạy lẫn người học; không có quyết định ngoại lệ hoặc lịch khác. Chưa tiết nào trong 27 tiết này được thực hiện.

**Đầu ra:** Lập bảng kết luận cho lịch thường kỳ, lịch bù và khối lượng; chỉ rõ điều kiện còn thiếu trước khi thông báo lịch bù. Không tự chọn giờ thay thế khi chưa có dữ liệu khả dụng.

### Bài 3. Bàn giao hồ sơ đánh giá có ngoại lệ

Lớp MH-T3 có 6 nhóm, mỗi nhóm 4 người; nộp theo nhóm, không có điều chỉnh cá nhân. Bốn nhóm đã có kết quả công bố, hai nhóm chưa chấm. Có 1 đơn phúc khảo giữa kỳ đã giao người thẩm định Q; giảng viên mới P nhận chấm hai nhóm còn lại. Một người học có quyết định miễn riêng bài thuyết trình cuối kỳ theo CT-CNTT-K2026 phiên bản 1.2. P mở được rubric nhưng thiếu một hồ sơ nộp nhóm; Q không mở được bài thi gốc. Hạn chấm nhóm là 24/11, hạn chuyển đủ căn cứ cho Q là 23/11; đầu mối lưu trữ được giao khôi phục trước các hạn này, chưa xác nhận khôi phục xong.

**Đầu ra:** Lập danh mục tối thiểu gồm số hồ sơ, số người liên quan, người nhận, hạn và phần thiếu; kết luận được ký nhận đủ hay chưa; nêu hai thao tác không được làm với điểm công bố và quyết định miễn.

### Bài 4. Thiết kế nghiệm thu thay người không làm biến đổi học vụ

Lớp MH-T4 có 32 lần đăng ký đang học trên sức chứa 32, 2 người chờ; 3 trong 32 người đang học lại. Một người có công nhận tín chỉ cho học phần khác, dùng làm căn cứ tiên quyết hợp lệ khi đăng ký theo CT-CNTT-K2026 phiên bản 1.2. Đổi giảng viên không đổi lịch, không đổi chương trình và không mở lại đăng ký. Phân công mới đã duyệt từ 01/12/2027; trước mốc đó người mới chưa mở được LMS, chưa có kênh thay thế được duyệt. Người cũ phải kết thúc quyền lớp, chỉ giữ quyền giải trình hai hồ sơ chỉ định đến hết 05/12. Hồ sơ đề nghị đóng bàn giao đang đính kèm danh sách lớp giữ nguyên nhưng chưa có kiểm tra quyền hoặc xác nhận người nhận các việc tồn đọng.

**Đầu ra:** Viết ít nhất 5 tiêu chí Given–When–Then bao phủ điều kiện vận hành, quyền chuyển tiếp, danh sách chờ/suất, học lại, tiên quyết/công nhận tín chỉ và nghiệm thu; kết luận hồ sơ được đóng hay chưa cùng bằng chứng cần bổ sung.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Hai khoảng dạy chính là Lan `[bắt đầu phạm vi, 2027-11-10 00:00)` và Nam `[2027-11-10 00:00, kết thúc phạm vi được duyệt)`. Lúc 23:59 ngày 09/11 là Lan; đúng 00:00 ngày 10/11 là Nam. Giữ 12 tiết thực tế gắn Lan, không gán sang Nam. Lan chỉ còn phạm vi PK-T1 đến hết 12/11, không tự có quyền sửa điểm đã công bố. 09:00 là thời điểm ghi nhận, phải giữ để truy vết nhập chậm, không thay ngày hiệu lực trong quyết định.

**Bài 2.** Lịch 24 tiết thường kỳ mới đạt điều kiện khả dụng của người dạy, vẫn cần kiểm chứng các điều kiện khác theo hồ sơ; không suy rằng kiểm lịch bù đã đạt. Lịch bù bị chặn ở phương án hiện tại vì có cả xung đột giảng viên lẫn 5 người học. Phải có phương án khác được kiểm tra và phê duyệt, hoặc ngoại lệ đúng thẩm quyền nếu chính sách cho phép, rồi mới công bố giờ cố định. Khối lượng 24 + 3 = 27 tiết là dự kiến, số đã thực hiện trong dữ kiện là 0; không ghi đủ 27 chỉ vì đã giao việc.

**Bài 3.** Sáu hồ sơ nhóm gắn 24 người gồm 4 hồ sơ/16 người đã có kết quả và 2 hồ sơ/8 người chưa chấm, không phải 24 bài nộp riêng. P nhận hai hồ sơ chưa chấm, hạn 24/11; ghi rõ còn thiếu một hồ sơ và đầu mối lưu trữ khôi phục trước hạn. Q nhận một hồ sơ phúc khảo gắn đúng bài thi và lần đăng ký, cần đủ căn cứ trước 23/11; ghi thiếu bài thi gốc và theo dõi việc khôi phục. Quyết định miễn thuyết trình phải có phạm vi và người nhận theo dõi, không làm miễn các thành phần khác. Chưa ký nhận đủ vì thiếu căn cứ chấm/thẩm định; chỉ tiếp nhận có ngoại lệ khi đơn vị có thẩm quyền duyệt phương án cụ thể. Không ghi đè kết quả bốn nhóm đã công bố, không xóa hoặc mở rộng quyết định miễn chỉ do thay người.

**Bài 4.** Một bộ tiêu chí đạt yêu cầu có thể gồm:

| Mã | Given | When | Then và lý do |
|---|---|---|---|
| T4-1 | Phân công đã duyệt, chưa có quyền LMS hoặc phương án thay thế | Đánh giá sẵn sàng trước 01/12 | Chưa đủ điều kiện vận hành; giao đầu mối xử lý và xin phương án có thẩm quyền, không giả định quyết định đã cấp quyền thành công |
| T4-2 | Người cũ chỉ giải trình hai hồ sơ đến hết 05/12 | Kích hoạt thay người rồi kiểm tra sau hạn | Không còn quyền toàn lớp, chỉ truy cập đúng hai hồ sơ trong hạn; sau hạn kết thúc quyền chuyển tiếp nếu không có gia hạn hợp lệ |
| T4-3 | Danh sách 32/32 và 2 người chờ, đăng ký không mở lại | Thay phân công | Giữ nguyên mã/trạng thái 32 đăng ký và 2 người chờ; không phát sinh suất vì thay giảng viên |
| T4-4 | Ba người học lại có lần đăng ký hiện tại và lịch sử trước | Đối chiếu trước/sau | Giữ cả hai loại hồ sơ, không tăng số lần học do đổi người dạy |
| T4-5 | Công nhận tín chỉ học phần khác là căn cứ tiên quyết hợp lệ theo chương trình 1.2 | Người mới nhận lớp | Giữ quyết định và kết quả kiểm tra tiên quyết, không yêu cầu đăng ký lại hoặc tự thu hồi công nhận |
| T4-6 | Chưa có kiểm tra quyền và xác nhận nhận việc tồn đọng | Xét đóng bàn giao | Chưa được đóng; cần chứng cứ quyền hoạt động/thu hẹp đúng phạm vi, danh mục việc có người nhận/hạn và kết quả đối chiếu các hồ sơ được bảo toàn |

Phân công đã duyệt và danh sách không đổi mới là một phần chứng cứ. Phải bổ sung kiểm tra vận hành và nhận việc trước khi nghiệm thu; không xóa đăng ký để chữa lỗi LMS.

</details>

## Câu hỏi tự kiểm tra

### Đề bài

Dùng nguyên dữ kiện và chính sách giả định MH ở mục 8:

1. Xác định phân công nào kết thúc, phân công nào bắt đầu và phạm vi nào không thay đổi vào ngày 18/10.
2. Liệt kê các công việc không thể kết luận “thầy Bình tự xử lý hết”.
3. Tính số tiết còn phải thực hiện và phân biệt khối lượng dự kiến với đã xác nhận.
4. Nêu cách giữ hồ sơ của một người vắng thi và hai người đang phúc khảo.
5. Một nhân viên đề nghị xóa 40 lần đăng ký rồi nhập lại để LMS nhận giảng viên mới. Vì sao đây không phải phương án nghiệp vụ phù hợp?
6. Chưa có lịch bù được phê duyệt nhưng hệ thống đã gửi thông báo lịch bù cố định. Cần xử lý gì trước khi coi bàn giao hoàn tất?
7. Ngày 20/10 xuất hiện đề xuất thứ hai thay thầy Bình bằng giảng viên D từ ngày 22/10. Những gì phải kiểm tra lại?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. Kết thúc vai trò dạy chính của cô An tại mốc cắt; bắt đầu vai trò dạy chính của thầy Bình. Nhiệm vụ giải trình của cô An chỉ còn cho hồ sơ được chỉ định đến 25/10. TH-A, TH-B, các lần đăng ký và chương trình CT-CNTT-K2026 phiên bản 1.2 giữ nguyên.
2. Hai đơn phúc khảo có người thẩm định C và luồng duyệt riêng; vắng thi chờ đầu mối học vụ; sửa điểm đã công bố và các vai trò thi cuối kỳ cần đúng phân công/thẩm quyền. Thầy Bình có thể điều phối, không tự nhận mọi quyền.
3. Còn (27 + 3 = 30) tiết phải thực hiện. Cô An đã được xác nhận 15 tiết; 30 tiết của thầy Bình mới là dự kiến, chỉ thành hoàn thành khi có xác nhận thực tế.
4. Giữ quan hệ với đúng lần đăng ký và lần thi giữa kỳ. Người vắng giữ trạng thái chờ quyết định, không tự nhập 0 hoặc tạo lần thi mới. Hai đơn phúc khảo tiếp tục trên hồ sơ gốc và có người nhận, hạn cùng lịch sử kết quả.
5. Đăng ký là quyền tham gia và lịch sử học tập của người học, không phải bản ghi đồng bộ tên giảng viên. Xóa/nhập lại có thể làm mất quan hệ điểm, lần học lại, thứ tự giữ suất và chứng cứ. Cần xử lý quyền/phân công và việc đồng bộ LMS mà không tái tạo đăng ký.
6. Ghi nhận thông báo sai, phối hợp đầu mối có thẩm quyền kiểm tra và duyệt lịch bù, rồi gửi đính chính rõ ràng. Không xem thông báo trước là bằng chứng lịch đã được duyệt. Theo dõi việc cập nhật các kênh và quyền cho đến khi đủ tiêu chí.
7. Xác định trạng thái quyết định thứ nhất, mốc hiệu lực thứ hai, lịch và tải của D, các buổi Bình đã dạy, công việc Bình đã nhận, phần quyền cần thay và thông báo tiếp theo. Không xóa giai đoạn Bình đã thực hiện.

</details>

## Checklist nghiệm thu

- [ ] Chốt được cơ sở, kỳ học, phiên bản chính sách và chương trình theo khóa áp dụng cho các hồ sơ liên quan.
- [ ] Quyết định chỉ rõ lớp học phần, vai trò, người cũ/người mới, phạm vi không đổi và đúng người phê duyệt.
- [ ] Đối chiếu mốc hiệu lực khác thời điểm ghi nhận; xác định duy nhất người dạy chính tại mốc cắt theo quy ước đã chọn.
- [ ] Kiểm lịch người thay và người học cho cả buổi thường kỳ lẫn buổi bù; lịch công bố có căn cứ duyệt.
- [ ] Các buổi thực tế vẫn giữ người thực hiện; tổng tiết đã xác nhận và tiết dự kiến được tách rõ, không đếm đôi buổi thiếu.
- [ ] Danh mục bàn giao có đơn vị hồ sơ đúng, tài liệu mở được và phiên bản rubric/đề cương khớp phương án đánh giá.
- [ ] Mọi việc chưa xong có người nhận, hạn, bước tiếp theo và liên kết đến lần đăng ký/thành phần đánh giá hoặc lần thi phù hợp.
- [ ] Người nhận phúc khảo, người sửa/duyệt điểm và người xử lý vắng thi đúng thẩm quyền, không suy từ vai trò dạy chính.
- [ ] Quyền người mới đã thử thành công; quyền người cũ được thu hẹp đúng hồ sơ/hạn, có cách xác nhận kết thúc quyền chuyển tiếp.
- [ ] Số lượng, mã và trạng thái đăng ký, danh sách chờ, lịch sử học lại, căn cứ tiên quyết và công nhận tín chỉ không đổi ngoài quyết định riêng được phép.
- [ ] Thông báo người học nêu đúng người phụ trách, mốc, kênh liên lạc và lịch đã duyệt; không lộ chi tiết nhân sự hay hồ sơ cá nhân.
- [ ] Ngoại lệ còn mở có phương án và xác nhận tiếp nhận hợp lệ; kết luận đóng bàn giao không bị dùng thay cho kết quả xử lý các hồ sơ học vụ riêng.

## 13. Kết luận

Một hồ sơ thay giảng viên tốt phải trả lời được: **ai chịu trách nhiệm việc gì, trên lớp nào, từ khi nào, theo quyết định nào và còn việc gì chưa hoàn tất**.

Ba điểm cần giữ vững:

- Đổi phân công không đổi lịch sử giảng dạy, lần đăng ký hay lần thi.
- Chuyển trách nhiệm không tự chuyển mọi thẩm quyền, nhất là với điểm, thi và phúc khảo.
- Hoàn tất bàn giao phải dựa trên hồ sơ đã kiểm tra và công việc đã có người nhận, không chỉ dựa trên tên giảng viên mới xuất hiện trên màn hình.

## Tài liệu tham khảo

1. **Bộ Giáo dục và Đào tạo, Thông tư 08/2021/TT-BGDĐT ban hành Quy chế đào tạo trình độ đại học**. Tra cứu khung tổ chức đào tạo, đánh giá kết quả và trách nhiệm cụ thể hóa quy chế tại cơ sở; đối chiếu văn bản hiện hành và điều khoản chuyển tiếp trước khi áp dụng. Cổng chính thức: [Bộ Giáo dục và Đào tạo](https://moet.gov.vn/).
2. **Bộ Giáo dục và Đào tạo, Thông tư 20/2020/TT-BGDĐT quy định chế độ làm việc của giảng viên cơ sở giáo dục đại học**. Dùng để tra cứu căn cứ về nhiệm vụ, thời gian và khối lượng giảng viên khi phân tích phần việc trước/sau thay người; không suy thù lao trực tiếp từ phép tính tiết trong ví dụ. Cổng chính thức: [Bộ Giáo dục và Đào tạo](https://moet.gov.vn/).
3. **1EdTech Consortium, OneRoster Specification**. Tra cứu các đối tượng lớp, người dùng, quan hệ tham gia và vai trò khi trao đổi danh sách với hệ thống học tập; tiêu chuẩn dữ liệu không thay quyết định học vụ hoặc thẩm quyền duyệt của cơ sở. Trang tổ chức chính thức: [1EdTech](https://www.1edtech.org/).

Hai văn bản được nêu theo tên và số hiệu để tìm tại cổng chính thức; không coi danh mục tham khảo này là xác nhận hiệu lực pháp lý tại thời điểm triển khai. MH-QĐGD-2027.1 và các mã hồ sơ MH trong bài chỉ là chính sách, dữ liệu giả định, không phải văn bản thuộc các nguồn trên.

