# Chuyển cơ sở học và lịch sử đơn vị quản lý

> **Trọng tâm bài học:** Phân tích một lần chuyển cơ sở theo hồ sơ đào tạo, phạm vi trách nhiệm và thời điểm hiệu lực, không chỉ thay mã đơn vị hiện tại. **Nguyên tắc cốt lõi:** Mỗi thay đổi phải truy được quyết định và phiên bản chính sách của cơ sở đào tạo, đồng thời bảo toàn lịch sử chương trình, lần đăng ký, lần thi và nghĩa vụ đang mở.

## Mục tiêu học tập

- Phân biệt chuyển địa điểm học, chuyển đơn vị quản lý và chuyển sang cơ sở đào tạo khác qua phạm vi dữ liệu bị tác động.
- Mô tả trạng thái, thẩm quyền và các mốc phê duyệt, hiệu lực, bàn giao của một lần chuyển.
- Thiết kế các khoảng phân công quản lý không chồng lấn và tái hiện đơn vị chịu trách nhiệm tại một thời điểm.
- Kiểm chứng tiên quyết theo chương trình của khóa, lịch học/thi, sức chứa và danh sách chờ trước khi kích hoạt chuyển.
- Lập bộ bàn giao giữ đúng nguồn gốc lần đăng ký, lần thi, học lại, phúc khảo, tài chính và công nhận tín chỉ.

## 1. Phạm vi

Chuyển cơ sở học là thay đổi nơi người học được tổ chức đào tạo, được quản lý hoặc cả hai. Một yêu cầu có vẻ đơn giản như “chuyển sinh viên sang cơ sở B” có thể ảnh hưởng đến chương trình áp dụng, lớp học phần, lịch học, thi, thu học phí, quyền truy cập hồ sơ và trách nhiệm xác nhận kết quả.

Bài học tập trung vào nghiệp vụ hồ sơ người học trong quản lý đào tạo, không trình bày lại các kỹ thuật BA tổng quát. Quy tắc kiểm chứng phải gắn với cơ sở đào tạo và phiên bản chính sách để trả lời được “ai quản lý hồ sơ này tại thời điểm đó?” và “quyết định nào làm thay đổi trách nhiệm?”.

> Các mã trường, chương trình và chính sách dưới đây là dữ liệu giả định phục vụ học tập. Đây không phải quy định học vụ dùng chung. Khi triển khai, phải thay bằng quy định được cơ sở đào tạo có thẩm quyền ban hành, đúng phiên bản và phạm vi áp dụng.

## 2. “Chuyển cơ sở” có thể là ba nghiệp vụ khác nhau

| Trường hợp | Bản chất thay đổi | Điều không được tự suy ra |
|---|---|---|
| Đổi địa điểm học trong cùng cơ sở đào tạo | Địa điểm tham gia học thay đổi, đơn vị quản lý có thể giữ nguyên | Không mặc nhiên đổi chương trình, mã sinh viên hoặc nơi thu học phí |
| Đổi đơn vị quản lý trong cùng cơ sở đào tạo | Chuyển trách nhiệm chính từ đơn vị A sang B; có thể kèm đổi nơi học | Không mặc nhiên chuyển toàn bộ lớp học phần và lần thi sang B |
| Chuyển sang cơ sở đào tạo khác | Nơi tiếp nhận có quy trình tiếp nhận, hồ sơ và chính sách riêng | Không mặc nhiên giữ mã hồ sơ nội bộ, công nhận toàn bộ tín chỉ hoặc xóa hồ sơ tại nơi đi |

Trong bài, **cơ sở đào tạo** là tổ chức chịu trách nhiệm đào tạo theo phạm vi quản lý của mình; **cơ sở học** là địa điểm hoặc campus tổ chức học. Cần chốt cách dùng thuật ngữ với từng tổ chức vì tên gọi thực tế có thể khác.

Ví dụ: một trường có cơ sở Bắc và cơ sở Nam. Sinh viên đến cơ sở Nam học một học phần nhưng vẫn do phòng quản lý người học cơ sở Bắc phụ trách. Đó chưa chắc là một lần chuyển đơn vị quản lý.

Ngược lại, một đơn vị được giao quản lý hồ sơ từ ngày 20/08, còn người học hoàn thành vài lớp đang học ở địa điểm cũ. Hai sự kiện có ngày hiệu lực khác nhau và phải được ghi nhận riêng.

### Không gộp tất cả trách nhiệm thành một trường “đơn vị”

Một hồ sơ có thể đồng thời liên quan đến:

- **Đơn vị quản lý chính:** chịu trách nhiệm theo dõi tình trạng học vụ của hồ sơ.
- **Đơn vị chuyên môn:** phụ trách chương trình hoặc ngành học.
- **Đơn vị mở lớp học phần:** tổ chức giảng dạy một lớp cụ thể.
- **Đơn vị tổ chức thi:** phụ trách một đợt hoặc lần thi.
- **Đơn vị thu và đối soát học phí:** quản lý các nghĩa vụ tài chính trong phạm vi được giao.
- **Đơn vị lưu trữ hồ sơ:** bảo quản hồ sơ gốc hoặc tài liệu đã tiếp nhận.

Chuyển đơn vị quản lý chính không tự động thay thế các trách nhiệm còn lại. Nếu mô hình chỉ có một mã đơn vị rồi thay thế mã này ở mọi dữ liệu, báo cáo quá khứ và phân quyền rất dễ sai.

## 3. Đơn vị được chuyển quản lý cái gì?

### 3.1. Gắn với hồ sơ đào tạo, không chỉ với con người

Một người có thể có nhiều hồ sơ đào tạo: hai chương trình đồng thời, học lại sau một đợt tuyển sinh mới hoặc học tại các tổ chức khác nhau. Vì vậy, phạm vi chuyển cần chỉ rõ:

- Người học và hồ sơ đào tạo bị tác động.
- Cơ sở đào tạo sở hữu hồ sơ.
- Khóa tuyển sinh, chương trình và phiên bản chương trình áp dụng.
- Đơn vị quản lý đi, đơn vị quản lý đến.
- Loại trách nhiệm được chuyển.
- Thời điểm bắt đầu và, nếu có, kết thúc trách nhiệm.

Quy tắc “một đơn vị quản lý chính tại một thời điểm” chỉ có ý nghĩa khi biết **một hồ sơ nào, loại trách nhiệm nào và trong phạm vi tổ chức nào**. Không nên áp quy tắc này cho toàn bộ danh tính người học.

### 3.2. Phân biệt các đối tượng học vụ liên quan

| Đối tượng | Ví dụ | Ý nghĩa khi chuyển |
|---|---|---|
| Học phần | Cấu trúc dữ liệu, mã CS201 | Đơn vị kiến thức trong danh mục, không phải một chỗ học cụ thể |
| Lớp học phần | CS201-N02 ở học kỳ HK1-2027 | Có đơn vị mở lớp, lịch, sức chứa và danh sách học |
| Kỳ học | HK1-2027 | Phạm vi thời gian học vụ theo lịch của tổ chức |
| Lần đăng ký | DK-1048 của người học vào CS201-B01 | Ghi lại một hành vi đăng ký với trạng thái, điều kiện và thời điểm kiểm tra |
| Lần thi | THI-204 gắn với đối tượng dự thi hợp lệ | Có lịch, điều kiện dự thi, kết quả và trách nhiệm xử lý riêng |
| Kết quả hoặc quyết định công nhận tín chỉ | CN-007 cho kết quả đã đạt ở nơi khác | Cần căn cứ đối sánh và chính sách của nơi tiếp nhận |

