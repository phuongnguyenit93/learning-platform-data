# Quyền xem điểm theo sinh viên, giảng viên và đơn vị quản lý

> **Trọng tâm bài học:** Xác định quyền đọc điểm từ danh tính, quan hệ học vụ, trạng thái kết quả và nhiệm vụ còn hiệu lực của từng chủ thể. **Nguyên tắc cốt lõi:** Hệ thống nhận có quyền đồng bộ không đồng nghĩa người dùng được xem mọi bản ghi, và dữ liệu quyền chưa xác minh không được biến thành quyền cho xem tạm.

## Mục tiêu học tập

- Phân biệt quyền xem điểm đã công bố, điểm dự thảo, lịch sử và hồ sơ phúc khảo với quyền sửa hoặc xuất tệp.
- Xây dựng quyết định đọc theo đúng sinh viên, lớp học phần, lần đăng ký, lần thi và phạm vi nhiệm vụ.
- Kiểm chứng thời hạn phân công, sự kiện đến chậm và kết quả được thay thế mà không khôi phục quyền đã hết.
- Lập đầu ra cho phép hoặc từ chối có căn cứ, chỉ trả trường dữ liệu cần cho mục đích đã duyệt.
- Thiết kế ca nghiệm thu thống nhất giữa cổng tra cứu, dịch vụ nghiệp vụ và chức năng xuất dữ liệu.

## 1. Bài toán: cùng một điểm số nhưng không phải ai cũng được xem cùng cách

Trong liên thông dữ liệu giáo dục, một kết quả học tập có thể đi từ hệ thống khảo thí sang hệ thống quản lý đào tạo, rồi xuất hiện trên cổng sinh viên, màn hình cố vấn học tập và báo cáo của khoa. Nếu chỉ đặt quyền “được xem điểm”, các hệ thống dễ hiểu khác nhau:

- Sinh viên nhìn thấy điểm dự thảo trước khi được công bố.
- Giảng viên từng dạy một lớp vẫn tải được điểm các kỳ sau.
- Khoa nhận cả bảng điểm toàn trường dù chỉ quản lý một nhóm sinh viên.
- Hệ thống xét điều kiện tiên quyết sử dụng điểm vừa nhập thay vì kết quả đã có hiệu lực.
- Điểm sau phúc khảo đã thay đổi nhưng bảng điểm xuất ra vẫn giữ bản cũ.

Phân tích quyền xem điểm phải trả lời đủ: **ai xem, xem kết quả của ai, thuộc lần học hoặc lần thi nào, ở trạng thái nào, trong khoảng thời gian nào, qua kênh nào và cho mục đích gì**.

Bài này tập trung vào nghiệp vụ giáo dục và đào tạo, không trình bày lại kỹ thuật phân tích yêu cầu cơ bản. Các tên cơ sở, mã và chính sách bên dưới đều là **dữ kiện giả định phục vụ học tập**, không phải quy định chung áp dụng cho mọi trường. Khi triển khai thực tế, từng quy tắc phải truy được về cơ sở đào tạo, đơn vị ban hành và phiên bản chính sách có hiệu lực.

## 2. Xác định đúng đối tượng trước khi phân quyền

Không thể gắn quyền chính xác nếu hệ thống chỉ trao đổi một bộ ba “sinh viên, môn học, điểm”.

| Đối tượng | Ý nghĩa nghiệp vụ | Vì sao ảnh hưởng quyền xem |
| --- | --- | --- |
| Học phần | Đơn vị kiến thức trong danh mục, có mã và phiên bản | Người dạy học phần ở một kỳ không mặc nhiên xem mọi kết quả của học phần đó |
| Lớp học phần | Một lần tổ chức giảng dạy học phần trong kỳ học | Là phạm vi phân công giảng dạy, nhập điểm thành phần và xem danh sách học |
| Kỳ học | Khoảng thời gian học vụ xác định | Giúp giới hạn phân công và phạm vi tra cứu, nhưng không tự xác lập quyền |
| Lần đăng ký | Một lần sinh viên đăng ký học phần/lớp học phần, có trạng thái riêng | Phân biệt lần học đầu, học lại, rút học phần, hủy đăng ký và chờ chỗ |
| Lần thi | Một lần dự thi gắn với lần đăng ký theo quy chế của trường | Không nhập nhằng điểm lần thi thứ nhất, thi bổ sung, thi lại hoặc vắng thi |
| Kết quả học phần | Kết quả được tổng hợp, duyệt và công bố theo quy trình | Có thể gồm điểm thành phần, điểm tổng kết, trạng thái đạt và phiên bản kết quả |
| Quyết định công nhận tín chỉ | Quyết định chấp nhận kết quả từ nguồn khác | Có thể không có lớp học phần hoặc giảng viên nội bộ tương ứng |
| Chương trình áp dụng | Phiên bản chương trình gắn với khóa và hồ sơ học tập của sinh viên | Xác định cách dùng kết quả cho tiên quyết, tích lũy và xét tốt nghiệp |

Một sinh viên có thể học lại cùng học phần trong hai kỳ. Giảng viên của lần học lại không vì thế được xem toàn bộ hồ sơ học vụ của sinh viên. Ngược lại, sinh viên cần phân biệt được hai lần học của chính mình, thay vì thấy một điểm cuối cùng không rõ nguồn.

Cần tách ít nhất ba loại dữ liệu:

1. **Kết quả gốc theo từng lần học/lần thi:** giữ lịch sử phát sinh.
2. **Kết quả đang có hiệu lực:** phiên bản đã được duyệt theo chính sách.
3. **Kết quả dùng để tích lũy:** được chọn hoặc quy đổi theo chương trình và chính sách của khóa.

Việc thay cách tính tích lũy không có nghĩa được xóa kết quả cũ. Quyền xem lịch sử, quyền xem kết quả hiện hành và quyền sử dụng để xét điều kiện là những quyết định khác nhau.

## 3. Tách quyền theo loại thông tin và trạng thái kết quả

### 3.1. “Điểm” không phải một trường dữ liệu duy nhất

| Nhóm thông tin | Ví dụ | Câu hỏi cần làm rõ |
| --- | --- | --- |
| Điểm thành phần | Chuyên cần, bài tập, thực hành, giữa kỳ | Khi nào sinh viên được xem? Giảng viên đồng giảng có xem hết không? |
| Kết quả thi | Điểm từng lần thi, tình trạng vắng thi | Ai được thấy điểm trước công bố? Có tách người chấm và người duyệt không? |
| Kết quả tổng kết | Điểm số, điểm chữ, đạt/không đạt | Bản dự kiến hay bản chính thức? Dùng cho kỳ học nào? |
| Kết quả tích lũy | Tín chỉ đạt, kết quả được chọn khi học lại | Áp dụng chương trình khóa nào và phiên bản quy tắc nào? |
| Hồ sơ giải trình | Lý do sửa điểm, nhận xét nội bộ, tài liệu phúc khảo | Phần nào được cung cấp cho người học, phần nào chỉ dành cho người xử lý? |
| Thông tin bài thi | Bài làm, nhận xét, mã phách hoặc dữ liệu chấm | Có quy trình xem bài thi riêng không? Không suy ra quyền này từ quyền xem điểm |
| Dữ liệu đối soát | Người sửa, thời điểm sửa, phiên bản, nguồn gửi | Ai cần dùng để giải quyết sai lệch? Có được xuất cùng bảng điểm không? |

Quyền xem điểm không tự kéo theo quyền xem bài làm của sinh viên khác, thông tin phục vụ bảo đảm ẩn danh chấm thi, hoặc mọi trao đổi nội bộ trong hồ sơ phúc khảo.

### 3.2. Trạng thái cần được hai hệ thống hiểu giống nhau

Có thể mô hình hóa một luồng giả định:

**Dự thảo → Chờ duyệt → Đã duyệt → Đã công bố → Được thay thế**

