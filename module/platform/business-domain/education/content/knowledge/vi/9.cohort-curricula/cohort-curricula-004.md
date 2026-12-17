# Ánh xạ mã học phần cũ sang mã mới

> **Trọng tâm bài học:** Phân tích quan hệ mã cũ và mã mới để xác định kết quả nào đáp ứng yêu cầu chương trình theo khóa của từng người học. **Nguyên tắc cốt lõi:** Chỉ áp dụng đúng chiều, mục đích, cơ sở đào tạo và phiên bản chính sách được duyệt; bảo toàn kết quả gốc và không tính trùng tín chỉ.

## Mục tiêu học tập

- Phân biệt đổi mã thuần túy, tương đương học thuật, học thay và công nhận tín chỉ cá nhân.
- Mô tả quan hệ một–một, một–nhiều, nhiều–một bằng nhóm nguồn, nhóm đích và điều kiện áp dụng rõ ràng.
- Kiểm chứng kết quả đáp ứng theo chương trình từng khóa, phiên bản đề cương và chính sách có hiệu lực.
- Lập phiếu đánh giá truy xuất được nguồn, quy tắc và mức tín chỉ, không tạo điểm hoặc lần đăng ký giả.
- Xử lý tác động của học lại, phúc khảo, trùng lịch, tranh suất cuối và danh sách chờ khi hai mã cùng phục vụ một nhu cầu học tập.

## 1. Vấn đề nghiệp vụ: đổi mã không đồng nghĩa đổi quyền học tập

Một cơ sở đào tạo có thể đổi mã học phần khi điều chỉnh chương trình, hợp nhất khoa, chia học phần lý thuyết và thực hành hoặc thay đổi cách quản lý danh mục. Người học đã tích lũy kết quả dưới mã cũ vẫn cần được xét đăng ký, học lại và tốt nghiệp theo chương trình áp dụng cho mình.

Nếu hệ thống chỉ thay chuỗi mã cũ bằng mã mới, các sai lệch có thể xuất hiện:

- Kết quả đã đạt biến mất khỏi báo cáo tiến độ vì chương trình hiện tại chỉ chứa mã mới.
- Một học phần được tính tín chỉ hai lần: một lần dưới mã cũ, một lần qua mã mới.
- Người học được đăng ký học phần tiếp theo dù mới hoàn thành một phần của nhóm học phần thay thế.
- Kết quả bị viết lại thành điểm của học phần mới, làm mất lịch sử học và căn cứ phúc khảo.
- Người học thuộc khóa cũ bị áp một quan hệ tương đương chỉ được duyệt cho khóa mới.
- Học phí hoặc số lần học lại bị tính sai vì hệ thống coi thay mã là một lần học mới.

Bài toán cần giải không phải là “mã nào giống mã nào”, mà là:

> Với người học, chương trình theo khóa, mục đích xử lý và phiên bản chính sách cụ thể này, những kết quả nào được phép đáp ứng yêu cầu học tập nào?

Trong bài, “học phần” là đơn vị học thuật của danh mục; “lớp học phần” là lớp được mở cho một học phần trong một kỳ học. Một lần đăng ký gắn người học với lớp học phần. Một lần thi là một sự kiện đánh giá trong quá trình học, không tự động là một lần đăng ký mới. Ánh xạ mã học phần không được làm các đối tượng đó nhập thành một.

## 2. Phạm vi và ngôn ngữ chung

### 2.1. Các khái niệm phải tách biệt

| Khái niệm | Ý nghĩa nghiệp vụ | Không được tự suy ra |
|---|---|---|
| Mã học phần | Định danh được hiển thị trong một phạm vi danh mục | Trùng tên hoặc trùng số tín chỉ là cùng học phần |
| Danh tính học phần | Đơn vị học thuật được quản lý ổn định, có lịch sử | Một mã luôn duy nhất trên toàn bộ mọi cơ sở và mọi giai đoạn |
| Phiên bản học phần | Nội dung, chuẩn đầu ra, khối lượng hoặc cách đánh giá ở một phiên bản | Hai phiên bản đương nhiên tương đương |
| Yêu cầu chương trình | Học phần, nhóm tự chọn hoặc điều kiện cần hoàn thành trong chương trình áp dụng | Mỗi kết quả chỉ có thể xuất hiện ở đúng một màn hình |
| Ánh xạ mã | Liên kết có điều kiện giữa nguồn cũ và đích mới | Đã có kết quả đủ điều kiện hoặc đã có quyết định công nhận cá nhân |
| Kết quả học tập gốc | Kết quả được xác lập từ lần đăng ký và đánh giá thực tế | Có thể sửa mã nguồn để báo cáo dễ hơn |
| Quyết định áp dụng | Kết luận dùng kết quả nào để đáp ứng yêu cầu nào cho một hồ sơ | Có hiệu lực vĩnh viễn dù chương trình hoặc quyết định bị sửa |

Mã học phần cần được hiểu trong phạm vi cơ sở đào tạo và danh mục. Nếu trường từng tái sử dụng mã, cần nhận diện thêm phiên bản hoặc khoảng thời gian sử dụng. Chỉ so sánh chuỗi mã sẽ liên kết nhầm hai nội dung khác nhau.

### 2.2. Bốn nghiệp vụ thường bị gộp sai

**Đổi mã thuần túy:** nội dung học thuật không đổi theo xác nhận của cơ sở. Hệ thống có thể giữ một danh tính học phần với các bí danh theo thời gian. Tuy vậy, mã đã ghi nhận trên lớp, đăng ký và bảng điểm lịch sử vẫn được bảo toàn.

**Tương đương học thuật:** các học phần khác nhau được hội đồng hoặc đơn vị có thẩm quyền kết luận đáp ứng những điều kiện tương ứng. Phải ghi rõ chiều áp dụng, mục đích và phạm vi.

**Thay thế yêu cầu chương trình:** một học phần hoặc nhóm học phần được phép hoàn thành thay một yêu cầu cụ thể. Sự cho phép này có thể chỉ áp dụng cho chương trình khóa cũ và không có nghĩa tương đương trong toàn trường.

**Công nhận tín chỉ theo hồ sơ cá nhân:** cơ sở xét một người học dựa trên minh chứng và quy định cụ thể. Quyết định có thể dùng bảng ánh xạ làm căn cứ nhưng không phải lúc nào cũng được sinh tự động từ bảng đó.

Miễn học hoặc miễn một điều kiện cũng cần phân biệt với công nhận tín chỉ. Có trường hợp được miễn tham dự nhưng vẫn phải thi; có trường hợp được miễn yêu cầu mà không được cộng tín chỉ. Không mặc định “được miễn” đồng nghĩa “đã tích lũy đủ tín chỉ”.

## 3. Bối cảnh minh họa có phiên bản

Toàn bộ mã, ngưỡng điểm và quyết định trong bài là **dữ liệu giả định để học**, không phải quy định chung của các cơ sở đào tạo tại Việt Nam.

Học viện An Minh, ký hiệu **AM**, đang chuyển một số học phần sang danh mục mới.

| Thành phần | Giá trị giả định |
|---|---|
| Chương trình của khóa 2024 | CT-CNTT-K24, phiên bản 1 |
| Chương trình của khóa 2026 | CT-CNTT-K26, phiên bản 2 |
| Chính sách ánh xạ dùng trong bài | AM-MAP-2026, phiên bản 1.2 |
| Ngày bắt đầu hiệu lực chính sách | 01/08/2026 |
| Hồ sơ đang xét | Sinh viên SV24017, thuộc CT-CNTT-K24 phiên bản 1 |
| Kỳ đăng ký đang chuẩn bị | HK1-2026-2027 |
| Thang điểm kết quả gốc trong ví dụ | Thang 10 |
| Nguyên tắc lưu lịch sử | Không thay mã và điểm của kết quả gốc |