Việc chuyển cơ sở học không có nghĩa là chuyển “học phần CS201” sang một mã lớp mới rồi xóa lần đăng ký cũ. Một học phần có thể mở nhiều lớp trong cùng kỳ; một người học có thể có nhiều lần đăng ký qua các kỳ và nhiều lần thi trong phạm vi chính sách cho phép.

Lịch sử học lại phải giữ được các lần đăng ký trước. Đổi đơn vị quản lý không được làm biến mất lần chưa đạt, tự chọn lại điểm có lợi hoặc tạo thêm tín chỉ tích lũy.

## 4. Tách quyết định chuyển khỏi lịch sử đã thực hiện

### 4.1. Các lớp thông tin cần quản lý

| Lớp thông tin | Nội dung trọng tâm |
|---|---|
| Yêu cầu chuyển | Người đề nghị, lý do, phạm vi, ngày mong muốn, hồ sơ đính kèm |
| Kết quả thẩm tra | Điều kiện tại nơi đi và nơi đến, ngoại lệ, phương án xử lý tồn tại |
| Quyết định | Người có thẩm quyền, kết quả, ngày ban hành, ngày hiệu lực, chính sách căn cứ |
| Bàn giao | Tài liệu, nghĩa vụ, công việc đang mở, bên giao và bên nhận |
| Phân công quản lý có hiệu lực | Đơn vị chịu trách nhiệm trong từng khoảng thời gian |
| Nhật ký thay đổi | Ai ghi nhận, ghi nhận lúc nào, nội dung trước và sau, căn cứ sửa đổi |

Yêu cầu đã được nộp chưa tạo ra quyền quản lý. Quyết định được phê duyệt cho tháng sau chưa có nghĩa đơn vị đến được quản lý chính ngay hôm nay. Đơn vị đến có thể được cấp quyền chuẩn bị tiếp nhận, nhưng đó là quyền riêng, không phải bằng chứng chuyển đã có hiệu lực.

### 4.2. Vòng đời tham khảo

```mermaid
stateDiagram-v2
    [*] --> Nhap
    Nhap --> DaNop: Nộp yêu cầu
    DaNop --> ThamTra: Tiếp nhận
    ThamTra --> CanBoSung: Thiếu hồ sơ
    CanBoSung --> ThamTra: Bổ sung hợp lệ
    ThamTra --> TuChoi: Không đủ điều kiện
    ThamTra --> DaPheDuyet: Đủ điều kiện phê duyệt
    DaPheDuyet --> ChoHieuLuc: Chưa đến ngày hoặc chưa đủ điều kiện kích hoạt
    ChoHieuLuc --> DaHieuLuc: Đến ngày và hoàn tất điều kiện bắt buộc
    DaHieuLuc --> HoanTatBanGiao: Đối soát hoàn tất
    DaNop --> RutYeuCau: Rút theo chính sách
    DaPheDuyet --> HuyTruocHieuLuc: Có quyết định hủy hợp lệ
    ChoHieuLuc --> HuyTruocHieuLuc: Hủy hợp lệ trước hiệu lực
```

Đây là mô hình gợi ý, không phải danh sách trạng thái bắt buộc cho mọi cơ sở đào tạo. Cần làm rõ:

- Điều kiện nào phải xong **trước hiệu lực**, điều kiện nào được xử lý sau theo cam kết.
- Ai được rút yêu cầu, phê duyệt, hủy hoặc điều chỉnh.
- “Chuyển có hiệu lực” và “bàn giao xong” có phải hai mốc khác nhau không.
- Đơn vị nào chịu trách nhiệm nếu đến ngày hiệu lực mà một điều kiện bắt buộc chưa đạt.

Không tự kích hoạt khi thiếu điều kiện; cũng không để hồ sơ rơi vào khoảng trống không ai quản lý. Cơ chế tiếp tục trách nhiệm cũ, hoãn hiệu lực hoặc phân công tạm phải có căn cứ chính sách hoặc quyết định hợp lệ.

Sau khi đã có hiệu lực, không đưa hồ sơ trở lại trạng thái chưa chuyển bằng cách xóa lịch sử. Việc quay lại đơn vị cũ là lần chuyển mới hoặc một nghiệp vụ điều chỉnh có căn cứ, tùy bản chất sự kiện.

## 5. Quản lý thời gian: hiệu lực khác với ngày nhập dữ liệu

### 5.1. Hai câu hỏi thời gian khác nhau

- **Thời gian hiệu lực nghiệp vụ:** đơn vị nào thực sự chịu trách nhiệm vào ngày cần xét?
- **Thời gian ghi nhận hệ thống:** tại một thời điểm trong quá khứ, hệ thống đã biết thông tin gì?

Ví dụ: quyết định có hiệu lực ngày 20/08 nhưng cán bộ nhập ngày 22/08. Báo cáo theo hiệu lực ngày 21/08 có thể xác định đơn vị mới sau khi dữ liệu được cập nhật. Tuy nhiên, muốn giải thích vì sao báo cáo đã xuất ngày 21/08 vẫn ghi đơn vị cũ, phải xem lịch sử ghi nhận tại thời điểm xuất báo cáo đó.

Không thể trả lời cả hai câu hỏi chỉ bằng một trường “ngày cập nhật cuối”.

### 5.2. Khoảng hiệu lực không chồng lấn

Có thể quy ước khoảng hiệu lực dạng **[từ thời điểm, đến trước thời điểm)**:

| Hồ sơ | Đơn vị quản lý chính | Từ | Đến trước |
|---|---|---|---|
| HS-23018 | QL-BAC | 01/09/2023 00:00 | 20/08/2027 00:00 |
| HS-23018 | QL-NAM | 20/08/2027 00:00 | Chưa xác định |

Đúng 00:00 ngày 20/08, QL-NAM chịu trách nhiệm chính; khoảng cũ đã kết thúc. Quy ước này tránh tính hai đơn vị cùng có hiệu lực tại điểm nối.

Nếu tổ chức quản lý theo ngày, hãy định nghĩa rõ “hiệu lực từ ngày” và “kết thúc trước ngày”. Nếu cho phép nhiều thay đổi trong một ngày, cần độ chính xác thời điểm và thứ tự sự kiện thích hợp. Múi giờ nghiệp vụ phải thống nhất, đặc biệt khi dữ liệu được trao đổi qua các hệ thống.

Các kiểm tra quan trọng:

1. Không có hai phân công chính chồng lấn cho cùng một hồ sơ và cùng phạm vi trách nhiệm.
2. Không có khoảng trống ngoài các giai đoạn được chính sách cho phép.
3. Đơn vị đến còn hoạt động và có chức năng nhận hồ sơ trong khoảng áp dụng.
4. Quyết định tương lai không thay thế ngay kết quả tra cứu đơn vị hiện tại.
5. Ngày hiệu lực không bị ngầm thay bằng ngày nhập dữ liệu hoặc ngày ký.

### 5.3. Sửa sai và điều chỉnh hồi tố

Một bản ghi có thể sai do nhập nhầm đơn vị, nhầm ngày hoặc do quyết định chính thức được sửa. Cần phân biệt:

- **Sửa lỗi ghi nhận:** mô tả điều hệ thống đã ghi sai, giữ dấu vết bản trước và người sửa.
- **Điều chỉnh nghiệp vụ:** có căn cứ mới thay đổi trách nhiệm hoặc khoảng hiệu lực.
- **Tái cơ cấu tổ chức:** đơn vị đổi tên, sáp nhập hoặc chấm dứt; không đồng nhất với từng người học chủ động chuyển cơ sở.