Kèm các nhánh như **yêu cầu chỉnh sửa**, **tạm giữ kết quả** hoặc **hủy kết quả** nếu chính sách của cơ sở có quy định.

Không đồng nhất:

- Đã lưu điểm với đã được duyệt.
- Đã được duyệt với đã đến thời điểm công bố.
- Đã công bố với được phép dùng cho mọi phép xét học vụ.
- Được thay thế với bị xóa khỏi lịch sử.
- Sinh viên được xem với giảng viên được sửa.

Nếu trường cho công bố điểm thành phần trước điểm tổng kết, phải mô hình hóa trạng thái và thời điểm công bố cho từng nhóm. Một cờ công bố duy nhất ở cấp học phần có thể làm lộ các kết quả chưa được phép xem.

## 4. Mô hình quyết định quyền theo quan hệ học vụ

Một phép kiểm tra quyền nên dựa trên các nhóm điều kiện sau, không chỉ tên vai trò:

| Nhóm điều kiện | Ví dụ trong nghiệp vụ |
| --- | --- |
| Danh tính đã xác thực | Tài khoản liên kết đúng mã người học hoặc mã nhân sự |
| Vai trò đang có hiệu lực | Sinh viên, giảng viên, chuyên viên đào tạo, cố vấn học tập |
| Quan hệ với đối tượng | Chính chủ kết quả, được phân công lớp, được giao quản lý sinh viên |
| Phạm vi tổ chức | Cơ sở đào tạo, khoa, chương trình, khóa, lớp học phần |
| Trạng thái và thời gian | Kết quả đã công bố, phân công chưa hết hạn, quyết định giao nhiệm vụ còn hiệu lực |
| Loại dữ liệu và thao tác | Xem từng người, xem danh sách, tải bảng điểm, đọc lịch sử, xuất tệp |
| Mục đích và chính sách | Tư vấn học tập, xét tốt nghiệp, xử lý phúc khảo theo chính sách xác định |

Có thể diễn đạt quy tắc như sau:

> Cho phép khi tồn tại một căn cứ nghiệp vụ hợp lệ cho thao tác được yêu cầu, đúng phạm vi, đúng trạng thái và thời gian, đồng thời không vi phạm hạn chế đang áp dụng.

Không nên hiểu rằng cứ có vai trò giảng viên là được xem điểm toàn trường, hoặc cứ có một vai trò bị hạn chế thì mọi vai trò khác của cùng người đều bị vô hiệu. Phải quy định rõ cách xử lý nhiều vai trò và các hạn chế bắt buộc. Chẳng hạn, một người đồng thời là giảng viên và học viên chỉ được dùng quyền sinh viên để xem hồ sơ của chính mình; quyền giảng viên vẫn phải gắn với phân công cụ thể.

Nếu không đủ dữ liệu xác định quan hệ, hệ thống không tự mở rộng phạm vi. Cần trả về tình trạng không thể xác minh và hướng dẫn đầu mối xử lý, thay vì mặc định coi người dùng là người quản lý toàn bộ đơn vị.

### Sơ đồ quyết định tại thời điểm đọc

Sơ đồ là luồng nghiệp vụ kiểm tra quyền, không yêu cầu một kiến trúc sản phẩm cụ thể. Bên nhận phải phân biệt việc chưa xác minh được căn cứ với việc đã xác định không có quyền; cả hai đều không cho phép trả điểm ngoài phạm vi.

```mermaid
flowchart TD
    A["Nhận chủ thể, mục đích và thao tác đọc"] --> B["Đối chiếu định danh và đối tượng học vụ"]
    B --> C{"Đủ căn cứ hiện hành?"}
    C -->|Chưa đủ| D["Không trả điểm, mở đầu việc xác minh"]
    C -->|Đủ| E["Xác định nhiệm vụ, quan hệ và thời hạn"]
    E --> F{"Đúng phạm vi và còn hiệu lực?"}
    F -->|Không| G["Từ chối theo căn cứ và lý do"]
    F -->|Có| H["Chọn phiên bản kết quả và trạng thái công bố"]
    H --> I{"Được đọc nhóm trường yêu cầu?"}
    I -->|Không| G
    I -->|Có| J{"Có yêu cầu xuất tệp?"}
    J -->|Có| K["Kiểm quyền xuất, tập người và trường được phép"]
    J -->|Không| L["Tạo đầu ra tối thiểu đúng mục đích"]
    K -->|Đạt kiểm tra| L
    K -->|Không đạt| G
    L --> M["Lưu dấu vết quyết định không sao chép điểm vào log"]
    D --> M
    G --> M
```

## 5. Sinh viên: chính chủ, đúng lần học, đúng bản công bố

Đối với người học, nguyên tắc thường cần đặc tả là **xem kết quả của chính mình trong phạm vi được công bố**. Đây vẫn là chính sách cần xác nhận tại cơ sở, không phải kết luận rằng mọi loại điểm phải được công bố cùng lúc.

Các yêu cầu quan trọng:

- Liên kết tài khoản với định danh sinh viên ổn định, không dựa vào họ tên hoặc email có thể thay đổi.
- Không cho xem hồ sơ của người khác bằng cách thay mã sinh viên trong đường dẫn hoặc bộ lọc.
- Hiển thị rõ học phần, lớp học phần, kỳ học, lần đăng ký, lần thi và trạng thái kết quả.
- Tách điểm từng lần học khỏi điểm được sử dụng để tích lũy.
- Với điểm sửa sau công bố, chỉ rõ bản có hiệu lực và ngày hiệu lực; lịch sử sinh viên được thấy đến mức nào phải có quy tắc riêng.
- Không dùng trang danh sách lớp để vô tình công khai điểm cá nhân của cả lớp.
- Không coi biết mã sinh viên, mã lớp hoặc mã tra cứu là căn cứ được xem điểm.

Nếu áp dụng hạn chế cung cấp một loại giấy tờ hoặc một kênh truy cập do điều kiện học vụ/tài chính, phải ghi rõ phạm vi và căn cứ chính sách. Không tự suy ra rằng sinh viên còn nợ học phí thì bị chặn mọi điểm trên mọi kênh. Quyền xem kết quả, quyền cấp bảng điểm có xác nhận và quyền đăng ký kỳ tiếp theo có thể là ba quy tắc khác nhau.

Khi có người đại diện hoặc bên bảo trợ, họ không tự có quyền chỉ vì xuất hiện trong hồ sơ liên hệ. Cần một căn cứ riêng, giới hạn dữ liệu, thời hạn và cách chấm dứt quyền nếu cơ sở cho phép hình thức truy cập này.

## 6. Giảng viên: quyền theo phân công, không theo tên học phần

Đối với giảng viên, cần tách các quan hệ:

- Giảng viên phụ trách lớp học phần.
- Giảng viên đồng giảng một phần nội dung.
- Người chấm một lần thi.
- Người duyệt điểm.
- Người tham gia hội đồng phúc khảo.
- Cố vấn học tập của nhóm sinh viên.

Mỗi quan hệ có mục đích và phạm vi khác nhau. Người chấm thi có thể chỉ được xem bài và mã chấm được phân công, không nhất thiết được xem danh tính hay toàn bộ bảng điểm. Cố vấn có thể cần hồ sơ học tập rộng hơn người dạy một lớp, nhưng không vì thế được nhập hoặc sửa điểm.

### Các điểm phải chốt với đơn vị đào tạo

1. **Đồng giảng:** mỗi người xem toàn bộ điểm thành phần hay chỉ phần được giao?
2. **Kết thúc phân công:** giảng viên mất quyền khi kết thúc kỳ, sau khóa điểm hay sau thời hạn giải trình?
3. **Đổi giảng viên:** ai nhận hồ sơ đang xử lý, ai còn quyền xem lịch sử?
4. **Học lại:** giảng viên lớp mới có cần kết quả cũ để hỗ trợ chuyên môn không? Nếu có, được xem trường nào và theo căn cứ nào?
5. **Phúc khảo:** quyền phát sinh từ quyết định giao xử lý, không tự động từ quan hệ đã từng dạy.
6. **Khóa điểm:** nếu chỉ còn quyền đọc thì phải thu hồi quyền sửa, không khóa luôn việc đọc nếu nghiệp vụ vẫn cần.