Theo chính sách giả định này:

1. Bảng ánh xạ phải ghi rõ chương trình và khóa được áp dụng, không mặc định dùng cho CT-CNTT-K26.
2. Khi xét đăng ký ở HK1-2026-2027, dùng quy tắc đang có hiệu lực cho hồ sơ vào thời điểm chốt xét điều kiện. Quyết định công nhận đã ban hành trước đó không bị tự động thu hồi chỉ vì có phiên bản chính sách mới.
3. Kết quả nguồn phải ở trạng thái chính thức. Điểm đang chờ xác nhận hoặc kết quả đang được xử lý theo quy trình tạm giữ không được tự động dùng.
4. Tín chỉ trên bảng điểm gốc và mức đáp ứng yêu cầu chương trình được quản lý riêng. Bảng ánh xạ không tự phát sinh điểm mới, lần đăng ký mới hoặc khoản thu học phí.
5. Cách tính điểm trung bình, xử lý học lại và hiệu lực của kết quả phúc khảo phải dẫn chiếu đến chính sách riêng của AM. Không lấy quy tắc đổi mã thay cho các chính sách đó.

Đây là những đầu vào nghiệp vụ cần được xác nhận trước khi thiết kế xử lý tự động. Nếu một cơ sở chọn mốc áp dụng khác, chẳng hạn ngày nhập học hoặc ngày hoàn tất học phần, phải ghi đúng mốc đó thay vì sao chép cách chọn của ví dụ.

## 4. Xác định hình dạng quan hệ ánh xạ

### 4.1. Một nguồn sang một đích

Ví dụ: **OLD101, 3 tín chỉ → NEW110, 3 tín chỉ**.

Hai trường hợp có thể trông giống nhau trên bảng mã nhưng khác bản chất:

- Nếu chỉ đổi mã: OLD101 và NEW110 là hai cách gọi theo thời gian của cùng danh tính học phần.
- Nếu có thay đổi học thuật: đây là hai học phần hoặc hai phiên bản khác nhau, cần quyết định cho phép dùng kết quả OLD101 đáp ứng NEW110.

Không dùng sự bằng nhau về tín chỉ làm bằng chứng duy nhất. Đơn vị chuyên môn phải xác nhận nội dung, chuẩn đầu ra và điều kiện áp dụng.

### 4.2. Một nguồn sang nhiều đích

Ví dụ: **OLD201, 4 tín chỉ → NEW210, 3 tín chỉ + NEW211, 1 tín chỉ**.

Quan hệ này phải được mô tả thành một nhóm đích:

- OLD201 đáp ứng toàn bộ nhóm hay chỉ một phần?
- Có được dùng kết quả nguồn để đáp ứng riêng một thành viên của nhóm không?
- Nếu OLD201 chỉ có 3 tín chỉ ở một phiên bản cũ hơn, quy tắc 4 tín chỉ có còn áp dụng không?
- Nếu người học đã học NEW210, kết hợp với OLD201 sẽ được phân bổ thế nào?
- Điểm và trạng thái đáp ứng được thể hiện ra sao mà không bịa hai kết quả học tập mới?

Nếu chính sách chấp thuận OLD201 đáp ứng cả hai yêu cầu, việc dùng cùng minh chứng cho hai đích là có chủ đích. Tuy nhiên, tín chỉ được tính ở cấp tổng phải theo quyết định phân bổ, không cộng 4 tín chỉ nguồn rồi cộng thêm 3 và 1 tín chỉ đích.

### 4.3. Nhiều nguồn sang một đích

Ví dụ: **OLD301, 2 tín chỉ + OLD302, 1 tín chỉ → NEW310, 3 tín chỉ**.

Phải biết toán tử kết hợp của nhóm nguồn:

- **Tất cả:** phải có cả OLD301 và OLD302, mỗi kết quả đạt điều kiện.
- **Một trong:** hoàn thành một trong các phương án được liệt kê là đủ.
- **Kết hợp theo ngưỡng:** chỉ được dùng nếu chính sách thật sự định nghĩa ngưỡng và cách tổng hợp.

Không lưu hai dòng độc lập “OLD301 → NEW310” và “OLD302 → NEW310” nếu ý nghĩa là bắt buộc hoàn thành cả hai. Hai dòng rời rất dễ bị hệ thống diễn giải thành hai phương án thay thế độc lập.

### 4.4. Nhiều nguồn sang nhiều đích

Ví dụ: một khối kiến thức cũ được thiết kế lại thành hai học phần mới. Trường hợp này thường cần nhóm nguồn, nhóm đích và quy tắc phân bổ rõ ràng, thay vì suy ra từ một ma trận dấu tích.

Hồ sơ cần nêu:

- Tập nguồn nào là bắt buộc, tập nào là lựa chọn.
- Các phiên bản đề cương được đối chiếu.
- Nhóm đích nào được hoàn thành khi đủ nguồn.
- Phần thiếu phải học bổ sung.
- Hạn mức tín chỉ hoặc phạm vi ghi nhận được duyệt.
- Cách xử lý khi đã có một số kết quả đích.

### 4.5. Không tự suy ra chiều ngược hoặc tính bắc cầu

Từ “OLD101 được dùng thay NEW110” không suy ra “NEW110 được dùng thay OLD101” cho mọi mục đích.

Từ “A được dùng thay B” và “B được dùng thay C” cũng không tự suy ra “A được dùng thay C”. Hai quyết định có thể khác cơ sở, chương trình, chuẩn đầu ra, ngưỡng điểm hoặc khoảng thời gian.

Nếu có nhu cầu áp dụng chiều ngược hoặc nối qua trung gian, phải có quy tắc được phê duyệt cho đúng tổ hợp. Hệ thống nên phát hiện chu trình và chuỗi ánh xạ chưa được duyệt để yêu cầu xử lý, không tự đi xuyên đồ thị đến mọi đích có thể tới.

## 5. Bảng ánh xạ nghiệp vụ tối thiểu

Một bản ghi ánh xạ không nên chỉ có hai cột “mã cũ” và “mã mới”. Các thuộc tính sau giúp xác định đúng quyết định:

| Nhóm thông tin | Nội dung cần lưu |
|---|---|
| Nhận diện | Mã quy tắc, phiên bản, trạng thái, loại quan hệ |
| Phạm vi tổ chức | Cơ sở đào tạo, đơn vị ban hành, đơn vị chuyên môn xác nhận |
| Phạm vi học thuật | Ngành, hệ đào tạo, chương trình và phiên bản, khóa tuyển sinh |
| Nguồn | Danh tính học phần, mã, phiên bản đề cương, tín chỉ, nhóm nguồn |
| Đích | Học phần hoặc yêu cầu chương trình, phiên bản, nhóm đích |
| Cách kết hợp | Tất cả nguồn, một trong các phương án, nhóm đích phải đáp ứng cùng nhau |
| Điều kiện kết quả | Ngưỡng điểm, trạng thái chính thức, điều kiện bổ sung, cách chọn lần học |
| Mục đích | Đăng ký, xét tiên quyết, học lại, xét tiến độ, xét tốt nghiệp hoặc mục đích khác được duyệt |
| Quyền lợi được ghi nhận | Phạm vi đáp ứng yêu cầu, tín chỉ được tính, phần thiếu, cách hiển thị |
| Thời gian | Ngày hiệu lực, ngày hết hiệu lực, mốc dùng để chọn phiên bản |
| Quản trị quyết định | Văn bản, người phê duyệt, ngày phê duyệt, lý do, phiên bản bị thay thế |
| Ngoại lệ | Có cho phép xét cá nhân không, cấp nào duyệt, cần minh chứng gì |

Một quy tắc có thể cho phép đáp ứng điều kiện tiên quyết nhưng chưa cho phép cộng tín chỉ tốt nghiệp. Vì vậy, trường “mục đích” và “quyền lợi được ghi nhận” phải được đọc cùng nhau.