Điều chỉnh hồi tố phải kiểm tra lại các quyết định sau đó, báo cáo đã phát hành, quyền truy cập đã cấp, khoản thu và công việc đã xử lý. Không chỉ sửa một ngày rồi xem mọi ảnh hưởng tự biến mất.

## 6. Kiểm tra tác động trước khi cho chuyển có hiệu lực

### 6.1. Bảng kiểm tra nghiệp vụ

| Nhóm | Cần xác định | Kết quả cần lưu |
|---|---|---|
| Hồ sơ và thẩm quyền | Hồ sơ thuộc phạm vi nào, ai có quyền quyết định, tài liệu nào bắt buộc | Người thẩm tra, kết luận, tài liệu và căn cứ |
| Chương trình | Giữ chương trình theo khóa hay chuyển sang chương trình khác | Mã phiên bản, phạm vi áp dụng, quyết định thay đổi nếu có |
| Đăng ký đang học | Giữ lớp cũ, đổi lớp hay hủy theo chính sách | Phương án cho từng lần đăng ký, không chỉ danh sách học phần |
| Lịch và sức chứa | Lịch học, lịch thi, địa điểm, chỗ trống, danh sách chờ | Kết quả kiểm tra và thời điểm kiểm tra |
| Điểm và tín chỉ | Kết quả gốc, học lại, công nhận tín chỉ, khiếu nại điểm | Liên kết nguồn và các quyết định xử lý |
| Tài chính | Khoản phải thu, đã thu, hoàn, chuyển nghĩa vụ nếu được phép | Bên chịu trách nhiệm và chứng từ đối soát |
| Hồ sơ đang xử lý | Phúc khảo, kỷ luật, hỗ trợ học tập, giấy xác nhận | Đơn vị tiếp tục xử lý và thời hạn bàn giao |
| Quyền truy cập | Ai được xem hoặc xử lý dữ liệu trước và sau hiệu lực | Phạm vi, thời hạn và người phê duyệt quyền |

### 6.2. Chương trình áp dụng cho khóa là căn cứ riêng

Cơ sở đến có thể đang dạy phiên bản chương trình mới hơn, nhưng người học chưa chắc được tự động áp dụng phiên bản đó. Cần truy được ít nhất:

- Khóa tuyển sinh và phiên bản chương trình đang áp dụng cho hồ sơ.
- Điều kiện tiên quyết, học trước hoặc song hành theo chính phiên bản đó.
- Mã tương đương, học phần thay thế và quyết định công nhận nếu có.
- Phiên bản quy chế dùng để xét học lại, tích lũy và tốt nghiệp.

Ví dụ: chương trình CT-CNTT-2023 yêu cầu CS101 đạt trước CS201. Cơ sở Nam đang mở lớp CS201-N02 trong khi quảng bá chương trình CT-CNTT-2026. Việc chuyển sang Nam không khiến hồ sơ khóa 2023 được bỏ qua tiên quyết chỉ vì phiên bản 2026 có cấu trúc khác.

Chuyển chương trình, nếu được chấp thuận, cần là một nội dung quyết định rõ ràng với đánh giá chênh lệch. Không dùng thay đổi địa điểm để thực hiện ngầm nghiệp vụ này.

### 6.3. Lần đăng ký, trùng lịch và tranh suất cuối

Quyết định chuyển không bảo đảm có chỗ trong lớp học phần đến. Quy trình cần phân biệt:

1. Đánh giá sơ bộ khả năng học tại nơi đến.
2. Kiểm tra điều kiện và sức chứa tại thời điểm thực hiện đăng ký hoặc chuyển lớp.
3. Xác nhận kết quả, hoặc chuyển sang phương án chờ hay lớp thay thế được cho phép.

Nếu hai người cùng nhắm suất cuối, chỉ một người được nhận chỗ. Kiểm tra “còn một chỗ” từ hôm qua không phải căn cứ xác nhận hôm nay. Việc nhận chỗ và ghi trạng thái lần đăng ký phải nhất quán; xử lý lại cùng yêu cầu không tạo hai lần chiếm chỗ.

Người chuyển cơ sở không mặc nhiên vượt danh sách chờ. Chính sách ưu tiên, nếu có, phải chỉ rõ đối tượng, cách xác định thứ tự và phiên bản áp dụng.

Đổi sang lớp không trùng giờ học vẫn có thể trùng lịch thi hoặc không đủ thời gian di chuyển. Quy tắc tính xung đột phải được cơ sở đào tạo xác định, không chỉ so hai mã ca học.

Khi cần bảo toàn chỗ lớp cũ, chỉ giải phóng chỗ sau khi phương án mới đã được xác nhận theo cơ chế được phê duyệt. Nếu quy trình yêu cầu người học chấp nhận rủi ro bỏ chỗ cũ trước, rủi ro đó phải được nêu rõ thay vì giấu trong thao tác chuyển.

### 6.4. Lần thi và phúc khảo không đổi nguồn gốc

Một lần thi diễn ra ở cơ sở Bắc vẫn giữ thông tin tổ chức thi và kết quả gốc, dù sau đó người học được cơ sở Nam quản lý.

Với đơn phúc khảo đang mở, phải chỉ rõ:

- Đơn vị nào tiếp nhận và liên hệ với người học.
- Đơn vị nào có thẩm quyền đánh giá lại và phê duyệt điểm.
- Kết quả được trả về đâu để cập nhật hồ sơ tổng hợp.
- Người học tra cứu tiến độ bằng mã yêu cầu nào.

Chuyển trách nhiệm hỗ trợ không tự chuyển thẩm quyền sửa điểm. Một kết quả phúc khảo hợp lệ có thể được cập nhật sau ngày chuyển, nhưng vẫn phải liên kết đúng lần thi, lần đăng ký và quyết định thay đổi điểm.

### 6.5. Công nhận tín chỉ khi khác cơ sở đào tạo

Nếu chuyển sang một cơ sở đào tạo khác, bên tiếp nhận cần quyết định công nhận theo chương trình và chính sách của mình. Hồ sơ nên giữ tách biệt:

- Kết quả học tập gốc và tổ chức cấp kết quả.
- Tài liệu xác minh nguồn gốc.
- Học phần hoặc nhóm yêu cầu được đối sánh.
- Số tín chỉ được công nhận, cách thể hiện điểm và ảnh hưởng đến tích lũy.
- Người có thẩm quyền, ngày quyết định và phiên bản chính sách áp dụng.

Không chuyển bảng điểm thành kết quả nội bộ như thể người học đã học và thi tại nơi đến. Một kết quả nguồn cũng không được tính lặp cho nhiều yêu cầu tốt nghiệp nếu chính sách không cho phép.

### 6.6. Học phí và quyền truy cập

Nghĩa vụ tài chính cần đối soát theo khoản và chứng từ. Không đổi đơn vị quản lý rồi mặc nhiên xem các khoản đã thu được chuyển chủ thể thu, hoặc xóa công nợ ở nơi đi.

Quyền truy cập nên theo trách nhiệm:

- Đơn vị đến xem đủ dữ liệu phục vụ tiếp nhận.
- Đơn vị đi giữ quyền có giới hạn cho các việc còn phải xử lý.
- Quyền sửa dữ liệu gốc theo thẩm quyền của nghiệp vụ tương ứng.
- Quyền tạm thời phục vụ bàn giao có ngày kết thúc và được rà soát.

Chỉ chuyển những tài liệu cần thiết cho mục đích tiếp nhận. Một ghi chú hỗ trợ cá nhân không mặc nhiên phải được chia sẻ toàn văn cho mọi đơn vị liên quan.

## 7. Mô hình dữ liệu nghiệp vụ tham khảo