Một quyết định phân công nên có định danh, ngày bắt đầu/kết thúc, phạm vi, vai trò và người phê duyệt. Khi liên thông, gửi mỗi mã giảng viên và mã học phần là chưa đủ để bên nhận tái hiện đúng quyền.

## 7. Đơn vị quản lý: cần biết đang quản lý lớp hay quản lý sinh viên

Một nhầm lẫn phổ biến là dùng “thuộc khoa” như một quan hệ duy nhất.

- **Khoa quản lý học phần** chịu trách nhiệm chuyên môn của học phần.
- **Khoa quản lý sinh viên** theo dõi sinh viên thuộc chương trình/khóa.
- **Đơn vị tổ chức lớp học phần** vận hành một lớp ở kỳ cụ thể.
- **Phòng đào tạo** xử lý các nhiệm vụ theo phạm vi được giao của cơ sở.
- **Đơn vị khảo thí** xử lý kỳ thi, chấm thi và phúc khảo.
- **Hội đồng xét tốt nghiệp** cần hồ sơ của đợt xét được phân công.

Ví dụ, lớp Toán ứng dụng do Khoa Cơ bản tổ chức có người học từ ba khoa. Chuyên viên Khoa Cơ bản có thể được xem kết quả của lớp để đối soát theo nhiệm vụ, nhưng không tự được xem toàn bộ lịch sử học tập của tất cả sinh viên trong lớp. Chuyên viên khoa quản lý sinh viên có thể xem tiến độ tích lũy của sinh viên khoa mình, nhưng không tự được xem ghi chú chấm thi nội bộ.

Đặc tả cần chỉ ra:

| Quan hệ quản lý | Tập dữ liệu có thể cần | Giới hạn cần kiểm chứng |
| --- | --- | --- |
| Quản lý chương trình/khóa | Tiến độ tích lũy, kết quả theo chương trình áp dụng | Chỉ sinh viên thuộc nhiệm vụ quản lý, không mặc định mọi khóa |
| Vận hành lớp học phần | Danh sách đăng ký hợp lệ, điểm và trạng thái xử lý của lớp | Không mở rộng sang bảng điểm đầy đủ của sinh viên |
| Xử lý khảo thí | Kết quả và hồ sơ lần thi được giao | Tách quyền xem điểm, bài thi và thông tin nhận diện |
| Xét tốt nghiệp | Kết quả có hiệu lực và công nhận tín chỉ của đợt xét | Không xem điểm dự thảo như kết quả chính thức |
| Báo cáo chất lượng | Chỉ tiêu tổng hợp theo phạm vi được giao | Xác định khi nào cần dữ liệu định danh và khi nào chỉ cần tổng hợp |

Khi sinh viên chuyển khoa, cần chính sách về quyền của đơn vị cũ với hồ sơ lịch sử và quyền của đơn vị mới. Không mặc định đơn vị cũ tiếp tục xem vô thời hạn; cũng không mặc định xóa sạch căn cứ đối soát lịch sử của họ.

## 8. Ma trận quyền minh họa cho một cơ sở đào tạo

Giả sử cơ sở **EDU-A** ban hành chính sách học vụ **HV-2027.1**, áp dụng cho chương trình **CT-CNTT-K27-v1** của khóa K27. Dữ kiện giả định:

- Sinh viên được xem điểm thành phần đã công bố và kết quả tổng kết đã công bố của chính mình.
- Giảng viên phụ trách được xem kết quả lớp học phần trong thời gian phân công; quyền nhập/sửa là quyền riêng.
- Người chấm chỉ xem phần được phân công theo quy trình khảo thí.
- Chuyên viên được xem theo nhiệm vụ và phạm vi tổ chức đã được phê duyệt.
- Kết quả tổng kết dùng xét tiên quyết phải là bản có hiệu lực; không dùng điểm dự thảo.
- Chỉ người được giao xử lý mới xem hồ sơ nội bộ của đợt phúc khảo.

| Chủ thể và quan hệ hợp lệ | Điểm dự thảo | Điểm đã công bố | Toàn bộ bảng điểm sinh viên | Hồ sơ phúc khảo nội bộ |
| --- | --- | --- | --- | --- |
| Sinh viên chính chủ | Không | Có, của mình | Có, phần được công bố của mình | Không mặc định; xem phần được cung cấp cho mình |
| Giảng viên phụ trách lớp | Có, trong lớp/phần được phân công | Có, trong thời hạn phân công | Không mặc định | Chỉ khi được giao xử lý |
| Người chấm một lần thi | Chỉ phần chấm được giao | Theo nhiệm vụ còn hiệu lực | Không | Chỉ khi được giao xử lý |
| Cố vấn học tập | Không | Theo tập sinh viên được phân công | Theo chính sách tư vấn, không kèm mọi hồ sơ nội bộ | Không mặc định |
| Chuyên viên quản lý sinh viên | Không mặc định | Có trong phạm vi được giao | Có nếu nhiệm vụ cần và được cấp | Chỉ khi được giao xử lý |
| Chuyên viên vận hành lớp | Theo nhiệm vụ đối soát được cấp | Trong lớp được giao | Không mặc định | Không mặc định |
| Người xử lý phúc khảo | Phần cần cho vụ việc | Phần liên quan vụ việc | Không mặc định | Chỉ vụ việc được giao |

“Không mặc định” không có nghĩa luôn cấm. Nó có nghĩa phải có một căn cứ cấp quyền riêng, không suy ra từ nhãn vai trò.

Ma trận này chỉ mô tả quyền đọc. Không được dùng nó để tự cấp quyền duyệt điểm, công bố điểm, sửa điểm hoặc ký quyết định.

## 9. Liên thông: giữ nguyên ý nghĩa quyền khi dữ liệu đi qua hệ thống khác

### 9.1. Chủ sở hữu nghiệp vụ và bản sao phục vụ tra cứu

Cần xác định hệ thống nào chịu trách nhiệm cho từng dữ kiện:

- Hệ thống quản lý đào tạo quản lý lần đăng ký và quan hệ học vụ.
- Hệ thống khảo thí có thể quản lý kết quả chấm từng lần thi.
- Nguồn được cơ sở chỉ định quản lý kết quả chính thức và quyết định sửa.
- Hệ thống nhân sự hoặc phân công quản lý nhiệm vụ của giảng viên/chuyên viên.
- Cổng tra cứu chỉ là bản chiếu để hiển thị nếu không được giao thẩm quyền khác.

Đây là phân công minh họa, không bắt buộc mọi cơ sở phải tổ chức hệ thống giống nhau. Điều cần bảo đảm là không có hai nguồn cùng tự nhận kết quả của mình là bản chính thức mà không có quy tắc đối soát.

### 9.2. Dữ liệu trao đổi đủ định danh và truy vết

Một bản ghi kết quả nên giữ được các liên kết phù hợp, chẳng hạn:

| Nhóm | Dữ liệu cần thỏa thuận |
| --- | --- |
| Phạm vi | Mã cơ sở, mã đơn vị, mã chương trình/khóa khi có liên quan |
| Đối tượng học vụ | Mã sinh viên ổn định, học phần và phiên bản, lớp học phần, kỳ học |
| Phát sinh | Mã lần đăng ký, mã lần thi nếu là kết quả thi |
| Hiệu lực | Mã kết quả, số phiên bản, trạng thái, ngày công bố, ngày hiệu lực |
| Căn cứ | Phiên bản chính sách, quyết định duyệt/sửa hoặc công nhận tín chỉ |
| Truy vết | Nguồn phát hành, mã sự kiện, thời điểm cập nhật |

Không phải bên nhận nào cũng được nhận tất cả các trường. Hợp đồng trao đổi phải chọn trường cần cho mục đích cụ thể; đặc biệt, không gửi toàn bộ hồ sơ phúc khảo chỉ để hiển thị một điểm tổng kết.