Nếu chương trình của người học không có học phần đích, không tự chèn học phần đó vào chương trình. Cần xác định ánh xạ đang phục vụ việc mở lớp để học thay hay đang đánh giá một yêu cầu thật sự trong chương trình của họ.

## 6. Từ bảng mã đến quyết định cho từng người học

### 6.1. Các bước xử lý

1. **Xác định hồ sơ áp dụng:** cơ sở, chương trình theo khóa, phiên bản, ngành hoặc chuyên ngành, trạng thái chuyển chương trình nếu có.
2. **Xác định mục đích:** đang xét tiên quyết, cho học lại bằng mã mới, kiểm tra tiến độ hay xét tốt nghiệp.
3. **Chọn quy tắc có hiệu lực:** theo đúng mốc thời gian đã được chính sách định nghĩa. Không lấy “bản mới nhất” một cách vô điều kiện.
4. **Lấy kết quả nguồn hợp lệ:** giữ liên kết đến lần đăng ký, học phần thực học và kết quả chính thức.
5. **Đánh giá cả nhóm:** kiểm tra đủ thành phần, ngưỡng điểm, phiên bản nội dung và phần học bổ sung.
6. **Giải quyết giao nhau:** một kết quả có thể khớp nhiều quy tắc; chọn phương án theo chính sách phân bổ, không tùy tiện cộng mọi phương án.
7. **Lập quyết định có căn cứ:** đáp ứng đủ, đáp ứng một phần, chưa đủ điều kiện, không áp dụng hoặc cần xét thủ công.
8. **Cập nhật tiến độ đúng phạm vi:** ghi nhận yêu cầu được đáp ứng; không sửa kết quả gốc.
9. **Lưu vết:** nguồn đã dùng, quy tắc và chính sách đã dùng, thời điểm đánh giá, người hoặc quy trình phê duyệt.

Nếu hai quy tắc cùng có hiệu lực và xung đột mà chính sách không có thứ tự ưu tiên, kết quả phải là “cần xét thủ công”. Không chọn ngẫu nhiên quy tắc có mã lớn hơn hoặc ngày nhập dữ liệu muộn hơn.

```mermaid
flowchart TD
    A["Hồ sơ người học và mục đích xét"] --> B["Xác định cơ sở, chương trình theo khóa và phiên bản"]
    B --> C["Chọn quy tắc đúng phạm vi và thời gian hiệu lực"]
    C --> D{"Có quy tắc áp dụng không xung đột?"}
    D -->|Không| E["Ghi không áp dụng hoặc chuyển xét thủ công"]
    D -->|Có| F["Lấy kết quả chính thức từ các lần đăng ký thật"]
    F --> G{"Đủ nhóm nguồn và ngưỡng quy định?"}
    G -->|Chưa| H["Ghi chưa đủ và minh chứng còn thiếu"]
    G -->|Đủ| I["Phân bổ yêu cầu và tín chỉ không trùng"]
    I --> J["Lập phiếu đánh giá có căn cứ"]
    J --> K["Phê duyệt theo thẩm quyền rồi cập nhật đúng phạm vi"]
    E --> L["Lưu vết, giữ nguyên mã và điểm nguồn"]
    H --> L
    K --> L
```

Nhánh “không áp dụng” dùng khi xác định chắc chắn hồ sơ ngoài phạm vi; nhánh “xét thủ công” dùng khi thiếu căn cứ hoặc có xung đột chưa giải quyết. Hai nhánh không được gộp thành kết luận người học chưa đạt.

### 6.2. Các bất biến nghiệp vụ

- Mọi kết luận đều truy ngược được đến chương trình áp dụng và căn cứ phê duyệt.
- Kết quả gốc không bị thay mã, đổi điểm hoặc xóa để phù hợp với danh mục mới.
- Một quyết định không tự tạo một lần học hoặc lần thi chưa từng xảy ra.
- Một nguồn chưa đạt không trở thành đạt chỉ vì được liên kết với mã mới.
- Quan hệ nhiều nguồn bắt buộc không được đánh giá từng dòng rời.
- Tổng tín chỉ được tính không vượt mức đã được chính sách và quyết định phân bổ cho phép.
- Không tính hai lần cùng một phần kết quả vào các yêu cầu mà chính sách cấm dùng chung.
- Chạy lại cùng dữ kiện và cùng phiên bản quy tắc không tạo thêm bản công nhận hoặc tín chỉ trùng.
- Quyết định đã ban hành được giữ lịch sử khi điều chỉnh; không bị xóa dấu vết.
- Thay mã không tự thay đổi quyền đăng ký, học phí, xếp lịch, suất học hoặc thứ tự danh sách chờ.

## 7. Sản phẩm mẫu: chuyển danh mục nhưng giữ chương trình theo khóa

### 7.1. Quy tắc được AM phê duyệt

Trong chính sách AM-MAP-2026 phiên bản 1.2, ba quy tắc dưới đây chỉ áp dụng cho **CT-CNTT-K24 phiên bản 1**. Ký hiệu mũi tên thể hiện chiều xử lý được duyệt, không phải tương đương hai chiều mặc định.

| Mã quy tắc | Nguồn | Đích đáp ứng | Điều kiện giả định | Tín chỉ được tính ở ví dụ |
|---|---|---|---|---|
| MAP-01 | OLD101, 3 tín chỉ | NEW110, 3 tín chỉ | Nguồn chính thức, điểm từ 5,0 | Tối đa 3 |
| MAP-02 | OLD201, 4 tín chỉ | Cả NEW210, 3 tín chỉ và NEW211, 1 tín chỉ | Nguồn chính thức, điểm từ 5,0; phiên bản đề cương 2024 | Tối đa 4 cho cả nhóm |
| MAP-03 | Cả OLD301, 2 tín chỉ và OLD302, 1 tín chỉ | NEW310, 3 tín chỉ | Cả hai chính thức, từng học phần từ 5,0 | Tối đa 3 sau khi đủ nhóm |

Để tránh hiểu nhầm giữa cũ và mới, AM quy định riêng cho ví dụ:

- Với kết quả đã hoàn tất dưới mã cũ, các đích trên là cách biểu diễn đáp ứng khi đối chiếu với danh mục mới; không cộng lại tín chỉ nếu nguồn đã được tính trong cùng phần chương trình.
- Với sinh viên K24 chưa đạt OLD101, được đăng ký NEW110 để hoàn thành yêu cầu OLD101, nhưng phải dùng **quy tắc thay thế học lại MAP-04** riêng. MAP-01 không tự cho phép chiều ngược này.
- MAP-04 quy định kết quả NEW110 đạt từ 5,0 được dùng đáp ứng yêu cầu OLD101 của K24. Việc chọn điểm nào để tính trung bình dẫn chiếu chính sách học lại của AM, không do bảng ánh xạ quyết định.
- Các quy tắc này không cho phép dùng tín chỉ hai lần ở nhóm bắt buộc và tự chọn trong cùng chương trình.

### 7.2. Kết quả nguồn của SV24017

| Học phần thực học | Tín chỉ gốc | Điểm | Trạng thái tại thời điểm xét |
|---|---:|---:|---|
| OLD101 | 3 | 7,0 | Chính thức, đã đạt |
| OLD201, đề cương 2024 | 4 | 6,5 | Chính thức, đã đạt |
| OLD301 | 2 | 6,0 | Chính thức, đã đạt |
| OLD302 | 1 | Chưa có | Đang học, chưa có kết quả chính thức |

**Kết luận áp dụng:**