Không cần sao chép nguyên mô hình sau; mục đích là tránh mất ranh giới và lịch sử.

| Đối tượng | Thuộc tính hoặc liên kết cốt lõi |
|---|---|
| Hồ sơ đào tạo | Mã hồ sơ, người học, cơ sở đào tạo, khóa, trạng thái học vụ |
| Áp dụng chương trình | Hồ sơ, phiên bản chương trình, khoảng hiệu lực, quyết định căn cứ |
| Đơn vị tổ chức | Mã đơn vị ổn định, loại đơn vị, trạng thái, lịch sử tên và cơ cấu |
| Yêu cầu chuyển | Mã yêu cầu, hồ sơ, loại chuyển, nơi đi, nơi đến, ngày mong muốn |
| Quyết định chuyển | Mã quyết định, phạm vi, ngày ban hành, thời điểm hiệu lực, thẩm quyền, chính sách |
| Phân công quản lý | Hồ sơ, loại trách nhiệm, đơn vị, khoảng hiệu lực, quyết định nguồn |
| Mục bàn giao | Loại việc hoặc tài liệu, mã đối tượng nguồn, bên giao, bên nhận, trạng thái |
| Đánh giá tác động | Lần đăng ký hoặc lần thi liên quan, phương án, người xác nhận, kết quả |
| Nhật ký điều chỉnh | Bản ghi bị thay thế, thay đổi, lý do, căn cứ, người ghi và thời điểm ghi |

Các liên kết cần có chủ đích:

- Quyết định chuyển liên kết các phân công bị kết thúc và phân công mới.
- Phân công quản lý không thay thế lịch sử đơn vị mở lớp hoặc đơn vị tổ chức thi.
- Điều chỉnh bản ghi giữ được phiên bản trước; không xóa dấu vết chỉ vì giao diện chỉ hiển thị một dòng hiện tại.
- Mã đơn vị không nên thay đổi chỉ vì đổi tên. Báo cáo lịch sử có thể cần tên tại thời điểm phát sinh thay vì tên hiện nay.
- Tài liệu bàn giao có kiểm soát phiên bản và quyền xem, không chỉ một đường dẫn công khai không rõ người nhận.

### Nhất quán khi nhiều hệ thống cùng tham gia

Khi kích hoạt chuyển, việc kết thúc phân công cũ, bắt đầu phân công mới và xác nhận trạng thái quyết định phải cùng phản ánh một kết quả nghiệp vụ. Không để một bước thành công còn bước kia thất bại dẫn đến hai đơn vị chính hoặc không có đơn vị nào.

Các tác động như chuyển lớp, đối soát học phí và cấp quyền có thể nằm ở hệ thống khác. Khi đó cần theo dõi từng mục, xác định mục nào chặn hiệu lực, cơ chế thử lại và trách nhiệm xử lý lỗi. Không tuyên bố “hoàn tất chuyển” khi các mục bắt buộc chưa được xác nhận.

Mỗi lần xử lý lại nên nhận diện được cùng mã quyết định và cùng mục công việc để tránh mở thêm hồ sơ, chiếm thêm chỗ hoặc ghi nhận tài chính lặp. Hai yêu cầu chuyển đang mở cho cùng hồ sơ cũng phải được kiểm tra xung đột trước khi phê duyệt và trước khi có hiệu lực.

## 8. Sản phẩm mẫu: chuyển từ cơ sở Bắc sang cơ sở Nam

### 8.1. Dữ kiện và chính sách giả định

Cơ sở đào tạo GD-A có hai cơ sở học Bắc và Nam. Tất cả mốc giờ trong tình huống dùng múi giờ Asia/Ho_Chi_Minh.

| Nội dung | Dữ kiện |
|---|---|
| Hồ sơ | HS-23018, khóa K2023, chương trình CT-CNTT-2023 |
| Quản lý hiện tại | QL-BAC |
| Yêu cầu | YC-019, chuyển quản lý chính và nơi học sang Nam |
| Ngày mong muốn | 20/08/2027 00:00 |
| Tình trạng học vụ | Đang học; kết quả CS101 đạt và đã được công bố hợp lệ |
| Phúc khảo đang mở | PK-052, liên kết lần thi THI-204 của kỳ trước tại Bắc |
| Đăng ký kỳ tới | DK-1048 vào CS201-B01, đã được xác nhận |

Các chính sách giả định dùng cho tình huống:

- **GD-A/CS-CHUYEN/2.1**, phạm vi các yêu cầu chuyển nội bộ có hiệu lực trong năm học 2027–2028: cần phê duyệt của đầu mối có thẩm quyền ở GD-A, xác nhận tiếp nhận của QL-NAM và hoàn tất kế hoạch đăng ký kỳ tới trước khi kích hoạt; chương trình theo khóa được giữ nguyên nếu quyết định không ghi thay đổi.
- **GD-A/CS-DANGKY/4.0**, phạm vi HK1-2027: phải đạt tiên quyết; không trùng lịch học hoặc thi; cơ chế nhận chỗ không cho vượt sức chứa. Danh sách chờ theo thứ tự tiếp nhận hợp lệ, không ưu tiên riêng người chuyển cơ sở.
- **GD-A/CS-DIEM/3.2**, phạm vi lần thi THI-204: đơn vị tổ chức thi tại Bắc tiếp tục xử lý PK-052; QL-NAM được theo dõi và thông báo kết quả sau khi nhận quản lý. Việc sửa điểm cần quyết định đúng thẩm quyền.
- **GD-A/CS-TAICHINH/1.8**, phạm vi các khoản liên quan YC-019: khoản đã thu được đối soát theo mã khoản; không tạo khoản thu lần hai chỉ vì đổi đơn vị quản lý.

CT-CNTT-2023 yêu cầu đạt CS101 trước khi đăng ký CS201. Lớp CS201-N02 thuộc HK1-2027, có 40 chỗ; tại thời điểm kiểm tra sơ bộ đã có 39 đăng ký xác nhận. Nếu chuyển được sang N02, các lớp còn lại không xung đột lịch học hoặc thi. Nếu giữ B01, lịch đi lại với các lớp tại Nam không đáp ứng quy tắc của GD-A/CS-DANGKY/4.0. Chưa có lớp thay thế nào khác được xác nhận.

### 8.2. Diễn biến và cách phân tích

**Bước 1: thẩm tra ngày 10/08.** Hồ sơ vẫn do QL-BAC quản lý. QL-NAM chỉ nhận quyền xem phục vụ thẩm tra. Giữ nguyên CT-CNTT-2023; không dùng chương trình mới đang tuyển ở Nam để xét tiên quyết.

**Bước 2: lập phương án học.** CS101 đã đạt nên điều kiện tiên quyết cho CS201 được đáp ứng theo chương trình áp dụng. Tuy nhiên, đó chưa phải xác nhận có chỗ tại CS201-N02. Phải kiểm tra lại sức chứa và lịch tại bước thực hiện.

**Bước 3: tranh suất cuối ngày 12/08.** Một người học khác nhận được chỗ cuối trước khi thao tác cho HS-23018 được xác nhận. Hệ thống không được nhận thêm HS-23018 vào lớp đủ 40 người. Theo chính sách giả định, hồ sơ có thể vào danh sách chờ đúng thứ tự, không tự vượt hàng.

**Bước 4: đánh giá điều kiện hiệu lực.** Kế hoạch kỳ tới chưa được xác nhận vì N02 đã đủ chỗ và B01 không đáp ứng quy tắc đi lại. Theo GD-A/CS-CHUYEN/2.1, không thể kích hoạt chuyển chỉ dựa vào ngày mong muốn. Cần xử lý hoãn, bổ sung phương án học hoặc một ngoại lệ được phê duyệt đúng thẩm quyền. Không tự tạo ngoại lệ.