Không lấy email làm khóa định danh xuyên hệ thống. Cần quy tắc ánh xạ và xử lý khi trùng tài khoản, đổi mã sinh viên hoặc nhập nhầm hồ sơ. Sai ánh xạ danh tính có thể khiến kiểm tra quyền đúng về mặt kỹ thuật nhưng vẫn trả điểm của người khác.

### 9.3. Hai lớp quyền độc lập

Cần kiểm tra cả hai:

1. **Hệ thống nhận có được lấy loại dữ liệu này không?**
2. **Người đang dùng hệ thống nhận có được xem bản ghi và trường dữ liệu đó không?**

Tài khoản tích hợp có quyền đồng bộ không đồng nghĩa mọi người dùng cổng tra cứu được xem mọi dữ liệu đã đồng bộ. Ngược lại, giao diện ẩn nút không đủ nếu API phía sau vẫn trả dữ liệu ngoài phạm vi.

Đối với dịch vụ kiểm tra tiên quyết, có thể chỉ cần câu trả lời “đủ/không đủ/chưa xác định”, phiên bản kết quả và căn cứ áp dụng. Không nhất thiết trả toàn bộ bảng điểm hoặc nhận xét của giảng viên.

## 10. Các tình huống học vụ dễ làm sai phạm vi quyền

### 10.1. Đăng ký hợp lệ, tranh suất cuối và danh sách chờ

Hai sinh viên cùng tranh suất cuối của lớp. Chỉ một lần đăng ký được xác nhận, người còn lại ở danh sách chờ.

- Không dùng sự kiện “đã gửi yêu cầu đăng ký” để coi cả hai đều là người học chính thức trong lớp.
- Giảng viên xem danh sách và điểm theo loại quan hệ được chính sách cho phép; danh sách chờ phải được phân biệt với danh sách học chính thức.
- Sinh viên chờ chỗ không được xem điểm người trong lớp.
- Quyền sinh viên xem kết quả cũ của chính mình không phụ thuộc việc có được nhận vào lớp mới hay không.
- Khi chuyển từ chờ sang được nhận, bản cập nhật quyền phải gắn với lần đăng ký được xác nhận, không tạo một kết quả học tập trùng.

Trạng thái đăng ký là một căn cứ xác định quan hệ lớp học, không thay thế trạng thái công bố điểm.

### 10.2. Tiên quyết, chương trình theo khóa và trùng lịch

Cùng một học phần có thể là tiên quyết trong CT-CNTT-K27-v1 nhưng không phải ở chương trình khác. Dịch vụ đăng ký phải dùng đúng chương trình áp dụng cho sinh viên và kết quả có hiệu lực theo chính sách EDU-A/HV-2027.1.

Quyền xem điểm không cho phép bỏ qua kiểm tra trùng lịch. Ngược lại, việc đủ tiên quyết hoặc không trùng lịch cũng không tự mở quyền xem kết quả của sinh viên khác.

Nếu bản sao điểm chưa cập nhật sau sửa điểm, hệ thống đăng ký phải có cách phân biệt “không đạt” với “chưa xác minh được bản hiện hành”. Không quyết định theo một điểm cũ mà không có quy tắc về độ mới và nguồn thẩm quyền.

### 10.3. Học lại và nhiều lần thi

Không ghi đè điểm lần học cũ bằng điểm lần học lại. Cần biết:

- Ai được xem từng lần đăng ký.
- Ai được xem từng lần thi bên trong lần đăng ký đó.
- Điểm nào đang có hiệu lực ở từng lần học.
- Kết quả nào được chọn để tích lũy theo chương trình/chính sách áp dụng.

Giảng viên lớp học lại cần xem kết quả của lớp đang phụ trách; muốn xem chi tiết lần học trước phải có căn cứ riêng. Sinh viên xem được các lần học đã công bố của mình, nhưng cách thể hiện trên bảng điểm cấp chính thức vẫn theo quy định của cơ sở.

### 10.4. Phúc khảo và sửa điểm sau công bố

Phúc khảo không nhất thiết làm biến mất ngay kết quả đã công bố. Cần xác nhận trong chính sách:

- Trong lúc chờ xử lý, bản nào còn hiệu lực?
- Sinh viên thấy trạng thái vụ việc và tài liệu nào?
- Ai thấy điểm đề xuất trước khi có quyết định?
- Khi quyết định có hiệu lực, các bên nhận thay thế bản nào?
- Bảng điểm đã xuất trước đó được nhận diện là bản lịch sử ra sao?

Tạo hồ sơ phúc khảo chỉ cấp quyền cho vụ việc tương ứng, không cấp quyền đọc mọi phúc khảo của cả khoa. Lý do nội bộ, dữ liệu người chấm và quyết định công bố cho sinh viên phải được phân loại riêng.

### 10.5. Công nhận tín chỉ

Kết quả công nhận tín chỉ có thể được dùng để xét tiên quyết/tích lũy khi quyết định có hiệu lực và chính sách cho phép, dù không có lớp nội bộ hoặc lần thi nội bộ.

Không tạo lớp học phần giả để “khớp” mô hình quyền giảng viên. Nên giữ nguồn kết quả, học phần được công nhận/tương đương, số tín chỉ, quyết định, phiên bản và cách áp dụng cho chương trình. Quyền xem hồ sơ chứng minh từ cơ sở khác có thể hẹp hơn quyền xem kết quả công nhận đã được duyệt.

## 11. Thu hồi quyền, độ trễ và xuất dữ liệu

### 11.1. Thay đổi quan hệ phải có tác động tới quyền

Các sự kiện cần xem xét gồm đổi giảng viên, kết thúc nhiệm vụ, chuyển khoa, rút đăng ký, hủy lớp, sửa ánh xạ tài khoản và thu hồi quyết định cấp quyền.

Yêu cầu không nên chỉ viết “đồng bộ hằng ngày”. Cần chốt:

- Quyền chấm dứt từ thời điểm nào?
- Tối đa bao lâu các hệ thống nhận phải áp dụng?
- Nếu chưa xác minh được phạm vi mới, thao tác nào bị từ chối?
- Ai xử lý quyền tồn tại sai và ai nhận cảnh báo?
- Những bản sao hoặc tệp đã xuất được quản lý ra sao?

Không cam kết rằng thu hồi quyền trên màn hình sẽ thu hồi được một tệp người dùng đã tải. Vì vậy, quyền xuất cần chặt hơn hoặc ít nhất được kiểm soát riêng với quyền xem.

### 11.2. Bản sao chậm không được tự trở thành nguồn quyết định

Thông điệp công bố điểm và thay đổi phân công có thể đến khác thứ tự. Bên nhận cần nhận diện phiên bản, tránh áp dụng bản cũ đè bản mới và có cơ chế đối soát khi thiếu sự kiện.

Ví dụ: giảng viên đã bị thu hồi phân công lúc 10:00 nhưng cổng nhận điểm lúc 10:02. Việc nhận dữ liệu mới không làm sống lại quyền đã thu hồi. Quyền được kiểm tra tại lúc truy cập theo quan hệ có hiệu lực, không chỉ lúc tải dữ liệu về.

Với thao tác nhạy cảm như tải cả bảng điểm hoặc đọc hồ sơ phúc khảo, cơ sở phải xác định mức độ xác minh hiện hành cần thiết. Không tự chọn “được xem tạm” khi dữ liệu phân quyền bị thiếu.

### 11.3. Xem, tìm kiếm, tổng hợp và xuất tệp là các bề mặt khác nhau

Kiểm soát quyền phải áp dụng trên:

- Trang chi tiết và danh sách tìm kiếm.
- API, chức năng tải tệp, in bảng điểm.
- Email/thông báo, dữ liệu xem trước.
- Công cụ báo cáo, kho dữ liệu và đường dẫn chia sẻ.
- Bộ nhớ đệm và phiên truy cập còn tồn tại.