- MAP-01 đủ điều kiện. NEW110 có thể được ghi nhận là yêu cầu đã đáp ứng trong phạm vi được duyệt; nguồn vẫn là kết quả OLD101.
- MAP-02 đủ điều kiện cho cả nhóm NEW210 và NEW211. Phần tín chỉ được tính tối đa là 4, không phải 4 + 3 + 1.
- MAP-03 chưa đủ điều kiện. OLD301 đạt không đủ để ghi nhận NEW310 đã hoàn thành.
- Có 3 + 4 = **7 tín chỉ đáp ứng đầy đủ qua hai quy tắc hoàn tất**. Đây không phải 7 tín chỉ mới cộng thêm vào tín chỉ tích lũy nguồn.
- SV24017 đã có **9 tín chỉ nguồn đạt** trong các dòng trên, gồm OLD301 2 tín chỉ. Không được kết luận tiến độ toàn chương trình chỉ có 7 tín chỉ; cũng không được cộng 9 + 7. Phần OLD301 phải tiếp tục được đánh giá theo yêu cầu chương trình và quy tắc phân bổ, không biến mất vì nhóm MAP-03 chưa đủ.

Nếu NEW401 yêu cầu NEW310 đã hoàn thành và không chấp nhận đang học song hành, SV24017 chưa đáp ứng điều kiện tiên quyết thông qua MAP-03. Cho phép đăng ký theo ngoại lệ, nếu có, phải dùng quy trình và thẩm quyền khác.

### 7.3. Khi kết quả OLD302 xuất hiện

Giả sử OLD302 có kết quả chính thức 5,5 và không có điều kiện loại trừ khác:

- MAP-03 có đủ hai nguồn, mỗi nguồn từ 5,0.
- NEW310 được đánh dấu đáp ứng theo quyết định áp dụng.
- Cả nhóm được tính tối đa 3 tín chỉ ở phạm vi đã phê duyệt.
- Không tạo điểm NEW310 bằng trung bình 6,0 và 5,5 nếu chính sách không quy định cách quy đổi điểm.
- Không ghi một lần đăng ký NEW310 giả. Bằng chứng vẫn là hai lần đăng ký thực tế của OLD301 và OLD302.

Lúc này tổng phần đáp ứng hoàn tất của ba quy tắc là 3 + 4 + 3 = **10 tín chỉ**, không phải 10 tín chỉ cộng thêm vào 10 tín chỉ nguồn.

### 7.4. Phiếu đánh giá đầu-cuối và tiêu chí chấp nhận

Sản phẩm bàn giao là **phiếu dự thảo AM-EVAL-SV24017-01**, dùng đối chiếu tiến độ trong danh mục mới, chốt dữ liệu giả định lúc **09:00 ngày 03/08/2026, UTC+07:00**. Đầu vào là hồ sơ và kết quả tại mục 7.2; cơ sở AM, CT-CNTT-K24 phiên bản 1, AM-MAP-2026 phiên bản 1.2, kỳ tham chiếu HK1-2026-2027. Minh chứng kèm phiếu là các kết quả chính thức và trạng thái đang học tại mục 7.2, cùng bảng quy tắc được duyệt tại mục 7.1. Phiếu dự thảo chưa thay cho quyết định công nhận cá nhân của cấp có thẩm quyền.

| Dòng đánh giá | Minh chứng nguồn | Quy tắc | Đích biểu diễn | Kết luận tại mục 7.2 | Mức đáp ứng hoàn tất |
|---|---|---|---|---|---:|
| 01 | OLD101 chính thức 7,0, 3 tín chỉ | MAP-01 | NEW110 | Đủ điều kiện trong phạm vi được duyệt | 3 |
| 02 | OLD201 đề cương 2024 chính thức 6,5, 4 tín chỉ | MAP-02 | Cả NEW210 và NEW211 | Đủ cả nhóm đích; một minh chứng dùng theo nhóm | 4 cho cả nhóm |
| 03 | OLD301 chính thức 6,0; OLD302 chưa có kết quả | MAP-03 | NEW310 | Chưa đủ nhóm nguồn; cần kết quả OLD302 từ 5,0, chính thức | 0 qua MAP-03 lúc này |

**Kết luận phiếu:** tổng mức đáp ứng hoàn tất qua MAP-01 và MAP-02 là 7 tín chỉ, không cộng thêm vào 9 tín chỉ nguồn đạt. Giữ OLD301 2 tín chỉ trong lịch sử và tiếp tục phân bổ theo chương trình; dòng 03 bằng 0 chỉ nói về MAP-03, không xóa tín chỉ nguồn. NEW401 chưa đủ tiên quyết theo dữ kiện mục 7.2. Không phát sinh đăng ký, điểm đích hoặc khoản thu.

**Nhánh cập nhật:** khi OLD302 chính thức 5,5 như mục 7.3, tạo bản đánh giá tiếp theo liên kết phiếu trước; dòng 03 thành đủ, mức hoàn tất nhóm là 3 và tổng ba nhóm là 10. Giữ bản đánh giá trước cùng căn cứ thay đổi. Sau phê duyệt, cập nhật trạng thái đáp ứng; muốn vào NEW401 vẫn phải kiểm tra lịch, kỳ đăng ký và sức chứa. Nếu kết quả bị tạm giữ thay vì chính thức, giữ trạng thái chưa đủ và chuyển xử lý theo chính sách, không đoán điểm.

Ba lựa chọn thiết kế cần giải thích với phòng đào tạo:

1. **Tách nhóm khỏi từng dòng mã:** MAP-02 ghi hạn mức ở nhóm để báo cáo hai đích nhưng không nhân đôi 4 tín chỉ nguồn.
2. **Tách kết quả nguồn khỏi trạng thái đáp ứng:** có thể truy xuất lần đăng ký và lần thi thực tế khi học lại hoặc phúc khảo; không bịa một lần học NEW310.
3. **Gắn phiên bản và lưu bản đánh giá:** chạy lại cùng đầu vào không tạo công nhận trùng; dữ liệu thay đổi tạo bản có quan hệ trước–sau, không sửa ngầm quyết định đã chốt.

| Ca chấp nhận | Given | When | Then |
|---|---|---|---|
| AC-01 | SV24017 có dữ kiện mục 7.2 và đúng chính sách 1.2 | Đánh giá tiến độ | Hai nhóm đủ, một nhóm chưa đủ; tổng mức hoàn tất 7; lịch sử nguồn giữ nguyên |
| AC-02 | Phiếu đã có, đầu vào và phiên bản không đổi | Gửi lại cùng yêu cầu đánh giá | Trả cùng kết luận, không cộng thêm 7 tín chỉ hoặc sinh bản công nhận trùng |
| AC-03 | OLD302 trở thành chính thức 5,5 | Đánh giá lại | MAP-03 đủ; lưu căn cứ thay đổi, không tạo đăng ký NEW401 tự động |
| AC-04 | Hồ sơ thuộc K26 nhưng chỉ có các quy tắc được duyệt cho K24 | Chạy cùng bảng mã | Ghi không áp dụng cho hồ sơ đó; không diễn giải thành kết quả học tập không đạt |

## 8. Tác động tới các quy trình giáo dục liên quan

### 8.1. Kiểm tra điều kiện tiên quyết

Điều kiện tiên quyết có thể yêu cầu “đã đạt”, “đạt ít nhất một mức điểm” hoặc “được phép học song hành”. Ánh xạ chỉ cung cấp mối liên hệ; bộ xét điều kiện vẫn phải kiểm tra kiểu yêu cầu cụ thể.

Ví dụ, MAP-01 chấp nhận OLD101 từ 5,0 để hoàn thành một yêu cầu, nhưng NEW410 đòi kết quả tương đương NEW110 từ 6,5. Không được dùng kết luận “đã đáp ứng” mà bỏ qua ngưỡng 6,5. Cơ sở phải quy định liệu điểm nguồn có được so với ngưỡng đích và theo thang nào. Nếu chưa có quy tắc, cần xét thủ công.

### 8.2. Học lại và cải thiện điểm

Nếu học phần cũ không còn mở lớp:

- Chỉ dẫn người học tới lớp học phần mới được phê duyệt làm phương án thay thế.
- Giữ kết quả lần đăng ký cũ, kể cả kết quả không đạt.
- Tạo lần đăng ký thật cho lớp mới nếu người học tham gia học.
- Liên kết lần đăng ký mới với yêu cầu chương trình đang cần hoàn thành và căn cứ học thay.
- Áp dụng chính sách học lại hoặc cải thiện điểm có phiên bản để xác định số lần học, cách chọn điểm và học phí.

Một lần thi bổ sung hoặc thi lại thuộc lần đăng ký cũ không được đổi thành một lần học NEW110 chỉ vì danh mục đã đổi mã.

### 8.3. Trùng lịch, suất cuối và danh sách chờ

Bảng ánh xạ không phải công cụ bỏ qua kiểm tra đăng ký:

- Hai lớp học phần có mã khác nhau nhưng cùng đáp ứng một yêu cầu có thể là hai lựa chọn thay thế. Chính sách phải xác định có cấm đăng ký đồng thời không.
- Trùng lịch được kiểm tra trên buổi học thực tế của lớp, không trên tên hoặc mã học phần.
- Nếu một lớp phục vụ nhiều khóa và cùng dùng một sức chứa, các mã hiển thị không tạo ra những “suất cuối” độc lập.
- Việc giữ hoặc cấp suất cần kiểm tra trên nguồn sức chứa dùng chung; hai người đăng ký đồng thời không được cùng nhận suất cuối chỉ vì đi qua hai mã khác nhau.
- Danh sách chờ cần xác định gắn với lớp thực tế hay nhóm lớp tương đương. Thay mã không tự đưa người học lên đầu hàng hoặc nhân đôi vị trí chờ.

Đây là tác động cần đối chiếu khi thay danh mục, không có nghĩa mọi cơ sở phải dùng chung một mô hình danh sách chờ.

### 8.4. Phúc khảo và sửa kết quả

Sau phúc khảo, một kết quả nguồn có thể thay đổi điểm hoặc trạng thái. Hệ thống cần xác định các quyết định sử dụng nguồn đó:

1. Ghi nhận kết quả điều chỉnh cùng văn bản, thời điểm hiệu lực và lịch sử điểm.
2. Đánh dấu các đánh giá tiến độ hoặc tiên quyết liên quan cần xem xét lại.
3. Tính lại dự thảo hoặc kết quả chưa chốt theo chính sách áp dụng.
4. Với quyết định đã ban hành, thực hiện quy trình điều chỉnh có thẩm quyền; không âm thầm xóa công nhận.
5. Lưu rõ kết luận trước, kết luận sau và căn cứ thay đổi.

Nếu người học đã vào lớp tiếp theo hoặc đã có quyết định tốt nghiệp, không được tự động hủy quyền lợi chỉ từ một phép tính lại. Cần áp dụng chính sách xử lý hậu quả và thẩm quyền tương ứng của cơ sở.

### 8.5. Công nhận tín chỉ từ nơi khác

Một mã giống hệt ở cơ sở khác không phải cùng học phần. Công nhận phải dựa trên hồ sơ và quyết định của cơ sở tiếp nhận.

Cần tách:

- Minh chứng nguồn từ đơn vị cấp.
- Bản đối chiếu nội dung hoặc chuẩn đầu ra.
- Quy tắc khung nếu có.
- Quyết định công nhận cho cá nhân.
- Yêu cầu chương trình được đáp ứng và mức tín chỉ được tính.

Không biến bảng ánh xạ nội bộ AM thành danh sách công nhận tự động cho mọi chứng chỉ hoặc bảng điểm bên ngoài.

### 8.6. Học phí và xét tốt nghiệp

**Học phí:** đã công nhận kết quả không đồng nghĩa phát sinh học phí của mã mới. Nếu phải học bổ sung hoặc đăng ký học lại, khoản thu dựa trên lần đăng ký thật và chính sách tài chính có hiệu lực. Chênh lệch tín chỉ giữa nguồn và đích không tự tạo khoản thu hoặc hoàn tiền.

**Xét tốt nghiệp:** cần kiểm tra cả cơ cấu chương trình, nhóm bắt buộc/tự chọn, tổng tín chỉ, điều kiện điểm và các điều kiện khác. Hoàn thành một bảng ánh xạ không đồng nghĩa đủ điều kiện tốt nghiệp. Kết quả phải giải thích được “yêu cầu này được đáp ứng bằng nguồn nào, theo quy tắc nào”.

## 9. Quản trị vòng đời và phiên bản

### 9.1. Tách dự thảo khỏi quy tắc được phép áp dụng

Một vòng đời có thể gồm:

**Dự thảo → Thẩm định chuyên môn → Phê duyệt → Có hiệu lực → Hết hiệu lực hoặc bị thay thế.**

Trạng thái “đã nhập vào hệ thống” không có nghĩa “được áp dụng”. Quy tắc chưa được duyệt không được dùng để cấp quyền đăng ký hoặc chốt tốt nghiệp.

Một quy tắc hết hiệu lực vẫn có thể là căn cứ của quyết định quá khứ. Vì vậy, ngừng áp dụng cho hồ sơ mới không đồng nghĩa xóa quy tắc.

### 9.2. Hai trục thời gian cần phân biệt

- **Thời gian hiệu lực nghiệp vụ:** quy tắc được phép tác động đến những hồ sơ nào và từ thời điểm nào.
- **Thời gian hệ thống ghi nhận:** khi nào người quản trị nhập, sửa hoặc phát hiện quyết định.

Ví dụ, văn bản có hiệu lực từ 01/08 nhưng đến 15/08 mới nhập vào hệ thống. Một hồ sơ được xử lý ngày 10/08 có thể cần rà soát, nhưng không được viết lại lịch sử như thể hệ thống đã dùng quy tắc mới từ đầu.

### 9.3. Khi thay phiên bản

Nếu AM ban hành phiên bản 1.3 với ngưỡng mới:

- Nêu rõ có áp dụng cho quyết định cũ không.
- Xác định hồ sơ chưa chốt phải đánh giá lại.
- Tách báo cáo mô phỏng tác động khỏi thao tác thay đổi quyết định.
- Giữ phiên bản 1.2 và các quyết định từng dùng nó.
- Kiểm tra hồ sơ chuyển ngành, chuyển khóa hoặc được đổi chương trình bằng quyết định riêng.