**Bước 5: bàn giao việc đang mở.** PK-052 không bị hủy, tạo lại hay chuyển thành lần thi ở Nam. Bắc vẫn xử lý chuyên môn, còn đầu mối theo dõi được cập nhật theo thời điểm phân công quản lý thực sự có hiệu lực.

### 8.3. Biến thể: sau đó có chỗ hợp lệ

Giả sử ngày 18/08 xuất hiện chỗ trống, danh sách chờ đến lượt HS-23018, người học xác nhận đúng hạn và hệ thống ghi nhận phương án thay thế lớp thành công. Các điều kiện còn lại đều đạt; quyết định hợp lệ xác định hiệu lực ngày 20/08.

Kết quả cần thể hiện:

- DK-1048 và nguồn gốc lớp B01 vẫn tra được; trạng thái kết thúc hoặc chuyển lớp theo đúng quy trình của GD-A.
- Đăng ký vào N02 có liên kết tới nghiệp vụ thay thế và kết quả nhận chỗ; không giữ đồng thời hai chỗ ngoài chính sách.
- Khoảng quản lý của QL-BAC kết thúc tại mốc 20/08 nhưng không bao gồm mốc này; QL-NAM bắt đầu từ 20/08.
- CT-CNTT-2023 và khóa K2023 không đổi.
- PK-052, THI-204 và lịch sử điểm tại Bắc được giữ nguyên nguồn gốc.
- Các khoản tài chính có kết quả đối soát, không sinh thêm nghĩa vụ chỉ do thao tác chuyển.

Nếu việc thay thế lớp thất bại ở bước xác nhận, không ghi như đã nhận N02 rồi cho hồ sơ chuyển tiếp. Cần giữ hoặc khôi phục phương án trước theo cơ chế đã chốt, đồng thời đưa yêu cầu về trạng thái cần xử lý.

### 8.4. Bộ kết quả bàn giao đã điền

Chỉ dùng **nhánh thành công ở mục 8.3** để lập bộ kết quả này. Bổ sung các mã giả định cho biểu mẫu: quyết định QD-019 được người có thẩm quyền GD-A phê duyệt ngày 14/08/2027, QL-NAM đã xác nhận tiếp nhận; nghiệp vụ thay thế lớp TL-019 và lần đăng ký mới DK-1082 được xác nhận ngày 18/08. Quyết định giữ ngày hiệu lực 20/08/2027 00:00, sau khi các điều kiện bắt buộc đã đạt. Múi giờ vẫn là Asia/Ho_Chi_Minh.

| Thành phần đầu ra | Nội dung đã xác định | Căn cứ và dấu vết cần giữ |
|---|---|---|
| Phạm vi quyết định | QD-019 thực hiện YC-019 cho HS-23018; đổi quản lý chính QL-BAC → QL-NAM và nơi học Bắc → Nam | GD-A/CS-CHUYEN/2.1; không tác động các hồ sơ khác của cùng người học |
| Chương trình áp dụng | Khóa K2023, CT-CNTT-2023 không đổi; CS101 đạt là căn cứ tiên quyết cho CS201 | Kết quả CS101 đã công bố hợp lệ; không thay bằng CT-CNTT-2026 |
| Phân công cũ | HS-23018, quản lý chính, QL-BAC, từ 01/09/2023 00:00 đến trước 20/08/2027 00:00 | Kết thúc theo QD-019; lưu căn cứ phân công ban đầu |
| Phân công mới | HS-23018, quản lý chính, QL-NAM, từ 20/08/2027 00:00, chưa xác định ngày kết thúc | QD-019; tra cứu ngày 19/08 vẫn trả QL-BAC |
| Thay thế lớp | TL-019 kết thúc DK-1048 với trạng thái “đã chuyển lớp”; DK-1082 vào CS201-N02, HK1-2027, trạng thái “đã xác nhận” | DK-1082 tham chiếu DK-1048 và TL-019; lịch học, thi, di chuyển đạt GD-A/CS-DANGKY/4.0 tại lần kiểm tra cuối |
| Chỗ học | HS-23018 được nhận đúng lượt chờ ngày 18/08; sau xác nhận N02 có 40/40 chỗ | Kết quả nhận chỗ của TL-019; không đồng thời giữ chỗ B01 sau khi thay thế thành công |
| Việc chưa đóng | PK-052 còn mở; đơn vị tổ chức THI-204 tại Bắc xử lý chuyên môn; QL-NAM theo dõi và thông báo từ 20/08 | GD-A/CS-DIEM/3.2; giữ liên kết lần thi và lần đăng ký gốc mà THI-204 tham chiếu, không dùng DK-1082 của kỳ tới |
| Tài chính | Các khoản liên quan YC-019 đã được đối soát theo mã khoản; không phát sinh khoản thu mới chỉ vì đổi đơn vị | GD-A/CS-TAICHINH/1.8; chứng từ nguồn và kết quả đối soát gắn YC-019 |
| Quyền và trạng thái | Trước hiệu lực QL-NAM chỉ có quyền chuẩn bị được duyệt; từ 20/08 có quyền quản lý theo trách nhiệm; Bắc giữ quyền giới hạn cho PK-052 | QD-019 và hồ sơ cấp quyền có thời hạn; trạng thái quyết định chuyển sang “đã hiệu lực”, không đồng nghĩa PK-052 đã giải quyết |

**Ba lựa chọn thiết kế và lý do:**

1. **Tách quyết định, phân công và mục bàn giao:** quyết định là căn cứ, phân công trả lời ai quản lý theo thời gian, còn mục bàn giao theo dõi việc chưa xong. Nếu nhập chung, việc PK-052 chưa đóng dễ bị hiểu nhầm là chuyển chưa có hiệu lực hoặc bị đóng theo quyết định chuyển.
2. **Thay thế lớp có liên kết thay vì sửa mã lớp trên DK-1048:** giữ được nguồn gốc đăng ký, thời điểm nhận chỗ và điều kiện đã kiểm tra; vì vậy tra soát học phí hoặc xử lý lại TL-019 không tạo thêm chỗ và không làm biến mất B01 trong lịch sử.
3. **Giữ chương trình theo khóa và trách nhiệm thi gốc:** nơi quản lý hiện tại không quyết định lại tiên quyết hay thẩm quyền sửa điểm. Cách này ngăn việc áp sai chương trình mới và biến phúc khảo kỳ trước thành kết quả của lớp kỳ tới.

**Tiêu chí chấp nhận cho bộ kết quả:**

| Mã | Given — dữ kiện có trước | When — sự kiện | Then — đầu ra phải quan sát được |
|---|---|---|---|
| AC01 | QD-019 đã duyệt, hiệu lực 20/08; hôm nay 19/08 | Tra đơn vị quản lý chính | QL-BAC; quyền chuẩn bị của QL-NAM không được tính là phân công chính |
| AC02 | N02 đã đủ chỗ ngày 12/08 và chưa có phương án khác | Đề nghị kích hoạt YC-019 | Không kích hoạt; ghi rõ thiếu kế hoạch học hợp lệ theo GD-A/CS-CHUYEN/2.1, không sửa số chỗ để vượt giới hạn |
| AC03 | Nhánh 18/08 đã hoàn tất TL-019, mọi điều kiện bắt buộc đạt | Đến 20/08 00:00 và xử lý lại cùng QD-019 | Chỉ một phân công QL-NAM có hiệu lực; không thêm DK-1082, chỗ học hoặc khoản thu lần hai |
| AC04 | PK-052 có kết quả ngày 25/08, chuyển đã có hiệu lực | Ghi nhận kết quả phúc khảo hợp lệ | Bắc thực hiện theo thẩm quyền; Nam theo dõi; giữ THI-204, kết quả xử lý và quyết định sửa điểm nếu có, không sửa đơn vị tổ chức thi thành Nam |