Không để người không có quyền đọc điểm suy ra điểm qua kết quả lọc hoặc tổng hợp nhóm quá nhỏ. Báo cáo chất lượng cần xác định mức tổng hợp phù hợp thay vì mặc định gửi danh sách định danh.

Tệp xuất nên thể hiện phạm vi, thời điểm chốt, phiên bản dữ liệu và người thực hiện theo chính sách. Đường dẫn tải không được trở thành một quyền truy cập vô thời hạn độc lập với người nhận.

## 12. Ghi nhận truy cập mà không tạo thêm nơi lộ điểm

Nhật ký cần đủ phục vụ đối soát:

- Ai hoặc hệ thống nào yêu cầu.
- Vai trò và căn cứ phạm vi được dùng.
- Thao tác, loại dữ liệu và tập đối tượng liên quan.
- Thời điểm, kênh truy cập và kết quả cho phép/từ chối.
- Phiên bản chính sách, nhiệm vụ hoặc quyết định liên quan.
- Với xuất dữ liệu: phạm vi và mã tác vụ xuất.

Không nhất thiết ghi toàn bộ điểm, nhận xét hoặc nội dung bài thi vào nhật ký. Nếu bản ghi nhật ký chứa cùng dữ liệu nhạy cảm như bảng điểm mà nhiều người vận hành có thể đọc, hệ thống chỉ chuyển rủi ro sang chỗ khác.

Quyền xem nhật ký cũng cần được cấp theo nhiệm vụ. Việc điều tra một truy cập sai không tự cho người điều tra quyền duyệt, sửa hoặc công bố kết quả.

Các cảnh báo có ích gồm xuất dữ liệu vượt mẫu sử dụng được cho phép, tài khoản hết phân công vẫn truy cập, và số lượng từ chối tăng sau thay đổi quyền. Chúng là tín hiệu để kiểm tra, không tự kết luận người dùng có hành vi sai.

## 13. Sản phẩm mẫu: phiếu quyền đọc và kết quả phúc khảo tại EDU-A

### 13.1. Dữ kiện

Cơ sở giả định EDU-A áp dụng HV-2027.1 cho chương trình CT-CNTT-K27-v1:

- Học phần CSDL-201 thuộc chương trình K27.
- Lớp học phần CSDL-201-01 mở ở kỳ HK1-2027.
- Sinh viên S01 có lần đăng ký R01 được xác nhận vào lớp.
- Sinh viên S02 đang chờ chỗ, chưa có lần đăng ký được xác nhận vào lớp.
- Giảng viên G01 phụ trách lớp đến hết ngày 20/12/2027; kể từ 21/12, quyền giảng viên của G01 với lớp chấm dứt.
- Cố vấn C01 được giao tư vấn S01 đến hết kỳ, được xem kết quả đã công bố nhưng không được xem điểm dự thảo hoặc hồ sơ chấm nội bộ.
- Chuyên viên Q01 quản lý sinh viên K27 thuộc chương trình này, được xem kết quả chính thức phục vụ theo dõi tiến độ; không được xem điểm dự thảo.
- Kết quả tổng kết của R01 phiên bản v1 là 5,0, đã công bố và có hiệu lực.
- Sinh viên S01 nộp phúc khảo. Điểm đề xuất v2 là 6,0 nhưng chưa được duyệt và chưa có hiệu lực.
- Trong lúc chờ phúc khảo, v1 vẫn có hiệu lực theo HV-2027.1.
- Người được giao xử lý phúc khảo P01 được xem các bản liên quan vụ việc; G01 không thuộc tổ xử lý.
- Học phần tiếp theo yêu cầu CSDL-201 đạt từ 5,5 theo CT-CNTT-K27-v1. Không có kết quả khác được công nhận để đáp ứng điều kiện này.
- Ngày 22/12/2027, hệ thống cổng vẫn giữ bản sao phân công cũ của G01. Nguồn quản lý phân công đã ghi đúng ngày kết thúc.
- Các quan hệ, nhiệm vụ còn lại nêu trên vẫn có hiệu lực tại ngày 22/12.

Đây là bộ dữ kiện riêng của bài tập; không suy ra ngưỡng đạt hoặc thời hạn phân công cho cơ sở khác.

### 13.2. Các câu hỏi rà soát đầu vào

1. Ngày 22/12, S01, G01, C01, Q01 và P01 được xem v1, v2 ở mức nào?
2. S02 có được xem điểm của lớp chỉ vì đang ở danh sách chờ không?
3. Dịch vụ đăng ký có được dùng v2 = 6,0 để kết luận S01 đủ tiên quyết không?
4. Nếu cổng còn bản sao phân công cũ, trường hợp G01 phải xử lý thế nào?
5. Khi v2 được duyệt, công bố và có hiệu lực, cần cập nhật gì để không mất lịch sử v1?
6. Nếu G01 yêu cầu tải cả bảng điểm của S01 để “tham khảo”, quan hệ nào đang thiếu?

### 13.3. Kết quả phân tích theo từng chủ thể

| Chủ thể | v1 đã công bố, có hiệu lực | v2 mới đề xuất |
| --- | --- | --- |
| S01 | Được xem của chính mình | Chưa được xem như điểm đã công bố; chỉ xem thông tin tiến độ phúc khảo được chính sách cho phép |
| G01 | Không còn quyền theo phân công đã hết hạn | Không, cũng không có phân công xử lý phúc khảo |
| C01 | Được xem cho S01 trong nhiệm vụ tư vấn | Không |
| Q01 | Được xem trong nhiệm vụ quản lý K27 | Không |
| P01 | Được xem bản liên quan vụ việc | Được xem trong phạm vi xử lý phúc khảo, không biến nó thành bản chính thức |

- **S02:** danh sách chờ không cấp quyền xem điểm của lớp hoặc điểm S01. Sinh viên vẫn có quyền xem các kết quả được công bố của chính mình nếu có.
- **Tiên quyết:** dùng v1 = 5,0 nên chưa đạt ngưỡng 5,5 theo dữ kiện. Không lấy đề xuất v2 để cho đăng ký. Nếu sau đó v2 có hiệu lực, phải đánh giá lại bằng bản mới; được tiên quyết không đồng nghĩa đã có chỗ hoặc không trùng lịch.
- **G01 và bản sao chậm:** không cấp quyền dựa trên quan hệ đã hết hạn. Cần xác minh với nguồn có thẩm quyền hoặc từ chối khi không bảo đảm kiểm tra hiện hành, đồng thời sửa đồng bộ. Không dùng dữ kiện cũ như ngoại lệ ngầm.
- **Khi v2 có hiệu lực:** giữ v1 là bản lịch sử được thay thế, ghi căn cứ quyết định, phiên bản và thời điểm; cập nhật bản hiển thị, kết quả tích lũy và các phép xét phụ thuộc theo chính sách. Không xóa v1 hoặc gắn v2 vào sai lần đăng ký/lần thi.
- **Yêu cầu tải toàn bộ bảng điểm:** thiếu căn cứ nhiệm vụ và phạm vi cho bảng điểm đầy đủ; phân công dạy lớp vốn đã kết thúc cũng không cấp quyền đó. Một lý do chung chung không thay thế quyết định cấp quyền.

### 13.4. Phiếu đầu ra và nhánh hoàn tất sau phúc khảo

Phiếu **EDUA-READ-R01-01** dưới đây tổng hợp chính bộ dữ kiện của mục 13.1 tại ngày 22/12/2027. Mỗi yêu cầu được xét riêng; không cấp cho một người toàn bộ hợp quyền của những người khác trong bảng. Không bổ sung ngày giờ hoặc quyết định chưa có trong đầu vào.