Không tự chuyển toàn bộ sinh viên sang chương trình mới chỉ vì bảng ánh xạ đã được cập nhật.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Dùng chuỗi mã cho mọi năm, kể cả mã từng tái sử dụng | Bỏ danh tính và phiên bản đề cương nên nối nhầm kết quả lịch sử | Khớp cơ sở, danh tính, phiên bản nguồn và thời gian dùng mã; OLD201 đề cương 2023 không tự vào MAP-02 dành cho 2024 |
| Cùng tên và số tín chỉ thì tự cho tương đương | Khối lượng giống nhau không chứng minh chuẩn đầu ra tương ứng; cấp sai quyền học tập | Yêu cầu thẩm định học thuật và văn bản ghi rõ chiều, khóa, mục đích thay vì chỉ so hai cột mã |
| Chỉ OLD301 đạt hoặc OLD302 còn đang học mà ghi NEW310 hoàn tất | Tách nhóm bắt buộc thành lựa chọn độc lập hoặc coi đang học là đạt; mở sai tiên quyết NEW401 | Kiểm tra đủ cả nguồn chính thức từ 5,0 theo MAP-03; học song hành chỉ được dùng khi có quy tắc riêng |
| Cộng cả kết quả cũ, kết quả mới và mọi nhóm đích mà nguồn khớp | Nhầm minh chứng với tín chỉ được phân bổ; tính trùng giữa nhóm bắt buộc và tự chọn | Dùng quy tắc chọn kết quả và hạn chế dùng chung; OLD201 đáp ứng hai đích vẫn tối đa 4, không phải 8 tín chỉ |
| Nguồn 3 tín chỉ thay yêu cầu 4 thì tự thêm 1; hoặc so trực tiếp điểm hai thang | Thiếu quyết định về phần thiếu và quy đổi nên tạo tín chỉ hoặc điều kiện điểm không có căn cứ | Ghi mức được công nhận, phần cần học bổ sung hoặc miễn; chỉ quy đổi điểm theo quy tắc đã duyệt, chưa có thì xét thủ công |
| Quy tắc chỉ dùng tiên quyết nhưng cộng luôn vào tốt nghiệp | Không kiểm tra mục đích; báo đủ chương trình dù chưa được công nhận tín chỉ | Đọc mục đích và quyền lợi cùng nhau, chỉ cập nhật đúng yêu cầu được duyệt và tiếp tục kiểm tra cơ cấu tốt nghiệp |
| Có xung đột thì chọn bản nhập sau; chính sách mới thì xóa quyết định cũ | Nhầm thời điểm nhập với hiệu lực và mất căn cứ quyền lợi quá khứ | Áp thứ tự ưu tiên có thẩm quyền hoặc xét thủ công; giữ phiên bản cũ, quyết định cũ và hồ sơ điều chỉnh chuyển tiếp |
| Đăng ký qua hai mã hiển thị để giữ hai suất cho cùng nhu cầu | Nhầm bí danh học thuật với hai lớp thực tế; vượt sức chứa hoặc nhân đôi vị trí chờ | Kiểm tra lịch theo buổi học, chống đăng ký trùng theo chính sách và cấp suất từ một nguồn sức chứa thực tế dùng chung |

## 11. Kiểm chứng nghiệp vụ trước khi đưa vào vận hành

### 11.1. Bộ câu hỏi với phòng đào tạo và đơn vị chuyên môn

1. Đây là đổi mã của cùng một học phần hay quan hệ giữa các học phần khác nhau?
2. Quy tắc áp dụng cho chương trình, khóa, hệ và cơ sở nào?
3. Chiều áp dụng là gì? Có văn bản riêng cho chiều ngược không?
4. Một nhóm nguồn cần đủ tất cả hay được chọn một phương án?
5. Mục đích được duyệt là tiên quyết, học thay, công nhận tín chỉ hay xét tốt nghiệp?
6. Dùng kết quả của lần học nào khi có nhiều lần đăng ký hoặc nhiều lần thi?
7. Kết quả chờ xác nhận, phúc khảo hoặc bị tạm giữ được xử lý ra sao?
8. Cách tính tín chỉ và điểm trung bình khác nhau ở điểm nào?
9. Một kết quả có được đáp ứng nhiều yêu cầu không? Phần nào bị cấm tính trùng?
10. Dùng mốc nào để chọn phiên bản chính sách?
11. Ai phê duyệt ngoại lệ và ai được điều chỉnh quyết định đã ban hành?
12. Khi thay mã, lớp đang mở, danh sách chờ, học phí và các quyết định lịch sử có bị tác động không?

### 11.2. Các ca kiểm chứng có đầu ra rõ ràng

| Ca | Dữ kiện | Kết quả mong đợi theo chính sách ví dụ |
|---|---|---|
| T01 | SV K24, OLD101 chính thức 7,0 | MAP-01 đáp ứng; không tạo điểm hay đăng ký NEW110 |
| T02 | SV K26 có OLD101 7,0, chỉ có quy tắc cho K24 | Không tự áp dụng MAP-01 |
| T03 | OLD301 đạt, OLD302 đang học | MAP-03 chưa đáp ứng |
| T04 | OLD301 6,0 và OLD302 5,5 chính thức | MAP-03 đáp ứng; mức tính tối đa 3 tín chỉ |
| T05 | OLD201 đề cương 2023 | Không tự áp dụng MAP-02 dành cho đề cương 2024 |
| T06 | OLD201 đạt, nhóm NEW210 và NEW211 cùng được đáp ứng | Mức tính nhóm tối đa 4 tín chỉ; không cộng nguồn và đích |
| T07 | OLD101 không đạt, sinh viên đăng ký NEW110 | Cần MAP-04 và kiểm tra đăng ký thật; MAP-01 không đủ |
| T08 | Chạy đánh giá hai lần với cùng hồ sơ và quy tắc | Không nhân đôi công nhận hoặc tín chỉ |
| T09 | Phúc khảo thay đổi điểm nguồn của quyết định đã chốt | Ghi nhận tác động và chuyển quy trình điều chỉnh, không xóa âm thầm |
| T10 | Hai người tranh một suất chung qua hai mã hiển thị | Chỉ một người được xác nhận suất; người còn lại xử lý theo quy tắc chờ |
| T11 | Quy tắc hết hiệu lực sau khi đã dùng cho hồ sơ cũ | Vẫn truy xuất được căn cứ lịch sử |
| T12 | Có cả OLD101 và NEW110 đã đạt trong cùng phần chương trình | Không tự cộng 6 tín chỉ; chọn và phân bổ theo chính sách |

Các ca này kiểm tra ý nghĩa nghiệp vụ, không thay thế vòng thẩm định chuyên môn của cơ sở.

## Bài thực hành

Các bài là **bốn hồ sơ độc lập**; không cộng dồn kết quả hoặc suất học giữa các bài. Dùng cơ sở AM, CT-CNTT-K24 phiên bản 1 và AM-MAP-2026 phiên bản 1.2 đã mô tả, trừ hồ sơ K26 ở Bài 2; quyết định đổi mã ở Bài 1 và chính sách đăng ký ở Bài 4 được ghi phiên bản bổ sung riêng.

### Bài 1. Lưu lịch sử khi chỉ đổi mã

Theo quyết định giả định **AM-CODE-2026 phiên bản 1.0**, AM xác nhận OLD501 và NEW510 là hai mã theo thời gian của **cùng một danh tính học phần**, không đổi nội dung. SV24051 đã đăng ký R-51 tại lớp L-OLD501-01, kỳ HK2-2024-2025, thi lần 1 được 4,0 và thi lần 2 được 6,0; 6,0 là kết quả chính thức được AM xác nhận cho lần đăng ký đó. Từ HK1-2026-2027, mã hiển thị của danh mục là NEW510. Quyết định đổi mã không yêu cầu học lại.

**Đầu ra:** lập bảng phân loại học phần, mã theo thời gian, lớp học phần, kỳ học, lần đăng ký và lần thi; ghi rõ những bản ghi lịch sử phải giữ và số lần đăng ký mới được tạo bởi riêng việc đổi mã. Không tự suy ra cách tính trung bình tích lũy.

### Bài 2. Đánh giá nhóm đích và phạm vi

SV24061 có OLD201 đề cương 2024, 4 tín chỉ, chính thức 7,0 và đã học thêm NEW210, 3 tín chỉ, chính thức 8,0. Chỉ xét **nhóm NEW210 + NEW211** bằng MAP-02; chính sách phân bổ giả định của bài chọn OLD201 làm minh chứng cho toàn nhóm và không tính thêm NEW210 vào cùng nhóm. SV26061 thuộc CT-CNTT-K26 phiên bản 2 cũng có OLD201 đề cương 2024 chính thức 7,0, nhưng không có quy tắc cho K26. Hai hồ sơ không có quyết định chuyển chương trình.

**Đầu ra:** lập hai dòng quyết định nêu phạm vi áp dụng, minh chứng, đích đáp ứng và tín chỉ được tính cho nhóm; giải thích vì sao không được cộng 4 + 3 + 1 + 3 và không tự áp MAP-02 cho K26. Không kết luận tổng tín chỉ tích lũy toàn chương trình từ dữ kiện của một nhóm.