## 9. Quy tắc kiểm chứng và kết quả mong đợi

Một quy tắc học vụ nên chỉ ra **cơ sở đào tạo, phiên bản chính sách, phạm vi áp dụng, điều kiện và kết quả**. Chỉ ghi “không cho chuyển nếu còn nợ” hoặc “chuyển được thì đổi hết lớp” là thiếu căn cứ và dễ bị áp sai.

| Mã kiểm chứng | Điều kiện hoặc sự kiện | Kết quả cần quan sát |
|---|---|---|
| TC01 | Ngày 15/08, quyết định có hiệu lực 20/08 | Đơn vị hiện tại vẫn là QL-BAC; QL-NAM chỉ có quyền chuẩn bị được cấp |
| TC02 | Hai phân công chính giao nhau trong cùng hồ sơ | Không xác nhận lịch sử mới cho đến khi xử lý xung đột hợp lệ |
| TC03 | Hai người tranh một chỗ tại N02 | Chỉ một đăng ký xác nhận; người còn lại được xử lý theo chính sách chờ |
| TC04 | Lớp đến không trùng giờ học nhưng trùng thi | Không coi phương án là hợp lệ theo chính sách đã nêu |
| TC05 | Đã vào danh sách chờ nhưng chưa nhận chỗ | Không hiển thị như đã có đăng ký học được xác nhận |
| TC06 | Chuyển sang Nam, chương trình không được quyết định thay đổi | Tiên quyết vẫn xét theo CT-CNTT-2023 |
| TC07 | Kết quả học lại hoặc phúc khảo được cập nhật sau chuyển | Lưu đúng lần đăng ký, lần thi và căn cứ; không xóa kết quả nguồn |
| TC08 | Quyết định được nhập lại hoặc thông báo được xử lý lại | Không tạo thêm phân công, đăng ký hoặc bút toán lặp |
| TC09 | Đơn vị đổi tên sau khi người học đã chuyển | Tra cứu được mã ổn định và tên tương ứng thời điểm cần báo cáo |
| TC10 | Hủy quyết định trước hiệu lực theo đúng thẩm quyền | Không kích hoạt phân công tương lai; lịch sử hủy và căn cứ vẫn còn |
| TC11 | Quyết định đã có hiệu lực nhưng sau đó bị điều chỉnh | Có dấu vết thay thế, đánh giá tác động và khoảng hiệu lực nhất quán |
| TC12 | Một người có hai hồ sơ, chỉ một hồ sơ được chuyển | Hồ sơ còn lại không đổi đơn vị quản lý |
| TC13 | Chuyển sang cơ sở đào tạo khác | Không tự công nhận tín chỉ; hồ sơ nguồn và quyết định nơi nhận tách biệt |

Không coi mọi lỗi là “đăng ký thất bại”. Thông báo cần cho biết vấn đề nằm ở điều kiện tiên quyết, sức chứa, trùng lịch, thẩm quyền hay hồ sơ bàn giao để đúng đơn vị xử lý.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Ghi đè mã đơn vị trên cả hồ sơ, lớp và lần thi | Dùng một trường cho mọi trách nhiệm, làm mất nguồn gốc tổ chức lớp và thi | Tách phân công quản lý theo khoảng hiệu lực; QL-NAM nhận hồ sơ nhưng THI-204 vẫn thuộc đơn vị tổ chức thi tại Bắc |
| Lấy ngày phê duyệt làm ngày hiệu lực | Cấp trách nhiệm quá sớm và báo cáo sai thời điểm | Lưu riêng ngày ký, ngày mong muốn, ngày hiệu lực, ngày ghi nhận; QD-019 ký 14/08 không làm Nam quản lý ngày 15/08 |
| Kích hoạt chuyển khi mới có đánh giá “còn chỗ” | Số chỗ đã thay đổi, người học đến nơi mới mà không có kế hoạch học hợp lệ | Kiểm tra lại và xác nhận đăng ký trước kích hoạt theo GD-A/CS-CHUYEN/2.1; hết chỗ thì chờ hoặc xử lý hoãn đúng thẩm quyền |
| Dùng chương trình mới nhất ở nơi đến | Áp sai tiên quyết và yêu cầu tốt nghiệp của khóa cũ | Tra quan hệ áp dụng chương trình của HS-23018; giữ CT-CNTT-2023 trừ khi có quyết định chuyển chương trình riêng |
| Giữ cả B01 lẫn N02 sau khi thay thế để “chắc có chỗ” | Chiếm suất và có thể tính học phí trùng ngoài chính sách | Ghi TL-019 liên kết hai lần đăng ký; kết thúc chỗ cũ đúng lúc xác nhận phương án mới, thất bại thì giữ/khôi phục theo cơ chế đã duyệt |
| Đóng hoặc tạo lại toàn bộ việc đang mở ở nơi đi | Mất mã theo dõi và trách nhiệm giải quyết phúc khảo | Giữ PK-052, phân công Bắc xử lý chuyên môn và Nam theo dõi từ hiệu lực; chỉ đóng khi có kết quả giải quyết hợp lệ |
| Tính lại điểm hoặc tự công nhận tín chỉ chỉ vì chuyển | Làm biến dạng kết quả học tập không có quyết định | Giữ từng lần đăng ký/học lại và lần thi; nếu khác cơ sở đào tạo, nơi nhận ra quyết định công nhận có đối sánh, không biến điểm nguồn thành điểm thi nội bộ |
| Chỉ ghi người bấm nút và thời gian cập nhật cuối | Không tái hiện được căn cứ, hiệu lực hoặc báo cáo từng phát hành | Lưu quyết định nguồn, bản ghi trước/sau, thời gian hiệu lực và thời gian ghi nhận sửa; liên kết báo cáo cần đối soát khi sửa hồi tố |
| Thu hồi toàn bộ quyền Bắc hoặc mở toàn bộ dữ liệu cho Nam ngay lúc duyệt | Chặn xử lý việc còn tồn tại hoặc chia sẻ dữ liệu quá nhu cầu | Cấp quyền theo mục đích, trách nhiệm và thời hạn; quyền chuẩn bị khác quyền quản lý, quyền xử lý PK-052 khác quyền sửa mọi điểm |

## Bài thực hành

Mỗi bài dưới đây là **một ca độc lập**, dùng chính sách giả định của GD-A ở mục 8; không cộng dồn sự kiện của các bài. Các mốc ngày/tháng không ghi năm thuộc năm 2027, múi giờ Asia/Ho_Chi_Minh. Không tự thêm chính sách ưu tiên hoặc miễn điều kiện.