| Thành phần phiếu | Kết quả có thể đối chiếu |
| --- | --- |
| Phạm vi học vụ | EDU-A; CT-CNTT-K27-v1; HV-2027.1; CSDL-201; lớp CSDL-201-01; HK1-2027; lần đăng ký R01 của S01 |
| Bản điểm hiện hành | v1 = 5,0, đã công bố và có hiệu lực; v2 = 6,0 chỉ là đề xuất phúc khảo |
| Đầu ra cho S01 | Hiển thị v1 của R01 và phần tiến độ phúc khảo được cho phép; không hiển thị v2 như kết quả đã công bố hoặc hồ sơ chấm nội bộ |
| Đầu ra cho G01 | Từ chối cả v1 lẫn v2 theo quan hệ giảng dạy: phân công đã hết; không có phân công phúc khảo |
| Đầu ra cho C01 và Q01 | Chỉ v1 trong nhiệm vụ đang có hiệu lực của từng người; không kèm điểm đề xuất hoặc tài liệu nội bộ |
| Đầu ra cho P01 | Cho xem v1/v2 và phần hồ sơ cần cho vụ việc được giao; v2 vẫn mang trạng thái đề xuất |
| Đầu ra cho S02 | Không trả điểm S01 hoặc cả lớp vì quan hệ chờ chỗ không cấp quyền đọc; không cản việc xem điểm chính chủ khác đã công bố nếu có |
| Đầu ra dịch vụ tiên quyết | Chưa đạt vì 5,0 < 5,5; trả kết luận cùng căn cứ v1/HV-2027.1/CT-CNTT-K27-v1, không gửi cả hồ sơ phúc khảo |
| Việc phải xử lý | Sửa bản chiếu phân công cũ của G01, xác minh nguồn hiện hành trước mọi yêu cầu nhạy cảm; không tạo ngoại lệ cho phép tạm |
| Dấu vết quyết định | Chủ thể và thao tác; R01; căn cứ phân công/nhiệm vụ; phiên bản điểm và chính sách; ngày kiểm tra thực tế; cho phép/từ chối và mã lý do; không chép giá trị điểm hoặc toàn hồ sơ vào nhật ký dùng chung |

**Nhánh đầu-cuối sau khi xử lý hợp lệ.** Giả định bổ sung riêng cho bước kế tiếp: v2 đã được duyệt, công bố và có hiệu lực; các nhiệm vụ của S01, C01, Q01, P01 và việc hết quyền G01 giữ như trước. Nguồn kết quả phát hành bản thay thế đúng R01, bên nhận xác nhận áp dụng v2 làm hiện hành và giữ v1 như lịch sử. S01, C01 và Q01 nhận v2 theo phạm vi đọc đã được cấp; P01 chỉ giữ quyền theo nhiệm vụ vụ việc còn hiệu lực. Dịch vụ tiên quyết đánh giá lại 6,0 ≥ 5,5 nên đạt điều kiện này, nhưng vẫn phải kiểm tra trùng lịch và suất/lần đăng ký của học phần sau. G01 vẫn không được đọc: điểm mới đến không làm phát sinh một phân công mới.

Ba lựa chọn thiết kế có chủ đích:

1. **Gắn quyền với quan hệ và thời điểm truy cập, không với lần tải dữ liệu.** Nhờ vậy bản chiếu cũ không khiến G01 được đọc sau khi nhiệm vụ hết hạn, và sự kiện điểm mới không mở lại quyền cũ.
2. **Tách bản được đọc khỏi bản được dùng xét điều kiện.** P01 có thể xem đề xuất 6,0 để xử lý vụ việc nhưng dịch vụ đăng ký vẫn dùng 5,0 khi v1 còn hiệu lực; nhìn thấy dữ liệu không trao quyền công nhận dữ liệu đó.
3. **Tách đầu ra theo mục đích và lưu căn cứ thay vì sao chép toàn bộ hồ sơ.** Dịch vụ tiên quyết nhận kết luận và phiên bản, người tư vấn nhận điểm đã công bố; việc đối soát quyền vẫn có đủ dấu vết mà không tạo một kho điểm mới trong nhật ký.

**Hai trường hợp biên.** Nếu nguồn phân công không truy vấn được và cổng không chứng minh được quan hệ hiện hành, yêu cầu G01 phải được giữ ở trạng thái chưa thể xác minh quyền và không trả dữ liệu; lỗi hạ tầng không được ghi thành kết luận có quyền. Nếu nhận lại thông điệp v1 sau khi đã xác nhận v2 hiện hành, không làm v1 sống lại; kiểm tra lại quyền và trạng thái kết quả trên cùng căn cứ trước lần trả dữ liệu tiếp theo, giữ v1 cho truy vết lịch sử theo quyền riêng.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
| --- | --- | --- |
| Cứ có vai trò giảng viên là xem mọi kết quả cùng mã học phần | Bỏ qua lớp, kỳ và thời hạn; người từng dạy có thể nhận điểm ngoài nhiệm vụ | Đối chiếu phân công có định danh, phạm vi lớp/phần việc và hiệu lực tại lúc đọc, không chỉ khớp tên vai trò |
| Lấy quyền của tài khoản đồng bộ làm quyền cho mọi người dùng cổng | Một đường tích hợp rộng bị biến thành quyền đọc toàn trường | Kiểm tra riêng quyền hệ thống nhận và quyền người truy cập theo từng bản ghi, trường và thao tác |
| Cho sinh viên thấy mọi điểm đã duyệt | Duyệt và công bố không nhất thiết cùng thời điểm; điểm chưa công bố bị đưa ra trước chính sách | Kiểm tra trạng thái và mốc công bố của đúng nhóm điểm, không dùng một cờ “đã lưu” thay cho điều kiện đọc |
| Dùng bản chiếu phân công cũ hoặc sự kiện mới để cho xem tạm | Quan hệ đã hết bị giữ lại hoặc hồi sinh; thông tin đến mới bị lẫn với quyền mới | Xác minh căn cứ hiện hành; không trả điểm nếu không chứng minh được quyền, đồng thời sửa luồng đồng bộ và lưu nguyên nhân |
| Có quyền xem một lớp nên được xuất bảng điểm đầy đủ | Phạm vi dữ liệu, số người và mục đích đã đổi; tệp mang dữ liệu vượt nhiệm vụ | Kiểm quyền xuất riêng và giới hạn cả tập người lẫn trường; không giải quyết bằng cách chỉ ẩn nút |
| Sửa v1 thành 6,0 khi v2 mới là đề xuất | Mất lịch sử và sử dụng kết quả chưa có hiệu lực cho tiên quyết | Giữ hai phiên bản/trạng thái; chỉ thay bản hiện hành sau căn cứ hợp lệ và chạy lại các phép xét phụ thuộc |
| Ghi nguyên điểm, nhận xét và bài thi vào nhật ký mọi người vận hành đều xem | Nhật ký trở thành một nơi phát tán dữ liệu ngoài mục đích | Ghi định danh/căn cứ/phiên bản/kết quả quyết định; giữ quyền tra bằng chứng riêng và không mặc định sao chép nội dung nhạy cảm |

## Bài thực hành

Mỗi bài là một bộ dữ kiện độc lập tại EDU-A. Dùng chương trình và phiên bản chính sách được nêu ở từng bài, không cộng dồn thay đổi giữa các bài. Không cần thực hiện truy cập vào hệ thống thật để giải; sản phẩm là bảng quyết định hoặc tiêu chí nghiệm thu.

### Bài 1. Chính chủ và nhóm điểm chưa công bố

Theo HV-A.1 của CT-A-K27-v1, sinh viên được đọc điểm đã công bố của chính mình, không đọc điểm chưa công bố hoặc điểm người khác. Tài khoản U11 được ánh xạ đã xác minh tới S11. R11 của S11 có v1 = 7,0 đã công bố; v2 = 8,0 đã duyệt nhưng chưa đến mốc công bố, chưa thay v1 hiện hành. R12 thuộc S12 có điểm đã công bố. U11 yêu cầu đọc các bản nêu trên qua cổng.

Hãy lập ba hàng đầu ra cho R11/v1, R11/v2 và R12; chỉ rõ có trả giá trị không, căn cứ và thông tin tối thiểu của lần đọc được phép. Không giả định U11 có vai trò quản lý.