### Bài 3. Học thay và phúc khảo

Tiếp tục dùng Học viện AM, CT-CNTT-K24 phiên bản 1 và AM-MAP-2026 phiên bản 1.2.

Sinh viên **SV24028** có:

| Kết quả | Tín chỉ | Điểm | Trạng thái |
|---|---:|---:|---|
| OLD101 | 3 | 4,0 | Chính thức, chưa đạt |
| NEW110 | 3 | 6,0 | Chính thức, học thay theo MAP-04 đã được duyệt |
| OLD301 | 2 | 6,0 | Chính thức |
| OLD302 | 1 | 4,5 | Chính thức; đang đề nghị phúc khảo |

Các dữ kiện bổ sung:

- Yêu cầu OLD101 trong chương trình K24 được đáp ứng bằng NEW110 theo MAP-04.
- MAP-03 yêu cầu cả OLD301 và OLD302 chính thức, từng học phần từ 5,0.
- Đề nghị phúc khảo chưa làm thay đổi kết quả chính thức hiện tại.
- NEW401 chỉ cho đăng ký khi đã hoàn thành NEW310 hoặc có quyết định ngoại lệ.
- Sinh viên chưa có quyết định ngoại lệ.
- Chưa cung cấp chính sách chọn điểm khi học lại để tính trung bình.

Hãy trả lời:

1. Có được sửa dòng OLD101 thành NEW110 và thay điểm 4,0 bằng 6,0 không?
2. Yêu cầu OLD101 đã được đáp ứng chưa? Dùng căn cứ nào?
3. NEW310 đã được đáp ứng qua MAP-03 chưa?
4. Có được đăng ký NEW401 ngay không?
5. Có đủ căn cứ kết luận điểm nào được tính vào trung bình tích lũy không?
6. Nếu phúc khảo OLD302 thành 5,5, cần xem xét lại những kết luận nào?

### Bài 4. Hai mã, một lớp, một suất còn lại

Trong hồ sơ độc lập này, lớp thực tế **L-NEW110-01**, kỳ HK1-2026-2027, được hiển thị bằng OLD101 hoặc NEW110 cho các khóa liên quan nhưng chỉ có **một sức chứa dùng chung**, còn 1 suất. Lớp học thứ Hai 08:00–10:00. SV24041, SV24042 và SV24043 đều chưa đạt OLD101, đủ điều kiện dùng MAP-04; kỳ đăng ký đang mở và không có rào cản nào khác ngoài lịch và sức chứa nêu dưới đây.

Chính sách đăng ký **AM-REG-2026 phiên bản 1.0 giả định, chỉ bổ sung cho bài này**, quy định: kiểm tra trùng lịch trước cấp suất; người trùng lịch bị từ chối và không vào danh sách chờ; người đủ điều kiện được xét theo số tiếp nhận tăng dần; khi hết suất thì xếp chờ cùng lớp; gửi lại cùng mã yêu cầu không tạo thêm đăng ký hoặc vị trí chờ.

| Người học | Số tiếp nhận / mã yêu cầu | Mã dùng trên màn hình | Lịch khác đã đăng ký |
|---|---|---|---|
| SV24041 | 120 / REQ-41 | OLD101 | Không trùng |
| SV24042 | 121 / REQ-42 | NEW110 | Thứ Hai 09:00–11:00 |
| SV24043 | 122 / REQ-43 | NEW110 | Không trùng |

**Đầu ra:** lập bảng xác nhận suất, từ chối hoặc xếp chờ kèm lý do và lớp thực tế cho từng người; nêu kết quả gửi lại REQ-41; viết hai tiêu chí Given–When–Then kiểm tra sức chứa và tính lặp an toàn. Chưa yêu cầu tự động chuyển người chờ vào lớp khi có người hủy.

## Đáp án gợi ý

<details>
<summary>Đáp án bốn bài thực hành</summary>

### Bài 1

| Đối tượng | Kết luận |
|---|---|
| Học phần và mã | Một danh tính học phần; OLD501 và NEW510 là mã theo thời gian, không phải hai kết quả tích lũy |
| Lớp học phần | Giữ L-OLD501-01 với mã được dùng khi mở lớp; mã danh mục hiện tại không viết đè lớp lịch sử |
| Kỳ học | Giữ HK2-2024-2025 của lần học thật, không chuyển sang HK1-2026-2027 |
| Lần đăng ký | Giữ R-51; việc đổi mã tạo **0 lần đăng ký mới** vì không có học lại thực tế |
| Lần thi | Giữ hai lần thi 4,0 và 6,0, cùng căn cứ xác nhận kết quả chính thức 6,0 |

Danh mục có thể hiển thị bí danh hiện tại kèm mã lịch sử. Không được biến hai lần thi thành hai lần học; chính sách đổi mã cũng không cung cấp cách chọn điểm tính trung bình tích lũy.

### Bài 2

| Hồ sơ | Kết luận theo phạm vi bài |
|---|---|
| SV24061, K24 phiên bản 1 | MAP-02 áp dụng; OLD201 đề cương 2024 chính thức 7,0 đáp ứng cả NEW210 và NEW211, tính **4 tín chỉ cho nhóm** |
| SV26061, K26 phiên bản 2 | MAP-02 không áp dụng do sai chương trình/khóa; chưa có căn cứ ghi nhận qua quy tắc này, không kết luận sinh viên học không đạt |

Phép cộng 4 + 3 + 1 + 3 = 11 đã cộng nguồn, biểu diễn đích và kết quả NEW210 thêm một lần, trái chính sách phân bổ của bài. Kết quả NEW210 8,0 của SV24061 vẫn được giữ trong lịch sử nhưng không tăng mức tính của nhóm này. Việc dùng nó cho yêu cầu khác phải có quy tắc riêng, không suy ra từ bài.

### Bài 3

1. **Không.** Phải giữ hai kết quả thật, hai lần đăng ký thật và quan hệ học thay. Không viết lại lịch sử.
2. **Có**, trong phạm vi ví dụ, bằng kết quả NEW110 6,0 và MAP-04. MAP-01 không phải căn cứ cho chiều này.
3. **Chưa.** OLD302 hiện là 4,5, dưới ngưỡng 5,0. Đơn phúc khảo không tự làm điểm đạt.
4. **Chưa được theo điều kiện đã cho.** Chưa hoàn thành NEW310 và chưa có ngoại lệ.
5. **Chưa đủ.** Biết kết quả đáp ứng yêu cầu không đồng nghĩa đã biết cách tính trung bình. Cần chính sách học lại áp dụng cho hồ sơ này.
6. Khi điểm 5,5 trở thành chính thức, đánh giá lại MAP-03 và điều kiện NEW401. Nếu đủ các điều kiện khác, NEW310 có thể được ghi nhận đáp ứng; đăng ký NEW401 còn phải qua kỳ đăng ký, lịch, sức chứa và các điều kiện còn lại. Không tự tạo một đăng ký NEW401 từ việc thay đổi điểm.

### Bài 4

| Người học | Kết quả | Căn cứ |
|---|---|---|
| SV24041 | Xác nhận 1 suất tại L-NEW110-01 | Đủ điều kiện, không trùng lịch, số tiếp nhận 120 sớm nhất; OLD101 chỉ là cách hiển thị |
| SV24042 | Từ chối vì trùng lịch, không xếp chờ | Khoảng 09:00–10:00 giao với lớp đã đăng ký; MAP-04 không miễn kiểm tra lịch |
| SV24043 | Chờ vị trí 1 tại L-NEW110-01 | Đủ điều kiện nhưng suất chung đã được cấp; người trùng lịch không chiếm vị trí chờ |

Gửi lại REQ-41 trả kết quả đã xác nhận, không lấy thêm suất. Không tạo đăng ký OLD101 và NEW110 song song cho SV24041 vì chỉ có một lớp học thực tế.