1. **Phân loại mốc và quyền quản lý.** Đầu vào: HS-23018 do QL-BAC quản lý; YC-019 được duyệt ngày 14/08, ngày mong muốn và ngày hiệu lực dự kiến đều là 20/08 00:00. Tại ngày 15/08, N02 đủ chỗ, chưa có phương án học khác hợp lệ; GD-A/CS-CHUYEN/2.1 yêu cầu kế hoạch đăng ký hoàn tất trước kích hoạt. Đầu ra: bảng bốn mốc (phê duyệt, mong muốn, hiệu lực, hoàn tất bàn giao), kết luận đơn vị quản lý ngày 15/08 và lý do có/không được đổi ngay.
2. **Bàn giao phúc khảo sau hiệu lực.** Đầu vào: chuyển đã hợp lệ từ 20/08; PK-052 của THI-204 tại Bắc có kết quả ngày 25/08; GD-A/CS-DIEM/3.2 giữ thẩm quyền chuyên môn ở Bắc. Đầu ra: một dòng bàn giao gồm mã việc, bên xử lý chuyên môn, bên theo dõi/thông báo, trạng thái trước và sau khi nhận kết quả; liệt kê các liên kết phải giữ khi cập nhật điểm.
3. **Xử lý một chỗ trống và danh sách chờ.** Đầu vào: N02 có 40 chỗ đã xác nhận, một người hủy, hai người hợp lệ vẫn đứng trước HS-23018; GD-A/CS-DANGKY/4.0 không ưu tiên người chuyển cơ sở. Đầu ra: số chỗ có thể phân bổ, người được xét trước, trạng thái của HS-23018 và quyết định có/không kích hoạt chuyển khi chưa có phương án học khác. Nêu bước kiểm tra lại khi sau này đến lượt.
4. **Sửa sai ngày hiệu lực có tác động lịch sử.** Đầu vào: HS-23018 do QL-BAC quản lý từ 01/09/2023 00:00; QD-019 chuyển sang QL-NAM hợp lệ từ 20/08 00:00 và mọi điều kiện đã đạt. Hệ thống nhập ngày 19/08 nhưng ghi nhầm mốc nối hai phân công thành 21/08. Báo cáo phát hành ngày 20/08 lúc 12:00 ghi QL-BAC; phát hiện lỗi ngày 22/08. Đầu ra: khoảng hiệu lực đúng của hai đơn vị, bảng đánh giá ít nhất năm nhóm tác động, và cách giữ dấu vết để giải thích báo cáo cũ thay vì âm thầm ghi đè.
5. **Thiết kế hồ sơ chuyển có thể đối soát.** Đầu vào: HS-23018, K2023, CT-CNTT-2023; TL-019 đã thay thế DK-1048 ở B01 bằng DK-1082 ở N02 thành công ngày 18/08, đúng lượt chờ và đủ điều kiện GD-A/CS-DANGKY/4.0. QD-019 có hiệu lực 20/08, QL-NAM đã nhận, tài chính đã đối soát, PK-052 còn mở tại Bắc theo GD-A/CS-DIEM/3.2. Đầu ra: hai dòng phân công liền mạch (dòng Bắc bắt đầu 01/09/2023), một dòng bàn giao PK-052, một dòng liên kết đăng ký cũ/mới và quy tắc chống tạo lặp khi xử lý QD-019 lần hai. Giải thích vì sao dòng phân công khác dòng bàn giao.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. Bốn mốc: phê duyệt 14/08; mong muốn 20/08; hiệu lực dự kiến 20/08 00:00 nhưng chưa đủ điều kiện kích hoạt; hoàn tất bàn giao chưa xác định. Ngày 15/08 vẫn là QL-BAC, Nam chỉ có quyền chuẩn bị được cấp. Không đổi ngay vì phê duyệt không thay thế điều kiện kế hoạch học của GD-A/CS-CHUYEN/2.1 và cũng chưa đến mốc hiệu lực.
2. Dòng bàn giao: `PK-052 | THI-204 tại Bắc | Bắc xử lý chuyên môn | QL-NAM theo dõi/thông báo từ 20/08 | trước: đang giải quyết; sau: đã có kết quả, tiếp tục cập nhật và thông báo`. Chỉ đóng khi các bước kết thúc theo quy trình đã hoàn thành, không đóng chỉ vì đến ngày 25/08. Giữ PK-052, THI-204, lần đăng ký gốc của lần thi, kết quả trước/sau và quyết định thay đổi điểm nếu có, vì đổi quản lý không đổi nguồn gốc thi hay thẩm quyền sửa điểm.
3. Sau hủy có một chỗ; xét người hợp lệ đứng đầu trước, không dành chỗ riêng cho HS-23018. Hồ sơ vẫn chờ và chưa có kế hoạch học hợp lệ nên không kích hoạt theo GD-A/CS-CHUYEN/2.1. Khi đến lượt phải kiểm tra lại tiên quyết theo CT-CNTT-2023, lịch học/thi, di chuyển, chỗ trống và xác nhận đúng hạn; vì thứ tự chờ không phải cam kết giữ chỗ vô thời hạn.
4. QL-BAC có khoảng `[01/09/2023 00:00, 20/08/2027 00:00)`; QL-NAM bắt đầu 20/08 00:00, chưa xác định kết thúc. Không đổi mốc bắt đầu cũ vì lỗi nằm ở mốc nối hai phân công, không phải nguồn gốc phân công ban đầu.

   | Nhóm cần đánh giá | Việc cần làm trước/sau sửa |
   |---|---|
   | Phân công và quyết định sau đó | Xác minh QD-019, kiểm tra mọi mốc nối và yêu cầu chuyển tiếp theo để không tạo chồng lấn |
   | Quyền truy cập | Xác định quyền đã cấp/thu hồi trong 20–21/08 có cần đối soát và lưu dấu vết hay không |
   | Đăng ký, lớp và lần thi | Kiểm tra giao dịch trong khoảng sai; không tự đổi nguồn gốc THI-204 hoặc đăng ký học lại |
   | Tài chính | Soát khoản thu, đơn vị chịu trách nhiệm, chứng từ đã lập; không tự xóa bút toán |
   | Công việc đang mở | Rà người đã xử lý phúc khảo/giấy xác nhận; điều chỉnh đầu mối theo dõi khi cần |
   | Báo cáo đã phát hành | Gắn báo cáo 20/08 12:00 với dữ liệu hệ thống biết lúc đó, xác định báo cáo cần đính chính/phát hành lại |

   Lưu bản sai 21/08, bản sửa 20/08, căn cứ QD-019, người sửa và thời điểm ghi nhận 22/08. Tra cứu theo hiệu lực sau sửa trả Nam cho ngày 20/08; tái hiện báo cáo đã phát hành vẫn giải thích được vì sao khi ấy ghi Bắc, vì hai loại thời gian trả lời hai câu hỏi khác nhau.
5. Hai dòng: `HS-23018 | quản lý chính | QL-BAC | [01/09/2023 00:00, 20/08/2027 00:00) | kết thúc theo QD-019` và `HS-23018 | quản lý chính | QL-NAM | từ 20/08/2027 00:00 | QD-019`. Dòng bàn giao: `PK-052 | THI-204 | Bắc xử lý chuyên môn | Nam theo dõi từ 20/08 | đang mở | GD-A/CS-DIEM/3.2`. Dòng đăng ký: `TL-019 | DK-1048/B01 đã chuyển lớp → DK-1082/N02 đã xác nhận | 18/08 | GD-A/CS-DANGKY/4.0`. Cùng mã quyết định và mã mục công việc phải trả lại kết quả đã ghi, không tạo thêm phân công, chỗ, đăng ký hoặc khoản thu. Phân công mô tả trách nhiệm theo thời gian; bàn giao mô tả việc còn mở, nên không dùng nó để sửa đơn vị tổ chức THI-204. Giữ K2023 và CT-CNTT-2023 vì quyết định không đổi chương trình.

</details>

## Câu hỏi tự kiểm tra