### Bài 2. Ngày biên phân công và bản sao chậm

G22 được phân công chỉ lớp L22, kỳ HK2-2027, theo PC22. HV-B.2 quy định quyền đọc lớp tồn tại trong khoảng **[01/05/2027 00:00, 01/06/2027 00:00)** theo giờ cơ sở; không có thời gian gia hạn hoặc nhiệm vụ khác. Kết quả E22 đã công bố, dữ liệu phân công trên nguồn chính thức đầy đủ. Cổng vẫn giữ bản chiếu ghi “đang phụ trách”. Hai yêu cầu đọc độc lập đến lúc 31/05/2027 23:59 và 01/06/2027 00:00.

Lập bảng quyết định cho hai mốc và yêu cầu đối soát bản chiếu; ghi rõ có cần xóa điểm E22 để chấm dứt quyền G22 không.

### Bài 3. Công nhận tín chỉ không có lớp nội bộ

S33 có quyết định CN33 đang hiệu lực, công nhận học phần HP33 của CT-C-K27-v1 với 3 tín chỉ, trạng thái hoàn thành, không quy đổi điểm. HV-C.3 cho S33 xem kết quả công nhận đã công bố; cố vấn C33 đang được giao S33 được xem mã học phần, tín chỉ, trạng thái và căn cứ quyết định để tư vấn nhưng không được đọc hồ sơ chứng minh nguồn. Giảng viên G33 dạy một lớp nội bộ cùng HP33 nhưng không được giao S33 hoặc xử lý CN33. Tài liệu chứng minh nguồn chỉ cấp cho người đang được giao thẩm định; không ai trong ba người được nêu có nhiệm vụ này.

Xuất bảng dữ liệu được đọc của S33, C33 và G33; phân biệt kết quả công nhận với tài liệu chứng minh. Giải thích vì sao không tạo một lớp hoặc điểm số giả để cấp quyền.

### Bài 4. Thiết kế kiểm soát xuất và cập nhật quyền

Q44 quản lý S41 và S42 theo NV44 có hiệu lực; không quản lý S43. HV-D.4 cho Q44 xem điểm đã công bố của hai sinh viên được giao và xuất đúng các trường mã sinh viên, học phần, trạng thái kết quả. Chính sách cho phép tạo tệp chỉ chứa phần hợp lệ sau khi thông báo rõ phần loại khỏi yêu cầu; không cho xuất điểm số hoặc hồ sơ phúc khảo. Tài khoản tích hợp đã được phép nhận cả ba hồ sơ. Yêu cầu xuất gồm S41, S42, S43 cùng điểm số và tài liệu phúc khảo; ngay trước khi kết xuất, nguồn hiện hành xác nhận NV44 chỉ còn S41, thay thế phạm vi cũ. Mọi điểm trong ca đã công bố, ánh xạ danh tính đúng.

Thiết kế ít nhất bốn tiêu chí Given–When–Then phủ phạm vi mới, trường dữ liệu, sự kiện cũ đến sau và nhật ký. Nêu nội dung tệp tối đa được tạo, hành động thông báo phần bị loại và điều kiện xử lý nếu nguồn quyền không xác minh được. Không dùng quyền đồng bộ để bỏ qua NV44.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Bài 1:** Cho đọc R11/v1 = 7,0 vì U11 là S11, đúng kết quả chính chủ và đã công bố; đầu ra cần mã học phần/lần đăng ký R11, phiên bản v1, trạng thái và giá trị được phép. Không trả 8,0 của v2 vì điều kiện công bố chưa đạt; không trả R12 vì sai chủ thể. Ghi lại căn cứ và kết quả mỗi yêu cầu, không cần chép ba giá trị điểm vào nhật ký chung.
2. **Bài 2:** 23:59 ngày 31/05 nằm trong khoảng phân công nên cho đọc E22 của L22; 00:00 ngày 01/06 là biên kết thúc không bao gồm nên từ chối theo PC22/HV-B.2. Sửa bản chiếu và ngăn dùng trạng thái cũ tại lúc đọc; không xóa E22, vì hiệu lực dữ liệu kết quả và hiệu lực quan hệ đọc là hai vấn đề riêng. Không tự thêm một ngày gia hạn do cổng chưa đồng bộ.
3. **Bài 3:** S33 được xem kết quả công nhận của mình đã công bố, thể hiện CN33/HP33/3 tín chỉ/hoàn thành/không quy đổi điểm; không được suy ra quyền đọc tài liệu nguồn. C33 được đúng bốn nhóm thông tin đã cấp và căn cứ CN33 cho S33 trong nhiệm vụ còn hiệu lực, không nhận hồ sơ chứng minh. G33 không được đọc CN33 chỉ vì đang dạy cùng mã HP33; không có quan hệ thích hợp. Tạo lớp hoặc điểm giả sẽ bịa căn cứ, làm sai lịch sử và quyền; giữ riêng đối tượng quyết định công nhận với cách đọc được chính sách cho phép.
4. **Bài 4:** Bốn tiêu chí mẫu:
   - **Given** nguồn NV44 mới chỉ bao phủ S41, **When** chuẩn bị xuất, **Then** đánh giá theo nguồn mới và loại S42/S43, không thừa hưởng phạm vi cũ hoặc phạm vi tài khoản tích hợp.
   - **Given** chỉ S41 còn hợp lệ, **When** chọn trường cho tệp, **Then** chỉ có mã S41, học phần và trạng thái; không có cột điểm số hoặc tài liệu phúc khảo. Thông báo phần người/trường đã bị loại mà không tiết lộ nội dung bị hạn chế; nếu cần đủ dữ liệu, chuyển đầu mối cấp quyền hợp lệ chứ không tự mở rộng.
   - **Given** NV44 mới đã áp dụng, **When** nhận lại thông tin phạm vi cũ, **Then** không mở lại quyền với S42; yêu cầu sau phải xác minh trên căn cứ còn hiệu lực.
   - **Given** tác vụ xuất hoàn tất, **When** đối soát nhật ký, **Then** thấy Q44, tác vụ, phiên bản NV44/HV-D.4, phạm vi/trường được xuất và kết quả, không có giá trị điểm hoặc toàn hồ sơ. Nếu trước kết xuất không xác minh được nguồn quyền, không tạo tệp cho xem tạm; ghi đầu việc xác minh, không kết luận có quyền từ bản sao cũ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một tên vai trò như “giảng viên” chưa đủ để cho đọc điểm?
2. Quyền của hệ thống nhận dữ liệu và quyền người dùng hệ thống nhận khác nhau ở đâu?
3. Đã duyệt nhưng chưa công bố có đồng nghĩa sinh viên được xem không?
4. Vì sao thay phiên bản điểm hiện hành không được tự làm sống lại quyền giảng viên đã hết?
5. Một kết quả công nhận không có lớp nội bộ phải bị ẩn với mọi người hay cần mô hình quyền nào?
6. Bằng chứng cho phép đọc cần giữ gì để đối soát mà không phát tán thêm điểm?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Vai trò chưa chỉ rõ lớp, kỳ, phần việc, sinh viên, mục đích hay thời hạn. Cần quan hệ có hiệu lực và loại dữ liệu/thao tác phù hợp trước khi đưa ra quyết định.
2. Hệ thống nhận được phép đồng bộ loại dữ liệu phục vụ chức năng đã duyệt; người dùng vẫn phải qua kiểm tra riêng về bản ghi, trường và nhiệm vụ. Quyền rộng của tích hợp không lan sang mọi người trong cổng.
3. Không. Phải đối chiếu chính sách và mốc công bố của đúng loại điểm; duyệt là một căn cứ khác với cho người học đọc. Không dùng cờ chung để bỏ qua sự tách biệt này.
4. Thay điểm làm đổi kết quả và phép xét phụ thuộc, không tạo nhiệm vụ giảng dạy mới. Quyền vẫn phải được kiểm tra theo quan hệ còn hiệu lực tại lúc truy cập.
5. Cần quyền gắn với người học, quyết định công nhận và nhiệm vụ được phê duyệt, tách kết quả đã công bố khỏi hồ sơ chứng minh nguồn. Không tạo lớp giả để ép vào quyền của giảng viên.
6. Giữ định danh chủ thể/đối tượng, thao tác/mục đích, căn cứ quan hệ và chính sách, phiên bản, thời điểm và kết quả cho phép/từ chối. Nội dung điểm hoặc tài liệu chỉ được tra trong nguồn và phạm vi cho phép, không sao chép mặc định vào nhật ký.