- **AC sức chứa:** Given lớp còn 1 suất và REQ-41, REQ-43 đều hợp lệ, When xử lý hai yêu cầu theo thứ tự tiếp nhận, Then chỉ REQ-41 được xác nhận, REQ-43 chờ vị trí 1 và số suất còn lại bằng 0, kể cả hai yêu cầu đi qua hai mã hiển thị khác nhau.
- **AC lặp an toàn:** Given REQ-41 đã xác nhận, When cùng yêu cầu được gửi lại, Then trả cùng kết quả; số đăng ký xác nhận, số suất và danh sách chờ không đổi.

</details>

## Câu hỏi tự kiểm tra

1. Tại sao có OLD101 → NEW110 và NEW110 → NEW120 chưa đủ để kết luận OLD101 → NEW120?
2. Khi nào nên mô hình mã mới là bí danh, khi nào cần một quan hệ học thuật có điều kiện?
3. Vì sao “phiên bản nhập vào hệ thống gần nhất” không phải lúc nào cũng là phiên bản được dùng để xét?
4. Một minh chứng xuất hiện ở hai yêu cầu đích có luôn là tính trùng không? Cần kiểm tra cấp nào để kết luận?
5. Mã OLD101 trên bảng điểm cơ sở khác có đủ để dùng bảng ánh xạ nội bộ AM không?
6. Vì sao hết hiệu lực áp dụng cho hồ sơ mới không có nghĩa được xóa quy tắc và các quyết định đã dùng nó?

<details>
<summary>Đáp án sáu câu hỏi tự kiểm tra</summary>

1. Không tự suy ra tính bắc cầu: hai quy tắc có thể khác chương trình, mục đích, ngưỡng và thời gian hiệu lực. Chỉ áp đường nối nếu tổ hợp đó được thẩm định và phê duyệt rõ.
2. Dùng bí danh khi cơ sở xác nhận cùng danh tính học phần và chỉ đổi mã theo thời gian. Nếu thay đổi nội dung, chuẩn đầu ra hoặc thay thế yêu cầu của một khóa thì cần quan hệ có phạm vi và điều kiện, không chỉ một tên gọi mới.
3. Chính sách có mốc hiệu lực nghiệp vụ và điều khoản chuyển tiếp; thời điểm nhập là một trục khác. Bản nhập muộn có thể áp dụng hồi tố theo quyết định, nhưng không được giả vờ hệ thống đã dùng nó trong quá khứ.
4. Không luôn trùng: MAP-02 chủ ý cho một nguồn đáp ứng cả nhóm hai đích. Phải kiểm tra hạn mức tín chỉ nhóm, phân bổ toàn chương trình và quy định cấm dùng chung; hai màn hình có cùng minh chứng không tự chứng minh đã cộng hai lần.
5. Không. Cần nhận diện cơ sở cấp, phiên bản nội dung, hồ sơ minh chứng và quyết định của AM về công nhận tín chỉ; giống chuỗi mã không tạo tương đương liên trường.
6. Quyết định cũ cần căn cứ có thể truy xuất và người học có quyền lợi đã được xác lập. Giữ bản cũ cùng lịch sử điều chỉnh; chỉ thay đổi kết luận bằng quy trình có thẩm quyền và điều khoản chuyển tiếp phù hợp.

</details>

## Checklist nghiệm thu

- [ ] Nhận diện được cơ sở, chương trình theo khóa và phiên bản cho từng hồ sơ xét, không tự chuyển K24 sang K26.
- [ ] Phân biệt được bí danh đổi mã với quan hệ tương đương, học thay và quyết định công nhận cá nhân bằng căn cứ học thuật.
- [ ] Mỗi quy tắc có chiều, mục đích, nhóm nguồn/đích và trạng thái phê duyệt rõ; chiều ngược và bắc cầu chỉ dùng khi được duyệt riêng.
- [ ] Chọn phiên bản bằng đúng mốc hiệu lực và điều khoản chuyển tiếp; truy xuất được văn bản, không chỉ ngày nhập dữ liệu.
- [ ] Kiểm thử nguồn chưa chính thức, đề cương khác phiên bản và nhóm nguồn còn thiếu với kết luận mong đợi cụ thể.
- [ ] Giữ mã, điểm, kỳ, lớp, lần đăng ký và lần thi gốc; ánh xạ không tạo điểm đích, đăng ký hoặc học phí giả.
- [ ] Kiểm tra hạn mức nhóm và phân bổ bắt buộc/tự chọn bằng ca có cả nguồn cũ lẫn kết quả đích, không cộng nguồn và đích hai lần.
- [ ] Tách đủ điều kiện tiên quyết khỏi hoàn tất yêu cầu tín chỉ và cách chọn điểm trung bình khi học lại.
- [ ] Đối chiếu lịch buổi học, nguồn sức chứa và danh sách chờ dùng chung khi nhiều mã hiển thị cùng một lớp.
- [ ] Chạy lại cùng yêu cầu không nhân đôi công nhận, đăng ký hoặc vị trí chờ; có kết quả đối chiếu trước và sau.
- [ ] Phúc khảo hoặc thay chính sách tạo dấu vết đánh giá lại; quyết định đã chốt được chuyển quy trình điều chỉnh, không xóa âm thầm.
- [ ] Phiếu kết luận nêu được nguồn, quy tắc, phần thiếu và thẩm quyền xử lý ngoại lệ; trường hợp ngoài phạm vi không bị gắn nhầm là học không đạt.

## Kết luận

Ánh xạ mã cũ sang mã mới là một cơ chế bảo toàn ý nghĩa học thuật và quyền lợi theo chương trình của người học, không phải thao tác thay chuỗi ký tự.

Một thiết kế nghiệp vụ đáng tin cậy cần giữ đồng thời ba lớp:

1. **Lịch sử thật:** đã học học phần nào, trong lớp và kỳ nào, qua lần đăng ký và lần thi nào.
2. **Quy tắc được phê duyệt:** nguồn nào được dùng cho yêu cầu nào, theo chiều, điều kiện, cơ sở và phiên bản chính sách nào.
3. **Quyết định áp dụng:** hồ sơ này được đáp ứng đến đâu, tín chỉ được tính thế nào và có căn cứ gì.

Giữ riêng ba lớp đó giúp việc đổi danh mục không phá lịch sử, không tính trùng tín chỉ và không cấp sai quyền đăng ký hoặc kết luận tốt nghiệp.

## Tài liệu tham khảo

1. [Bộ Giáo dục và Đào tạo — Thông tư 08/2021/TT-BGDĐT, Quy chế đào tạo trình độ đại học](https://vanban.chinhphu.vn/?docid=203159&pageid=27160). Tra cứu khung đào tạo theo tín chỉ, học lại, công nhận kết quả học tập và chuyển đổi tín chỉ; khi áp dụng phải xác nhận văn bản sửa đổi, quy chế cơ sở và phạm vi khóa tương ứng, không lấy AM-MAP làm quy định pháp luật.
2. [European Commission — ECTS Users’ Guide 2015](https://education.ec.europa.eu/sites/default/files/document-library-docs/ects-users-guide_en.pdf). Tra cứu phần công nhận, chuyển đổi và tích lũy tín chỉ dựa trên chuẩn đầu ra, cùng minh chứng như bảng điểm; dùng làm khung tham khảo, không mặc định tín chỉ AM là ECTS hoặc có tỷ lệ quy đổi chung.
3. [1EdTech — OneRoster, bộ đặc tả phiên bản 1.2](https://standards.1edtech.org/oneroster/). Tra cứu mô hình phân biệt Course, Class, Academic Session và Enrollment khi trao đổi danh mục và danh sách lớp; chuẩn trao đổi không thay thế thẩm định tương đương học thuật hoặc chính sách công nhận tín chỉ của cơ sở.