1. Học một lớp tại cơ sở Nam có đủ để kết luận hồ sơ đã chuyển đơn vị quản lý sang Nam không? Vì sao?
2. Vì sao mã hồ sơ đào tạo và loại trách nhiệm phải có trong quy tắc “một đơn vị chính tại một thời điểm”?
3. Khoảng hiệu lực `[A, B)` có bao gồm B không, và quy ước này ngăn lỗi gì tại điểm nối hai phân công?
4. Vì sao đạt tiên quyết của học phần chưa đồng nghĩa có một đăng ký lớp học phần hợp lệ trong kỳ tới?
5. Nếu chuyển sang một cơ sở đào tạo khác, có thể nhập kết quả nguồn như điểm thi nội bộ rồi tính tích lũy ngay không?
6. Đổi đơn vị quản lý có cho phép xóa lần học lại chưa đạt hoặc chọn lại điểm có lợi hơn không?
7. Một đơn vị chỉ đổi tên, không đổi thực thể tổ chức: cần tạo một lần chuyển cho mọi hồ sơ không? Báo cáo quá khứ cần phân biệt điều gì?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. Không. Địa điểm học và đơn vị quản lý là hai phạm vi khác nhau; chỉ thay đổi quản lý khi có căn cứ và khoảng phân công có hiệu lực, không suy từ nơi tổ chức một lớp.
2. Một người có thể có nhiều hồ sơ và nhiều loại trách nhiệm đồng thời. Khóa kiểm chứng phải gắn hồ sơ, phạm vi tổ chức và loại trách nhiệm; nếu chỉ gắn danh tính người học sẽ chặn các phân công hợp lệ của hồ sơ khác.
3. Không bao gồm B. Đơn vị cũ dừng trước B và đơn vị mới bắt đầu đúng B, vì vậy không có hai quản lý chính đồng thời chỉ do cùng tính mốc kết thúc.
4. Tiên quyết thuộc học phần và chương trình áp dụng cho khóa; đăng ký còn cần lớp cụ thể, kỳ học, sức chứa, lịch học/thi, địa điểm và xác nhận theo chính sách. Vì thế CS101 đạt không bảo đảm có chỗ CS201-N02.
5. Không. Phải lưu tổ chức cấp kết quả, tài liệu xác minh, đối sánh và quyết định công nhận của nơi tiếp nhận theo phiên bản chính sách riêng. Kết quả nguồn không chứng minh một lần học/thi nội bộ và không tự bảo đảm quyền tính tích lũy.
6. Không. Giữ từng lần đăng ký, lần thi và kết quả; cách chọn kết quả dùng tích lũy phụ thuộc chính sách áp dụng và quyết định hợp lệ. Nếu xóa vì chuyển, lịch sử học tập và điều kiện tốt nghiệp có thể bị sai.
7. Không tạo chuyển chỉ vì đổi tên. Giữ mã đơn vị ổn định cùng lịch sử tên; báo cáo cần phân biệt tên tại thời điểm nghiệp vụ với tên hiện tại. Nếu thực chất là sáp nhập hoặc chuyển trách nhiệm thì đánh giá nghiệp vụ đó riêng, không giả định chỉ là đổi tên.

</details>

## Checklist nghiệm thu

- [ ] Xác định đúng hồ sơ, cơ sở đào tạo, loại chuyển và loại trách nhiệm; thử một người có hai hồ sơ để bảo đảm hồ sơ không liên quan không bị đổi.
- [ ] Mỗi quy tắc có mã cơ sở đào tạo, phiên bản chính sách và phạm vi thời gian; mọi ngoại lệ có người phê duyệt đúng thẩm quyền.
- [ ] Ngày phê duyệt, mong muốn, hiệu lực, ghi nhận và hoàn tất bàn giao được phân biệt; quyết định tương lai không đổi đơn vị hiện tại.
- [ ] Hai khoảng quản lý nối nhau không chồng lấn, không có khoảng trống trái chính sách; kiểm thử ngay tại mốc hiệu lực với múi giờ đã chốt.
- [ ] Kiểm tra tiên quyết theo chương trình của khóa; thay chương trình hoặc công nhận tín chỉ phải có quyết định riêng và giữ kết quả nguồn.
- [ ] Phương án lớp đến đã kiểm tra lại lịch học, lịch thi và thời gian di chuyển, không chỉ mã ca học.
- [ ] Hai người tranh một chỗ chỉ một người nhận thành công; hồ sơ chờ không hiển thị như đã có chỗ và không tự vượt hàng.
- [ ] Thay thế lớp giữ liên kết đăng ký cũ/mới và xử lý thất bại; lịch sử học lại, lần thi và đơn vị tổ chức thi không bị ghi đè.
- [ ] Phúc khảo và việc đang mở có đầu mối xử lý chuyên môn, đầu mối theo dõi, trạng thái và căn cứ; chuyển có hiệu lực không tự đóng việc.
- [ ] Đối soát theo mã khoản/chứng từ; xử lý lại cùng quyết định không tạo thêm phân công, chỗ học, đăng ký hoặc nghĩa vụ tài chính.
- [ ] Quyền của nơi đi/nơi đến phù hợp mục đích và thời hạn; quyền chuẩn bị không biến thành quyền sửa toàn bộ dữ liệu.
- [ ] Sửa hồi tố giữ bản trước/sau và thời điểm ghi nhận; đánh giá tác động báo cáo, quyền và giao dịch, đồng thời tra được tên đơn vị theo thời điểm.

## Kết luận

Một lần chuyển cơ sở cần có phạm vi rõ, căn cứ đúng phiên bản, ngày hiệu lực xác định và phương án xử lý các nghĩa vụ đang mở. Lịch sử đơn vị quản lý phải phản ánh ai chịu trách nhiệm cho hồ sơ nào ở từng thời điểm, đồng thời giữ được nguồn gốc chương trình, lần đăng ký, lần thi và kết quả học tập.

Câu hỏi chốt khi phân tích là: **sau chuyển, ai chịu trách nhiệm việc gì, từ khi nào, theo quyết định nào, và điều gì vẫn thuộc trách nhiệm của nơi đi?**

## Tài liệu tham khảo

Các nguồn sau dùng để tra cứu quy định và chuẩn mô tả hồ sơ, không phải căn cứ cho các mã chính sách GD-A giả định. Khi áp dụng thực tế, phải kiểm tra văn bản sửa đổi, đối tượng áp dụng và quy chế đúng phiên bản của cơ sở đào tạo; không suy quy tắc vận hành của một nơi từ ví dụ trong bài.

1. **Bộ Giáo dục và Đào tạo — Quy chế đào tạo trình độ đại học ban hành kèm Thông tư 08/2021/TT-BGDĐT.** Tra cứu nội dung chuyển ngành/chương trình/nơi học/cơ sở đào tạo, công nhận kết quả học tập và trách nhiệm quy định chi tiết của cơ sở đào tạo. Cổng chính thức để tìm văn bản theo số hiệu: [moet.gov.vn](https://moet.gov.vn/).
2. **European Commission — ECTS Users’ Guide (2015).** Tra cứu cơ chế chuyển và công nhận tín chỉ, hồ sơ kết quả học tập và thỏa thuận học tập để đối chiếu trách nhiệm nơi đi/nơi nhận; đây không phải quy chế học vụ Việt Nam. Cổng chính thức: [European Education Area](https://education.ec.europa.eu/).
3. **1EdTech — Comprehensive Learner Record (CLR) Standard.** Tra cứu cách trao đổi kết quả học tập có thông tin tổ chức cấp và nguồn gốc, hỗ trợ giữ dấu vết kết quả khi tiếp nhận hồ sơ; chuẩn trao đổi không thay quyết định công nhận tín chỉ hoặc phân công quản lý nội bộ. Cổng tiêu chuẩn chính thức: [1EdTech](https://www.1edtech.org/).