</details>

## 14. Tiêu chí nghiệm thu nghiệp vụ

Một đặc tả đủ rõ nên kiểm chứng được các trường hợp sau:

| Tình huống kiểm tra | Kết quả mong đợi theo chính sách đã chọn |
| --- | --- |
| Sinh viên thay mã người học trong yêu cầu | Không trả điểm của người khác |
| Sinh viên xem hai lần học cùng học phần | Phân biệt đúng lần đăng ký, không ghi đè |
| Giảng viên cùng dạy học phần ở lớp khác | Không được suy ra quyền với lớp ngoài phân công |
| Chuyên viên khoa quản lý học phần yêu cầu bảng điểm toàn bộ sinh viên lớp | Chỉ cấp phần được nhiệm vụ cho phép, không tự mở rộng |
| Điểm đã duyệt nhưng chưa công bố | Sinh viên không thấy nếu chưa đến mốc công bố theo chính sách |
| Người dùng đổi từ vai trò sinh viên sang giảng viên | Mỗi yêu cầu được xét theo quan hệ tương ứng, không cộng dồn phạm vi tùy tiện |
| Thu hồi phân công nhưng phiên đăng nhập còn sống | Quyền truy cập chấm dứt theo thời hạn áp dụng đã đặc tả |
| Nhận lại sự kiện phiên bản cũ sau sửa điểm | Không làm điểm cũ trở thành kết quả hiện hành |
| API và chức năng xuất tệp cùng truy vấn | Cùng tuân thủ giới hạn bản ghi và trường dữ liệu; quyền xuất được kiểm tra riêng |
| Công nhận tín chỉ không có lớp nội bộ | Vẫn tra cứu và xét điều kiện đúng theo quyết định có hiệu lực |
| Đổi chương trình áp dụng hoặc chính sách | Không dùng nhầm quy tắc của khóa khác; giữ căn cứ của kết quả lịch sử |
| Dữ liệu phân quyền không đầy đủ | Không mặc định mở quyền; có cách xác minh hoặc xử lý lỗi rõ ràng |

## Checklist nghiệm thu / rà soát

- [ ] Ánh xạ được tài khoản tới đúng mã sinh viên hoặc nhân sự ổn định, có cách xử lý sai ánh xạ.
- [ ] Đối tượng đọc phân biệt học phần, lớp, kỳ, lần đăng ký, lần thi và phiên bản kết quả.
- [ ] Chính sách được chốt theo cơ sở, chương trình/khóa và thời điểm áp dụng, không suy từ tên vai trò.
- [ ] Quyền sinh viên chỉ bao phủ kết quả chính chủ và nhóm thông tin đã được công bố theo chính sách.
- [ ] Phân công giảng viên, cố vấn, người chấm và đơn vị quản lý có phạm vi và thời hạn kiểm chứng được.
- [ ] Điểm đề xuất phúc khảo không bị dùng như kết quả hiện hành để xét tiên quyết hoặc tốt nghiệp.
- [ ] Quyền xem kết quả công nhận tách khỏi quyền đọc chứng từ nguồn, không tạo lớp hoặc điểm giả.
- [ ] Quyền tài khoản tích hợp không bị coi là quyền của mọi người dùng hệ thống nhận.
- [ ] Quyền đọc, xuất, sửa, duyệt và công bố được kiểm tra riêng, nhất quán trên các đầu ra.
- [ ] Nguồn quyền thiếu hoặc chưa xác minh không làm phát sinh quyền cho xem tạm; có đầu mối xử lý rõ.
- [ ] Thu hồi, thay phạm vi và sự kiện cũ đến sau không mở lại quyền đã hết hoặc điểm đã được thay thế.
- [ ] Nhật ký đủ căn cứ đối soát mà không chép điểm, nhận xét hoặc toàn hồ sơ nhạy cảm vào nơi dùng chung.

## 15. Những quyết định phải chốt trước khi liên thông

Trước khi nghiệm thu, cơ sở đào tạo cần có câu trả lời cụ thể cho các điểm sau:

1. Nguồn nào xác nhận danh tính, phân công và kết quả chính thức?
2. Phiên bản chính sách nào áp dụng cho cơ sở, khóa, chương trình và loại kết quả đang xét?
3. Sinh viên được xem loại điểm nào ở mỗi trạng thái công bố?
4. Giảng viên, cố vấn và chuyên viên được xem theo quan hệ nào; quan hệ đó hết hiệu lực lúc nào?
5. Đơn vị quản lý sinh viên và đơn vị quản lý học phần được phân biệt ra sao?
6. Ai được xem lịch sử, hồ sơ phúc khảo và chứng từ công nhận tín chỉ?
7. Quyền xem, xuất tệp, duyệt, sửa và công bố đã được tách riêng chưa?
8. Các hệ thống nhận xử lý thu hồi quyền, bản sao chậm và sự kiện sai thứ tự thế nào?
9. Phép xét tiên quyết/tốt nghiệp dùng kết quả có hiệu lực nào, theo chương trình của khóa nào?
10. Có thể chứng minh căn cứ của một lần cho xem hoặc từ chối mà không phát tán thêm điểm số không?

**Điểm cốt lõi:** quyền xem điểm là sự kết hợp giữa danh tính, quan hệ học vụ, phạm vi tổ chức, trạng thái kết quả và phiên bản chính sách. Liên thông chỉ đúng khi các hệ thống giữ được cả ý nghĩa của kết quả lẫn giới hạn người được xem nó, thay vì chỉ sao chép các con số.

## Tài liệu tham khảo

Các nguồn dưới đây là khung tham khảo về quyền và trao đổi dữ liệu, không xác lập HV-2027.1 là chính sách thật hay áp đặt một quyền xem điểm chung cho mọi cơ sở. Khi triển khai phải đối chiếu quy chế của cơ sở, quyết định phân công, phạm vi chương trình và căn cứ bảo vệ dữ liệu đang áp dụng.

1. **NIST, SP 800-162 — Guide to Attribute Based Access Control (ABAC) Definition and Considerations.** Tra cách quyết định quyền từ thuộc tính chủ thể, đối tượng, thao tác và điều kiện; dùng để kiểm tra vì sao nhãn vai trò không thay được quan hệ học vụ có hiệu lực. [Trang xuất bản chính thức NIST](https://csrc.nist.gov/pubs/sp/800/162/upd2/final).
2. **1EdTech, OneRoster 1.2 Gradebook REST/JSON Binding, Security Framework và Scopes.** Tra sự tách biệt phạm vi dịch vụ đọc với thao tác khác và các đối tượng kết quả khi liên thông; không coi scope tích hợp là quy chế cho từng sinh viên/giảng viên, cũng không mặc định mô hình này thay thế đầy đủ nghiệp vụ đại học Việt Nam. [Đặc tả chính thức OneRoster](https://standards.1edtech.org/oneroster/specifications/standards/v1p2/services/gradebook/rest).
3. **W3C, PROV-DM: The PROV Data Model.** Tra khái niệm dữ liệu, hoạt động, chủ thể chịu trách nhiệm và quan hệ phiên bản để thiết kế dấu vết nguồn điểm/quyết định; PROV mô tả nguồn gốc, không tự cấp quyền xem nội dung. [Khuyến nghị W3C](https://www.w3.org/TR/prov-dm/).
