# Dự báo nhu cầu từ lộ trình học tập từng khóa

> **Trọng tâm bài học:** chuyển nghĩa vụ học tập còn thiếu của từng người trên chương trình áp dụng thành nhu cầu theo học phần và kỳ học, có phân nhóm chắc chắn, chờ kết quả và bị chặn. **Nguyên tắc cốt lõi:** đếm người học duy nhất trước khi tính số lớp; một dự báo không thay thế kiểm tra điều kiện đăng ký, lịch khả thi hay xác nhận suất học.

## Mục tiêu học tập

- Phân biệt học phần, lớp học phần, kỳ học, lần đăng ký và lần thi khi chọn đơn vị đếm nhu cầu.
- Xác định phần còn thiếu theo chương trình áp dụng từng khóa/người học và phiên bản chính sách của cơ sở đào tạo.
- Tính ba kịch bản nhu cầu từ các nhóm loại trừ nhau, gồm chờ tiên quyết, học lại, thi lại, phúc khảo và công nhận tín chỉ.
- Kiểm chứng phương án số lớp bằng giới hạn sĩ số, tổ hợp lịch, khả năng ghép khóa và nguồn lực thay vì chỉ chia tổng cho sức chứa.
- Đối soát nhu cầu đã phục vụ/chưa phục vụ khi có tranh suất cuối, nhiều dòng chờ hoặc thay đổi kết quả học vụ, đồng thời giữ lịch sử dự báo.

## 1. Bài toán nghiệp vụ cần giải

Trước mỗi kỳ học, cơ sở đào tạo cần biết học phần nào có khả năng được đăng ký, bao nhiêu người học cần học và nhóm nào cần được bảo đảm một lựa chọn học được. Kết quả này là đầu vào để đề xuất mở lớp học phần, bố trí giảng viên, phòng học, phòng thực hành và khung giờ. Dự báo không tự tạo quyền đăng ký, không giữ suất và không thay quyết định phê duyệt mở lớp.

Lấy số sinh viên của một khóa nhân với danh sách học phần trong học kỳ mẫu chỉ tạo được nhu cầu danh nghĩa. Thực tế có người đã được công nhận tín chỉ, đang bảo lưu, học chậm tiến độ, chờ kết quả học phần tiên quyết hoặc còn nợ học phần của chương trình cũ. Người học khóa sau cũng có thể học vượt nếu chính sách của cơ sở cho phép. Vì vậy, đơn vị phân tích phải đi tới từng người học và yêu cầu chương trình mà người đó còn phải hoàn thành.

Bài học thuộc nghiệp vụ quản lý giáo dục và đào tạo, tập trung vào cách chuyển lộ trình của từng khóa thành nhu cầu mở lớp có thể giải thích. Các kỹ thuật BA nền tảng không được nhắc lại. Phạm vi liên quan gồm dữ liệu tuyển sinh, nhập học, chương trình đào tạo, kết quả học tập, đăng ký học, thi, công nhận tín chỉ và trạng thái học vụ; bài này không thay thế quy trình vận hành của các phân hệ đó.

**Đầu ra mong muốn:** một phiên bản dự báo theo học phần, kỳ học, cơ sở/campus, hình thức đào tạo và các nhóm người học có thể học chung; đi kèm kịch bản thấp, cơ sở, cao, các điều kiện còn chờ và phương án sức chứa khả thi.

## 2. Phân biệt các đối tượng trước khi đếm

| Đối tượng | Ý nghĩa trong dự báo | Sai lầm cần tránh |
|---|---|---|
| Khóa tuyển sinh | Nhóm nhập học theo một đợt/năm; là một chiều phân tích tiến độ | Coi mọi người cùng khóa có tiến độ và chương trình giống hệt nhau |
| Chương trình áp dụng | Phiên bản chương trình được gán có hiệu lực cho từng người học, thường theo khóa, ngành/chuyên ngành và quyết định điều chỉnh | Dùng chương trình mới nhất cho cả các khóa cũ |
| Học phần | Đơn vị học thuật có mã, phiên bản nội dung và số tín chỉ; đáp ứng một hay nhiều yêu cầu chương trình theo quyết định hợp lệ | Coi hai mã gần giống nhau đương nhiên tương đương |
| Kỳ học | Khoảng đào tạo và cửa sổ học vụ đích của dự báo | Cộng nhu cầu kỳ hè vào kỳ chính khi chưa có chính sách và kế hoạch tương ứng |
| Lớp học phần | Một lần tổ chức giảng dạy học phần trong kỳ, có lịch, giảng viên, địa điểm và sức chứa | Đồng nhất số người cần học với số lớp cần mở |
| Lần đăng ký | Một giao dịch/lượt người học đăng ký một lớp học phần, có trạng thái và dấu vết thay đổi | Đếm cả đăng ký bị hủy và đăng ký thay thế như hai người cần học |
| Lần thi | Một lần đánh giá/thi theo quy định, có thể thuộc cùng một lần học và không yêu cầu học lại | Mỗi người thi lại đều bị cộng vào nhu cầu một lớp mới |
| Nhu cầu học | Ý định hoặc nghĩa vụ dự kiến hoàn thành một yêu cầu chương trình trong kỳ đích | Coi nhu cầu dự kiến là đăng ký đã xác nhận |

Một người có thể có nhiều lần đăng ký và nhiều lần thi cho cùng học phần trong lịch sử. Dự báo phải xác định kết quả nào đang có hiệu lực, nghĩa vụ nào còn thiếu và hành động tiếp theo là học lại, thi lại, chờ phúc khảo hay chờ công nhận tín chỉ.

Khóa tuyển sinh là điểm xuất phát, không phải khóa định danh duy nhất của chương trình. Ví dụ, hai người cùng khóa có thể thuộc hai chuyên ngành khác nhau; một người chuyển ngành có thể được áp dụng chương trình chuyển tiếp theo quyết định riêng. Cần lưu rõ quan hệ người học → chương trình áp dụng → phiên bản yêu cầu, cùng hiệu lực thời gian.

## 3. Chốt ngữ cảnh và phiên bản chính sách

Trước khi tính số lượng, cần chốt ít nhất:

- Cơ sở đào tạo, campus, ngành/chuyên ngành, trình độ và hình thức đào tạo.
- Kỳ học đích, thời điểm chụp dữ liệu và thời điểm dự kiến kiểm tra đủ điều kiện đăng ký.
- Phiên bản chương trình thực tế áp dụng cho từng nhóm/người học, kể cả quyết định chuyển tiếp hoặc ngoại lệ đã được duyệt.
- Phiên bản chính sách về tiên quyết, học trước/song hành, học lại, học cải thiện, số tín chỉ tối đa, tình trạng học vụ, mở lớp, danh sách chờ và công nhận tín chỉ.
- Danh mục học phần và bảng tương đương/thay thế có phạm vi áp dụng, ngày hiệu lực, cơ quan phê duyệt.
- Phạm vi dự báo: chỉ người đang học, hay có thêm người dự kiến nhập học. Nếu có nhóm chưa nhập học, phải tách thành kịch bản tuyển sinh, không coi là người học đã hoạt động.

Một quy tắc phải trả lời được: áp dụng tại cơ sở nào, cho ai, từ khi nào và theo phiên bản nào. Không suy ra một quy định chung cho mọi trường từ ví dụ trong bài.

Trong bài này, mọi số liệu và quy tắc mang mã **Cơ sở Minh An / HV-2027.1** đều là giả định học tập, không phải quy định của một trường thực tế. Một phiên bản chính sách có ngày hiệu lực trong kỳ đích cũng chưa đủ: cần kiểm tra điều khoản chuyển tiếp để biết nó có áp dụng cho khóa cũ hay không.

## 4. Dữ liệu cần có để đi từ lộ trình tới nhu cầu

### 4.1. Lộ trình dự kiến và tiến độ thực tế

Lộ trình mẫu cho biết học phần thường được xếp ở học kỳ thứ mấy. Tiến độ thực tế cho biết người học đã hoàn thành gì và còn thiếu gì. Hai lớp dữ liệu này cần được đối chiếu, không ghi đè lên nhau.

| Nhóm dữ liệu | Chi tiết tối thiểu | Tác dụng |
|---|---|---|
| Hồ sơ và trạng thái học vụ | Mã người học, khóa, chương trình áp dụng, campus, trạng thái và thời gian hiệu lực | Loại/tách bảo lưu, thôi học, chuyển cơ sở; không loại chỉ vì còn một khoản công nợ chưa đến hạn |
| Yêu cầu chương trình | Nhóm bắt buộc/tự chọn, tín chỉ cần đạt, học kỳ gợi ý, tiên quyết, song hành, điều kiện riêng | Xác định nghĩa vụ còn thiếu và thời điểm hợp lý để học |
| Kết quả học tập | Kết quả có hiệu lực, lần học/lần thi liên quan, mức độ chính thức, phúc khảo đang xử lý | Phân biệt đã hoàn thành, phải học lại và còn chờ kết luận |
| Công nhận tín chỉ | Đề nghị, quyết định, học phần/yêu cầu được đáp ứng, chương trình và hiệu lực áp dụng | Chỉ kết quả được công nhận hợp lệ mới loại bỏ nghĩa vụ tương ứng |
| Kế hoạch cá nhân | Học phần muốn học, kỳ mong muốn, mức ưu tiên, lựa chọn thay thế, ngày xác nhận | Phân biệt nhu cầu có ý định rõ với suy đoán từ lộ trình |
| Đăng ký và danh sách chờ | Lớp, trạng thái, lần đăng ký, thời điểm, các nguyện vọng thay thế | Hiệu chỉnh dự báo trong quá trình đăng ký mà không đếm trùng |
| Khả năng tổ chức | Giới hạn sĩ số, giảng viên, thiết bị, phòng, lịch và điều kiện ghép nhóm | Chuyển nhu cầu học thuật sang đề xuất mở lớp thực hiện được |

Nếu chưa có lịch lớp, chỉ có thể kiểm tra các khung giờ bị hạn chế hoặc các ràng buộc đã biết. Không được ghi “không trùng lịch” như một kết luận cuối cùng. Khi có lịch dự kiến, phải kiểm tra lại lịch toàn bộ các lớp người học cần học, kể cả ca thực hành bắt buộc và thời gian di chuyển nếu chính sách của cơ sở có quy định.

### 4.2. Hạt dữ liệu để đếm duy nhất

Một dòng nhu cầu nên biểu diễn **một người học, một yêu cầu/học phần cần đáp ứng và một kỳ học đích**, trong một phiên bản dự báo. Khóa nghiệp vụ cần ổn định trước khi cộng tổng. Với học phần cụ thể, có thể dùng:

```text
(nguoi_hoc_id, hoc_phan_dich_id, ky_hoc_dich_id)
```

Với yêu cầu tự chọn chưa chọn học phần, dùng mã nhóm yêu cầu và lưu các lựa chọn bên dưới. Khi chuyển từ nhóm tự chọn sang học phần cụ thể, phải phân bổ hoặc thay thế nhu cầu gốc, không giữ cả hai như hai nhu cầu độc lập.

Một dòng nên lưu nguồn phát sinh, chương trình áp dụng, trạng thái đủ điều kiện, mức độ chắc chắn, mã chính sách và lý do đưa vào/loại ra. Nếu có hai hệ thống cùng đưa một người vào kế hoạch học phần, hợp nhất theo khóa nghiệp vụ nhưng giữ cả hai nguồn để truy vết.

## 5. Quy trình lập dự báo theo từng khóa

Sơ đồ giữ riêng nhu cầu học thuật và khả năng phục vụ, tránh biến người đang bị chặn thành người “không có nhu cầu”:

```mermaid
flowchart TD
    A["Chốt cơ sở, kỳ đích và thời điểm chụp"] --> B["Gắn chương trình và chính sách cho từng người"]
    B --> C["Đối chiếu nghĩa vụ còn thiếu và kế hoạch cá nhân"]
    C --> D{"Điều kiện tại hạn đăng ký?"}
    D -->|Đã xác định đủ| E["Nhu cầu đủ điều kiện dự kiến"]
    D -->|Chờ điểm hoặc quyết định| F["Nhóm có điều kiện trong ba kịch bản"]
    D -->|Bị chặn| G["Báo nút thắt và phương án xử lý"]
    E --> H["Loại trùng, phân bổ tự chọn và ghép khóa hợp lệ"]
    F --> H
    H --> I["Kiểm tra sĩ số, lịch và nguồn lực"]
    I --> J["Hồ sơ đề xuất mở lớp, chưa giữ suất"]
    J --> K["Đối soát đăng ký và cập nhật phiên bản dự báo"]
    K -->|Có kết quả hiệu lực mới| C
```

### Bước 1: Xác định tập người học trong phạm vi

Bắt đầu từ danh sách người học thuộc phạm vi đã chốt. Kiểm tra trạng thái tại kỳ đích thay vì chỉ đọc trạng thái hiện tại. Một người đang bảo lưu nhưng có quyết định quay lại hiệu lực trước kỳ đích khác với người chưa có kế hoạch quay lại.

Người sắp tốt nghiệp cần được nhìn riêng để phát hiện học phần “nút thắt”. Tuy nhiên, ưu tiên mở lớp hoặc ưu tiên đăng ký cho nhóm này phải có căn cứ chính sách; không tự tạo quyền ưu tiên từ nhận định của người lập dự báo.

### Bước 2: Tính phần còn thiếu theo chương trình của người học

Đối chiếu từng yêu cầu với kết quả được phép sử dụng trong chương trình đó. Không chỉ tìm điểm đạt theo mã học phần:

- Kiểm tra học phần có được công nhận thay thế cho đúng yêu cầu và đúng khóa hay không.
- Phân bổ tín chỉ tự chọn theo quy tắc, tránh dùng cùng một kết quả để đáp ứng hai nhóm khi chương trình không cho phép.
- Phân biệt hoàn thành nghĩa vụ với nhu cầu học cải thiện được chính sách cho phép.
- Với học phần ngừng mở, xác định học phần thay thế đã được duyệt; nếu chưa có, ghi nhận nút thắt chứ không tự đổi mã.

Kết quả là danh sách nghĩa vụ còn thiếu và nhu cầu bổ sung hợp lệ. Số tín chỉ còn thiếu giúp nhìn mức độ chậm tiến độ, nhưng không thay cho số người cần từng học phần.

### Bước 3: Đặt nghĩa vụ vào kỳ học đích

Lộ trình mẫu là mốc gợi ý. Điều chỉnh theo tiến độ thực tế, kế hoạch cá nhân, học phần chỉ mở một số kỳ, tải học tập và chuỗi tiên quyết. Một người còn thiếu mười học phần không có nghĩa sẽ đăng ký cả mười trong kỳ tới.

Nếu chưa có kế hoạch cá nhân, có thể dùng giả định đã công bố như tỷ lệ tiếp tục theo lộ trình của nhóm tương đồng. Cần phân tách nhóm dùng kế hoạch xác nhận và nhóm dùng ước lượng. Không lấy tỷ lệ của khóa cũ áp thẳng sang khóa mới có chương trình hoặc chính sách khác mà không kiểm tra khả năng so sánh.

### Bước 4: Phân nhóm điều kiện và mức độ chắc chắn

| Nhóm | Cách xử lý |
|---|---|
| Đã đủ điều kiện, còn nghĩa vụ và có kế hoạch học | Đưa vào nhu cầu cơ sở theo giả định tiếp tục học đã chốt |
| Chờ điểm tiên quyết | Dự báo có điều kiện theo thời điểm công bố điểm và thời điểm kiểm tra đăng ký |
| Chưa đạt tiên quyết, không có ngoại lệ hợp lệ | Không tính là nhu cầu có thể đăng ký trong phương án hiện tại; giữ nhu cầu bị chặn để phân tích chuỗi tiến độ |
| Chờ thi lại hoặc phúc khảo | Xác định kết quả nào khiến phải học lại; không mặc định cần lớp mới |
| Chờ công nhận tín chỉ | Tách nhánh được/không được công nhận theo yêu cầu và chương trình áp dụng |
| Bị hạn chế tín chỉ hoặc hạn chế đăng ký | Kiểm tra đúng phiên bản quy tắc và khả năng xử lý trước hạn; không tự coi mọi khoản nợ học phí là cấm đăng ký |
| Chưa xác nhận quay lại học | Tách kịch bản quay lại, không trộn vào nhóm hoạt động đã xác nhận |

Nhóm dự báo có điều kiện có thể làm phát sinh đề xuất chuẩn bị lớp trước khi đủ điều kiện đăng ký. Nếu chính sách chỉ chấp nhận điểm chính thức, dự báo khả năng đạt tiên quyết không được dùng để tự cho phép đăng ký sớm.

### Bước 5: Hợp nhất theo học phần có thể tổ chức chung

Chỉ gộp người học từ các khóa khi lớp dự kiến thật sự đáp ứng yêu cầu của từng chương trình. Cần kiểm tra phiên bản nội dung, tín chỉ, chuẩn đầu ra, hình thức học, campus và quyết định tương đương. Tiên quyết vẫn được đánh giá riêng theo chương trình áp dụng cho mỗi người.

Một học phần có cả buổi lý thuyết và nhóm thực hành không tạo ra hai người có nhu cầu. Nhu cầu gốc vẫn là một người; sức chứa của từng cấu phần tổ chức phải đủ cho người đó theo mô hình đăng ký của cơ sở.

### Bước 6: Lập kịch bản và giữ nguyên các nhóm loại trừ nhau

Có thể biểu diễn nhu cầu kỳ vọng của học phần h trong kỳ t:

```text
D(h,t) = tổng trên những người học duy nhất của q(i,h,t)

q(i,h,t) = khả năng người i thực sự cần và chọn học h trong kỳ t,
           sau khi xét chương trình, kết quả và chính sách áp dụng.
```

q không phải quyền đăng ký và cũng không phải điểm đánh giá người học. Nếu tách q thành khả năng đủ điều kiện và khả năng chọn học, cần dùng xác suất có điều kiện, không nhân hai tỷ lệ như thể chúng luôn độc lập. Các yếu tố như chậm công bố điểm hoặc thay đổi lịch có thể tác động đồng thời tới cả nhóm.

Ở giai đoạn chưa đủ dữ liệu để ước lượng xác suất, ba kịch bản nêu rõ giả định thường dễ kiểm chứng hơn một con số kỳ vọng có nhiều chữ số thập phân. Tổng kỳ vọng có thể lẻ; chỉ chuyển thành số lớp nguyên sau khi phân tích sức chứa và lịch. Không làm tròn từng dòng người học rồi cộng vì sẽ làm sai tổng.

## 6. Sản phẩm mẫu: dự báo nhu cầu học phần Cơ sở dữ liệu

### 6.1. Bối cảnh giả định

Cơ sở Minh An lập kế hoạch cho **HK2 năm học 2026–2027**, chụp dữ liệu ngày **10/01/2027**. Đăng ký dự kiến bắt đầu ngày **25/01/2027**. Các giả định dưới đây chỉ dùng cho bài học:

- Khóa K2024, K2025, K2026 lần lượt áp dụng CT-24, CT-25, CT-26. Chính sách HV-2027.1 được giả định áp dụng cho cả ba nhóm theo điều khoản chuyển tiếp.
- Học phần đích là Cơ sở dữ liệu, 3 tín chỉ, mã CSDL-3. Quyết định tương đương EQ-2027.1 cho phép lớp đích đáp ứng yêu cầu tương ứng của cả ba chương trình. Không suy ra điều này chỉ từ tên học phần.
- Theo HV-2027.1 trong ví dụ, phải đạt học phần tiên quyết bằng kết quả chính thức trước lúc đăng ký. Không có cơ chế đăng ký có điều kiện cho nhóm này.
- Kết quả chờ điểm, thi lại, phúc khảo và công nhận tín chỉ trong bảng dự kiến được quyết định trước ngày 25/01. Nếu thời điểm này thay đổi, phải chạy lại dự báo.
- Người trong các dòng được tính nhu cầu đều đã có kế hoạch học CSDL-3 trong kỳ nếu còn nghĩa vụ và đủ điều kiện; không có hạn chế tải tín chỉ hoặc hạn chế học phí chưa xử lý. Các nhóm trong cùng khóa loại trừ nhau.
- Chỉ người đang hoạt động hoặc đã xác nhận quay lại được đưa vào phương án cơ sở. Hai người bảo lưu nêu bên dưới chưa có kế hoạch quay lại nên được theo dõi riêng.

### 6.2. Phân rã số lượng

| Khóa/chương trình | Nhóm tại thời điểm chụp | Quy mô | Nhu cầu thấp | Nhu cầu cơ sở | Nhu cầu cao |
|---|---|---:|---:|---:|---:|
| K2026 / CT-26 | Đã đạt tiên quyết, chưa hoàn thành CSDL-3 | 85 | 85 | 85 | 85 |
| K2026 / CT-26 | Đã đạt tiên quyết nhưng đã được công nhận CSDL-3 | 5 | 0 | 0 | 0 |
| K2026 / CT-26 | Chờ kết quả tiên quyết | 20 | 0 | 16 | 20 |
| K2026 / CT-26 | Đã xác nhận không đạt tiên quyết, không có nhánh xử lý trước đăng ký | 10 | 0 | 0 | 0 |
| K2025 / CT-25 | Phải học lại CSDL-3 theo kết quả có hiệu lực; đã đủ điều kiện học lại | 12 | 12 | 12 | 12 |
| K2025 / CT-25 | Chờ thi lại CSDL-3; chỉ cần lớp nếu thi lại không đạt | 4 | 0 | 2 | 4 |
| K2025 / CT-25 | Chờ phúc khảo CSDL-3; chỉ cần lớp nếu kết quả vẫn không đạt | 2 | 0 | 1 | 2 |
| K2024 / CT-24 | Đang hoạt động, còn CSDL-3 để hoàn thành chương trình | 3 | 3 | 3 | 3 |
| K2024 / CT-24 | Đang hoạt động, chờ công nhận tín chỉ đáp ứng CSDL-3 | 2 | 0 | 1 | 2 |
| K2024 / CT-24 | Bảo lưu, còn CSDL-3 nhưng chưa xác nhận quay lại kỳ đích | 2 | 0 | 0 | 0 |
| **Tổng** | **145 người trong tập theo dõi** | **145** | **100** | **120** | **128** |

Kiểm tra lại: K2026 có 120 người, K2025 có 18 người, K2024 có 7 người. Ba khóa không trùng người. Trong kịch bản cơ sở, giả định 16/20 người đạt tiên quyết, 2/4 người thi lại vẫn không đạt, 1/2 người phúc khảo vẫn không đạt và 1/2 đề nghị công nhận tín chỉ không được chấp thuận. Vì vậy:

```text
K2026: 85 + 16 = 101
K2025: 12 + 2 + 1 = 15
K2024: 3 + 1 = 4
Tổng cơ sở: 101 + 15 + 4 = 120 người
Tổng thấp: 85 + 12 + 3 = 100 người
Tổng cao: 85 + 20 + 12 + 4 + 2 + 3 + 2 = 128 người
```

Các tỷ lệ trên là giả định để tính ví dụ, không phải số liệu thống kê hay tỷ lệ chuẩn. “Thấp” và “cao” chỉ là kịch bản của tập và giả định đang xét, không phải khoảng tin cậy và cũng không phải mức tối thiểu/tối đa bảo đảm trong thực tế. Hai người bảo lưu hoặc thay đổi lựa chọn học có thể khiến kết quả ra ngoài khoảng này.

**Nhu cầu bị chặn cần báo riêng:** 10 người K2026 chưa đạt tiên quyết có thể cần lớp của học phần tiên quyết và đối mặt chậm chuỗi học tập. Không cộng họ vào CSDL-3 kỳ này, nhưng cũng không xóa vấn đề tiến độ của họ khỏi kế hoạch đào tạo.

### 6.3. Chuyển thành phương án mở lớp

Giả sử HV-2027.1 quy định trong ví dụ mỗi lớp có từ 20 đến 40 người khi vận hành bình thường; giới hạn phòng, thiết bị và giảng viên đều cho phép tối đa 40 người/lớp. Chưa có quyết định ngoại lệ sĩ số tối thiểu.

| Kịch bản | Nhu cầu | Phương án sức chứa sơ bộ | Điều kiện cần xác minh |
|---|---:|---|---|
| Thấp | 100 | 3 lớp × 40 = 120 suất | Phân bổ được tối thiểu 20 người vào từng lớp và lịch phù hợp |
| Cơ sở | 120 | 3 lớp × 40 = 120 suất | Không còn dự phòng; mọi người phải có một tổ hợp lịch khả thi |
| Cao | 128 | 3 lớp × 40 và 1 lớp × 20 = 140 suất, nếu được duyệt và có nguồn lực | Phải phân bổ lại nhu cầu, không chỉ đưa 8 người dư vào lớp thứ tư |

Với kịch bản cao, một phân bổ số lượng là 40, 40, 28, 20 người. Phân bổ này đạt giới hạn sĩ số giả định nhưng chưa chứng minh được tính khả thi về lịch hoặc nguồn lực. Nếu chỉ có một giảng viên rảnh cùng một khung giờ hoặc người học bị chia thành các nhóm lịch không tương thích, phép tính chia sức chứa không đủ để quyết định mở lớp.

Có thể lập đề xuất chuẩn bị lớp thứ tư dưới dạng phương án dự phòng, kèm hạn phê duyệt và người có thẩm quyền. Khi xét kích hoạt, phải căn cứ nhu cầu hợp lệ chưa được phục vụ, khả năng chuyển giữa các lớp, lịch, sĩ số tối thiểu và nguồn lực. Tự động mở lớp chỉ vì có 8 dòng chờ có thể tạo ra một lớp không đủ điều kiện hoạt động.

### 6.4. Phiếu dự báo đầu-cuối và điều kiện nghiệm thu

Đầu ra dưới đây là **hồ sơ đề xuất**, chưa phải quyết định mở lớp. Để hoàn chỉnh sản phẩm minh họa, giả định Phòng Đào tạo của Minh An được giao chốt dữ liệu ngày 20/01/2027, trình người có thẩm quyền mở lớp trước ngày 23/01/2027; hai mốc này không thay đổi ảnh chụp v1 ngày 10/01/2027.

| Trường của phiếu | Giá trị bàn giao |
|---|---|
| Mã và phạm vi | FORECAST-MA-HK2-2026-2027-v1; Cơ sở Minh An, HK2 2026–2027; CSDL-3 |
| Căn cứ học thuật | K2024/CT-24, K2025/CT-25, K2026/CT-26; HV-2027.1 và EQ-2027.1 theo phạm vi giả định ở mục 6.1 |
| Tổng nguồn | 145 người duy nhất: K2026 = 120, K2025 = 18, K2024 = 7; không cộng số lần thi/đăng ký |
| Cấu trúc đối soát | 100 nhu cầu chắc theo giả định; 28 người chờ kết quả; 5 người đã được công nhận; 10 người bị chặn tiên quyết; 2 người bảo lưu chưa xác nhận quay lại; tổng 145 |
| Kết quả | Thấp 100, cơ sở 120, cao 128; nhóm chờ đóng góp lần lượt 0, 20, 28 người |
| Đề xuất số lớp | Chuẩn bị 3 lớp có sức chứa 40/lớp cho phương án cơ sở; chưa đủ căn cứ công bố lịch hoặc cam kết chỗ |
| Dự phòng | Chuẩn bị khả năng lớp thứ tư sức chứa 20; chỉ trình kích hoạt nếu nhu cầu hợp lệ, phân bổ tối thiểu và nguồn lực đều được kiểm chứng; phân bổ cao minh họa 40/40/28/20 |
| Rủi ro chưa đóng | Chưa có lịch để kết luận mọi người học được; chờ điểm tiên quyết, thi lại, phúc khảo, công nhận tín chỉ; 10 người bị chặn cần kế hoạch học phần tiên quyết |
| Trách nhiệm và hạn | Phòng Đào tạo đối soát kết quả chính thức ngày 20/01; bộ phận xếp lịch kiểm chứng khả năng phục vụ; trình người có thẩm quyền trước 23/01; kiểm tra quyền đăng ký lại tại 25/01 |
| Kiểm soát cập nhật | Tạo v2 khi có kết quả hiệu lực mới; lưu chênh lệch theo nhóm nguyên nhân, không sửa đè v1; báo cáo chia sẻ chỉ dùng tổng theo nhóm |

Các điều kiện chấp nhận cho hồ sơ và lần cập nhật:

| Mã | Given — dữ kiện | When — sự kiện | Then — kết quả kiểm chứng |
|---|---|---|---|
| AC-01 | Tập nguồn và giả định cơ sở đúng như mục 6.2 | Tổng hợp theo khóa rồi toàn phạm vi | K2026 = 101, K2025 = 15, K2024 = 4, tổng 120; tách 10 người bị chặn khỏi tổng đủ điều kiện dự kiến |
| AC-02 | Cả 20 người chờ tiên quyết chưa có điểm chính thức đến hạn đăng ký | Chạy phiên bản mới theo HV-2027.1 | Không xác nhận quyền đăng ký cho nhóm 20; nếu các nhóm khác giữ nguyên kết quả cơ sở thì nhu cầu đủ điều kiện dự kiến còn 104; giữ nhánh chờ 20 và tác động tiến độ riêng |
| AC-03 | Trong 2 hồ sơ chờ công nhận của K2024, cả 2 được chấp thuận cho đúng yêu cầu CSDL-3 | Quyết định có hiệu lực trước đăng ký | Nhóm này đóng góp 0 thay vì 1 của cơ sở; nếu nhóm khác giữ nguyên thì tổng cơ sở cập nhật là 119, lưu nguyên nhân giảm 1 |
| AC-04 | Nhu cầu hợp lệ chốt là 128 và 3 lớp chỉ đủ 120 suất | Xét kích hoạt lớp dự phòng | Báo thiếu sức chứa 8 nhưng không mở lớp chỉ có 8 người; chỉ trình phương án 4 lớp khi phân bổ ít nhất 20/lớp, lịch và nguồn lực đều đạt hoặc có ngoại lệ được phê duyệt |
| AC-05 | Hai người cùng yêu cầu suất cuối của một lớp; mỗi người chỉ cần một lớp CSDL-3 | Hệ thống trả một xác nhận và một dòng chờ | Ghi một người đã phục vụ và một người chưa phục vụ, tổng nhu cầu duy nhất không đổi; nhiều dòng chờ của cùng người không tăng nhu cầu |

AC-02 và AC-03 là **hai nhánh kiểm thử độc lập** từ v1, không cộng trừ nối tiếp. Số 104 chỉ nói về nhóm đủ điều kiện dự kiến theo giả định còn lại, không chứng minh đủ lịch hoặc suất thực tế. Khi có điểm muộn, đơn vị có thẩm quyền phải quyết định phương án xử lý theo chính sách; dự báo không tự gia hạn đăng ký.

### 6.5. Vì sao thiết kế như vậy?

1. **Một dòng nghĩa vụ trước nhiều dòng giao dịch:** tổng nguồn 145 và các nhóm loại trừ nhau giúp truy ra chỗ đếm trùng. Lịch sử thi lại, đăng ký hủy và danh sách chờ vẫn được giữ làm bằng chứng nhưng không trở thành người học mới.
2. **Ba kịch bản gắn trạng thái quyết định:** 28 người chờ không bị coi đồng loạt là đủ điều kiện hay bị xóa khỏi kế hoạch. Vì chưa có xác suất đã kiểm định, việc công bố rõ 20 người đóng góp trong cơ sở đáng tin cậy hơn một tỷ lệ không rõ nguồn.
3. **Sức chứa và lịch là kiểm tra tiếp theo:** 120 nhu cầu không tự chứng minh 3 lớp phục vụ được 120 người. Phiếu giữ trạng thái “chưa kiểm chứng lịch” để người quyết định không đọc nhầm đề xuất sức chứa thành cam kết phục vụ.
4. **Phiên bản và trách nhiệm có hạn:** v1 giải thích căn cứ chuẩn bị lớp dự phòng; v2 thể hiện điều gì thay đổi. Mốc chốt và người xử lý giúp ngăn việc tiếp tục dùng điểm chờ sau khi cửa sổ đăng ký đã mở.

## 7. Tự chọn, học thay thế và nhu cầu chia sẻ giữa các khóa

### 7.1. Không cộng mọi nguyện vọng thay thế

Giả sử 60 người cần đúng một học phần tự chọn 3 tín chỉ trong nhóm G. Khảo sát cho phép mỗi người đánh dấu tối đa hai học phần quan tâm; kết quả có 45 lượt chọn A và 35 lượt chọn B. Tổng 80 là lượt bày tỏ quan tâm, không phải 80 nhu cầu học độc lập.

Nếu đã xác nhận lựa chọn ưu tiên là 35 người chọn A và 25 người chọn B, nhu cầu cơ sở có thể phân bổ 35/25, tổng vẫn là 60. Các lựa chọn thứ hai dùng cho kịch bản chuyển hướng nếu A hoặc B không mở, không được cộng thêm vào tổng. Nếu người học được phép học cả hai và thật sự có kế hoạch học cả hai, đó là một trường hợp khác cần dữ liệu riêng.

### 7.2. Ghép khóa phải có bằng chứng tương đương

Người K2024 có thể còn thiếu học phần theo CT-24 đã ngừng mở. Muốn đưa họ vào lớp thuộc CT-26 cần quyết định thay thế chỉ rõ yêu cầu nào được đáp ứng và điều kiện bổ sung nếu có. Nếu học phần cũ 4 tín chỉ còn học phần mới 3 tín chỉ, không được tự coi phần chênh lệch đã hoàn thành.

Khi chưa có quyết định hợp lệ, báo cáo phải giữ một dòng “nhu cầu chưa có phương án đáp ứng” theo chương trình cũ. Dồn vào lớp mới để làm đẹp số lượng có thể khiến người học hoàn tất lớp nhưng vẫn thiếu điều kiện xét tốt nghiệp.

## 8. Từ dự báo tới đăng ký: lịch, suất cuối và danh sách chờ

### 8.1. Trùng lịch làm thay đổi nhu cầu có thể phục vụ

Nếu 30 người đều cần cả A và B trong kỳ nhưng hai lớp duy nhất trùng lịch, dự báo học thuật vẫn ghi nhận 30 nhu cầu cho mỗi học phần. Phương án tổ chức hiện tại không phục vụ được đồng thời 60 lượt học đó. Cần đổi lịch, thêm lựa chọn lớp hoặc điều chỉnh kế hoạch cá nhân theo chính sách; không âm thầm xóa 30 nhu cầu khỏi một học phần.

Nên tách các chỉ tiêu: nhu cầu học thuật, nhu cầu đủ điều kiện đăng ký, nhu cầu có tổ hợp lịch khả thi, số đã đăng ký và số còn chưa được phục vụ. Việc không đăng ký được có thể là thiếu lịch phù hợp thay vì thiếu mong muốn học.

### 8.2. Tranh suất cuối không tạo thêm sức chứa

Khi một lớp chỉ còn một suất và hai người cùng đăng ký, kết quả phân bổ suất phải do quy trình đăng ký kiểm soát nhất quán: không xác nhận hai suất từ cùng một suất còn lại. Một người được xác nhận; người còn lại nhận trạng thái hết chỗ hoặc vào danh sách chờ theo chính sách áp dụng.

Dự báo chỉ quan sát kết quả có hiệu lực để cập nhật “đã phục vụ/chưa phục vụ”. Nó không được dùng số suất tại thời điểm chụp cũ để hứa chắc chỗ. Nếu cơ sở có thứ tự ưu tiên, thời hạn thanh toán hoặc cơ chế tự động chuyển từ danh sách chờ, từng điều kiện phải gắn với phiên bản chính sách và trạng thái thật.

### 8.3. Danh sách chờ phải loại trùng và kiểm tra khả năng nhận chỗ

Một người có thể chờ nhiều lớp thay thế của CSDL-3 nhưng chỉ cần học một lớp. Khi tính nhu cầu chưa được phục vụ, người đó được tính một lần cho CSDL-3 trong kỳ. Nếu đã đăng ký được một lớp đáp ứng nhu cầu, các dòng chờ thay thế không phải nhu cầu học mới, dù người đó còn muốn đổi lịch.

Khi có người hủy, suất trở lại khả dụng theo quy trình và chính sách, không phải ngay khi xuất hiện ý định hủy. Cần phân biệt lời mời nhận suất với đăng ký đã xác nhận; đồng thời kiểm tra điều kiện học, trùng lịch và thời hạn phản hồi. Không cộng “đã đăng ký + mọi dòng chờ” để suy ra nhu cầu thật.

## 9. Cập nhật theo sự kiện mà không làm mất lịch sử dự báo

Các mốc làm thay đổi nhu cầu gồm: công bố điểm chính thức, kết quả thi lại, quyết định phúc khảo, công nhận tín chỉ, thay đổi trạng thái học vụ, điều chỉnh chương trình, thay đổi lịch lớp và hủy/đổi đăng ký. Kết quả phúc khảo có thể làm tăng hoặc giảm nhu cầu; phải đọc quyết định thực tế, không mặc định luôn giúp người học đạt.

Mỗi lần cập nhật cần lưu thời điểm dữ liệu, phiên bản đầu vào và lý do chênh lệch. Ví dụ:

```text
FORECAST-MA-HK2-2026-2027-v1 / chụp ngày 10/01/2027
  CSDL-3: thấp 100, cơ sở 120, cao 128
  Điều kiện chờ: điểm tiên quyết, thi lại, phúc khảo, công nhận tín chỉ

v2 sau khi có một phần quyết định
  Giữ nguyên dữ liệu v1 để giải thích vì sao đã chuẩn bị lớp dự phòng
  Tính lại nhu cầu từ trạng thái hiệu lực mới
  Ghi chênh lệch theo nguyên nhân, không chỉ thay một ô tổng
```

Không dùng kết quả xuất hiện sau thời điểm chụp để đánh giá như thể nó đã được biết ở v1. Sau khi đăng ký kết thúc, có thể so sánh dự báo với số người đăng ký hợp lệ và số chưa được phục vụ. Sau giai đoạn điều chỉnh/hủy, cần một mốc đối soát khác. Phải nêu rõ đang so với mốc nào, nếu không sẽ trộn sai số dự báo với thay đổi nghiệp vụ về sau.

## 10. Hồ sơ bàn giao cho người quyết định mở lớp

Một báo cáo đủ để quyết định cần có:

1. **Phạm vi và phiên bản:** cơ sở, kỳ học, thời điểm chụp, chương trình và chính sách áp dụng.
2. **Nhu cầu theo khóa:** số người duy nhất, nhóm bắt buộc/tự chọn/học lại, nhóm có nguy cơ chậm tốt nghiệp và căn cứ xác định.
3. **Ba kịch bản có giải thích:** thấp, cơ sở, cao; số đang chờ kết quả và giả định cho từng nhánh.
4. **Nhu cầu bị chặn:** tiên quyết chưa đạt, thiếu quyết định thay thế, hạn chế học vụ, lịch không khả thi hoặc trạng thái chưa xác định.
5. **Phương án lớp:** lớp dự kiến, sức chứa từng cấu phần, lịch, nguồn lực, nhóm có thể học chung và điều kiện phê duyệt.
6. **Tác động nếu không mở:** số người thiếu lựa chọn, yêu cầu chương trình bị chậm và các học phần sau có thể bị ảnh hưởng.
7. **Điều kiện cập nhật:** sự kiện cần chờ, người phụ trách xác minh, hạn quyết định và phương án dự phòng.

Báo cáo tổng hợp không nhất thiết phải công khai danh tính người học. Danh sách chi tiết dùng để kiểm tra ngoại lệ nên chỉ cung cấp cho bộ phận có nhiệm vụ, với lý do học vụ cần thiết; không đưa toàn bộ hồ sơ điểm, học phí hay nội dung phúc khảo vào bảng chia sẻ rộng.

## Lỗi thường gặp và cách sửa

| Sai lệch | Hậu quả | Cách phòng tránh trong nghiệp vụ |
|---|---|---|
| Lấy sĩ số khóa làm nhu cầu của mọi học phần | Mở thừa hoặc bỏ sót người học chậm/học lại vì bỏ qua tiến độ cá nhân | Tính phần còn thiếu trên chương trình áp dụng từng người. Sai: K2026 có 120 nên cần 120 suất CSDL-3 → Đúng: cơ sở là 101 theo bảng phân rã, 10 người bị chặn báo riêng |
| Dùng kết quả chưa chính thức như điểm đã chốt | Hứa quyền đăng ký chưa tồn tại vì bỏ qua thời điểm hiệu lực | Lưu mức độ chính thức và điều kiện trước hạn đăng ký. Sai: dự đoán 16 người đạt thì cho 16 người đăng ký → Đúng: chỉ dùng 16 trong kịch bản, khi đăng ký kiểm tra kết quả chính thức từng người |
| Đếm số lần thi hoặc số dòng đăng ký | Nhân đôi người cần học do đếm giao dịch thay vì nghĩa vụ | Tách lần thi, lần đăng ký và nhu cầu duy nhất. Sai: 1 người có 2 lần thi = 2 suất lớp → Đúng: kiểm tra nghĩa vụ còn thiếu và hành động học lại/thi lại, tối đa 1 nhu cầu học phần đích trong kỳ đang xét |
| Trừ mọi đề nghị công nhận tín chỉ | Thiếu lớp nếu đề nghị bị từ chối vì lẫn hồ sơ chờ với quyết định | Chỉ trừ chắc chắn khi có quyết định hiệu lực; hồ sơ chờ vào kịch bản. Sai: loại cả 2 hồ sơ K2024 khỏi cơ sở → Đúng: cơ sở vẫn tính 1 theo giả định, cập nhật khi có quyết định |
| Gộp lớp theo tên học phần | Người học xong nhưng chưa đáp ứng chương trình vì chưa có căn cứ thay thế | Kiểm tra phiên bản và quyết định tương đương từng khóa. Sai: cùng tên là gộp CT-24/CT-26 → Đúng: xác minh EQ-2027.1 đáp ứng đúng yêu cầu, tín chỉ và điều kiện; thiếu căn cứ thì ghi nút thắt |
| Cộng tất cả nguyện vọng tự chọn/dòng chờ | Thổi phồng nhu cầu vì nhiều lựa chọn thay thế của cùng người | Phân bổ và loại trùng theo người, yêu cầu, kỳ. Sai: 45 lượt chọn A + 35 lượt B = 80 người → Đúng: nhóm cần một tự chọn chỉ có 60 người; phân bổ cơ sở 35/25 khi đã xác nhận |
| Chia tổng cho sĩ số rồi làm tròn là xong | Có suất trên giấy nhưng không có lịch phù hợp hoặc lớp dưới sĩ số tối thiểu | Kiểm tra tối thiểu/tối đa, thực hành, lịch và nguồn lực. Sai: 128 người thành 40/40/40/8 → Đúng: thử 40/40/28/20 rồi kiểm chứng lịch, chưa mặc định mở lớp |
| Chỉ đo số đã đăng ký | Coi thiếu chỗ hoặc trùng lịch là không có nhu cầu do bỏ qua người bị từ chối | Theo dõi nhu cầu hợp lệ chưa phục vụ và nguyên nhân. Sai: hai người tranh suất cuối, chỉ đếm người thành công → Đúng: ghi một đã phục vụ, một chưa phục vụ theo chính sách, tổng nhu cầu vẫn là hai |
| Sửa số tổng mà không giữ phiên bản | Không giải thích được quyết định mở/hủy lớp vì mất giả định ban đầu | Lưu ảnh chụp, giả định và chênh lệch theo sự kiện. Sai: ghi đè 120 thành 119 → Đúng: giữ v1 = 120, tạo v2 = 119 và ghi quyết định công nhận làm giảm 1 so với giả định cơ sở |

## Bài thực hành

Các bài sau là các tập giả định độc lập tại Minh An theo HV-2027.1; không cộng với tập 145 người ở sản phẩm mẫu. Trong mỗi bài, chương trình ghi rõ đã được xác minh; ngoài các điều kiện nêu trong đề, không có hạn chế đăng ký khác.

### Bài 1 — Đếm nghĩa vụ, không đếm lịch sử giao dịch

Kỳ đích T1, học phần P theo CT-A; cả 6 người đều đang hoạt động và có kế hoạch học P nếu còn nghĩa vụ. Theo chính sách, chỉ người còn thiếu P, đạt tiên quyết chính thức mới vào nhu cầu chắc; thi lại không bắt buộc học lại, công nhận có hiệu lực đáp ứng trọn yêu cầu P.

| Người | Dữ kiện ở thời điểm chụp |
|---|---|
| A | Còn thiếu P, đạt tiên quyết; có một đăng ký P kỳ cũ đã hủy |
| B | Đã có quyết định công nhận P hiệu lực cho CT-A |
| C | Không đạt P, đủ điều kiện học lại; có hai lần thi thuộc lần học cũ |
| D | Còn thiếu P nhưng chưa đạt tiên quyết; không thể xử lý trước đăng ký |
| E | Chờ thi lại P trước đăng ký; đủ điều kiện học lại nếu thi lại không đạt |
| F | Còn thiếu P, đủ tiên quyết; gửi hai phiếu khảo sát giống nhau |

**Đầu ra:** bảng xử lý A–F gồm nhu cầu chắc/chờ/bị chặn/không còn nghĩa vụ và lý do; số nhu cầu chắc, thấp, cao. Với kịch bản thấp cho E thi đạt, cao cho E thi không đạt; không cần ước lượng cơ sở khi thiếu giả định cho E.

### Bài 2 — Cập nhật sau điểm và quyết định công nhận

Kỳ T2 cho học phần Q theo CT-B có các nhóm loại trừ nhau: 30 người chắc cần học, 10 chờ điểm tiên quyết, 4 chờ phúc khảo Q và 6 chờ công nhận Q. Mọi người đều hoạt động, có kế hoạch học nếu còn nghĩa vụ và đủ điều kiện. V1 cơ sở giả định 8/10 đạt tiên quyết, 2/4 phúc khảo vẫn không đạt và 3/6 công nhận bị từ chối. Kết quả chính thức trước đăng ký cho biết 6/10 đạt tiên quyết, 1/4 phúc khảo vẫn không đạt, 2/6 công nhận bị từ chối. Nhóm phúc khảo và nhóm bị từ chối công nhận đều đủ điều kiện học Q.

**Đầu ra:** tổng cơ sở v1, nhu cầu đủ điều kiện v2, bảng chênh lệch từng nguyên nhân; số bị chặn tiên quyết và cách lưu v1/v2. Không suy ra số lớp vì đề chưa có lịch và giới hạn sức chứa.

### Bài 3 — Dòng chờ và tranh suất cuối

Kỳ T3, học phần R theo CT-C, danh sách nhu cầu gốc là 10 người U01–U10, tất cả đã đủ điều kiện và chỉ cần một lớp R. U01–U08 đã được xác nhận vào các lớp R. U09 chờ R-01 và R-02; U10 chờ R-02. Một suất vừa được giải phóng chính thức ở R-02, hai người U09/U10 cùng yêu cầu. Chính sách của bài yêu cầu xử lý nhất quán, ưu tiên theo thời điểm yêu cầu hợp lệ; kết quả có hiệu lực cho biết U09 được xác nhận trước, U10 tiếp tục chờ. Không có chỗ trống khác. Sau xác nhận, U09 vẫn còn một dòng chờ R-01 để đổi lịch.

**Đầu ra:** số nhu cầu duy nhất, số đã/chưa phục vụ trước và sau phân bổ; giải thích vì sao dòng chờ đổi lịch của U09 không tạo nhu cầu mới và nêu điều phải kiểm tra lại khi mời U10 nhận suất tương lai. Không được xác nhận hai người vào một suất.

### Bài 4 — Thiết kế phương án mở lớp có ràng buộc lịch

Kỳ T4 có 68 người đủ điều kiện, chắc cần học S: 48 người CT-D và 20 người CT-E. Quyết định EQ-S cho phép cùng lớp S đáp ứng cả hai chương trình. HV-2027.1 trong bài quy định mỗi lớp tối thiểu 20, tối đa 40, chưa có ngoại lệ. Đơn vị có nguồn lực mở tối đa hai lớp. Cả 20 người CT-E không thể học thứ Hai do lớp bắt buộc trùng giờ; cả 48 người CT-D có thể học thứ Hai hoặc thứ Tư. Hai phương án khả dụng: PA1 mở cả hai lớp thứ Hai ở hai phòng riêng; PA2 mở một lớp thứ Hai và một lớp thứ Tư, có đủ giảng viên/phòng và không có trùng lịch nào khác. Trước kỳ mở, có rủi ro 10 trong 20 người CT-E rút kế hoạch; đây là nhánh dự phòng độc lập, CT-D vẫn giữ 48 người.

**Đầu ra:** chọn phương án phục vụ được 68 người, phân bổ sĩ số cụ thể; đánh giá nhánh chỉ còn 58 người; viết hai điều kiện Given–When–Then cho sĩ số/lịch và kết luận có được coi tổng sức chứa 80 là đủ bằng chứng hay không.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.**

| Người | Kết luận | Giải thích |
|---|---|---|
| A | Chắc: 1 | Đăng ký kỳ cũ đã hủy không đáp ứng nghĩa vụ, cũng không tạo thêm người |
| B | Không còn nghĩa vụ: 0 | Quyết định công nhận đã hiệu lực đúng CT-A |
| C | Chắc: 1 | Cần học lại; hai lần thi cũ không phải hai suất học mới |
| D | Bị chặn: 0 trong nhu cầu đủ điều kiện | Chưa đạt tiên quyết và không có nhánh xử lý trước hạn; vẫn báo nút thắt |
| E | Chờ: 0 hoặc 1 | Nếu thi lại đạt thì không cần lớp; nếu không đạt thì cần học lại |
| F | Chắc: 1 | Hợp nhất hai phiếu theo người–P–T1, giữ cả nguồn nếu cần truy vết |

Nhu cầu chắc = 3, thấp = 3, cao = 4; chưa đặt cơ sở cho E vì thiếu căn cứ chọn nhánh. Đối soát 3 chắc + 1 chờ + 1 bị chặn + 1 đã hoàn thành = 6 người.

**Bài 2.** V1 = 30 + 8 + 2 + 3 = **43**; v2 = 30 + 6 + 1 + 2 = **39**. Chênh lệch tiên quyết −2, phúc khảo −1, công nhận −1, cộng −4. Bốn người chưa đạt tiên quyết được ghi riêng là bị chặn; không có nghĩa họ đã hoàn thành Q. Lưu v1 cùng thời điểm chụp và giả định, v2 cùng thời điểm quyết định có hiệu lực và mã nguồn; không ghi đè 43 thành 39 vì sẽ mất căn cứ quyết định ban đầu. V2 cũng chưa phải số đăng ký thành công.

**Bài 3.** Trước phân bổ: nhu cầu 10, đã phục vụ 8, chưa phục vụ 2 dù có 3 dòng chờ. Sau phân bổ: nhu cầu 10, đã phục vụ 9, chưa phục vụ 1 là U10. U09 đã có lớp đáp ứng R, dòng R-01 chỉ là nguyện vọng đổi lịch. Khi có suất tương lai, kiểm tra điều kiện hiệu lực, lịch toàn bộ của U10, thứ tự ưu tiên và thời hạn nhận chỗ theo chính sách áp dụng lúc đó; một lời mời chưa phải xác nhận. Giữ dấu vết phân bổ suất để giải thích vì sao không xác nhận đồng thời hai người.

**Bài 4.** Chọn PA2: thứ Hai 40 người CT-D, thứ Tư 8 người CT-D + 20 người CT-E = 28; hai lớp đều trong [20, 40]. PA1 không phục vụ được CT-E dù tổng sức chứa vẫn 80. Trong nhánh dự phòng 58 người, có thể phân bổ thứ Hai 38 người CT-D và thứ Tư 10 người CT-D + 10 người CT-E = 20; phải xác nhận việc chuyển 10 người CT-D sang thứ Tư, không giữ 40/18 rồi coi 18 tự động hợp lệ.

- Given 68 người và EQ-S còn hiệu lực, When duyệt PA2 với phân bổ 40/28 và lịch đã kiểm chứng, Then cả hai nhóm có lớp đáp ứng chương trình, mỗi lớp đạt tối thiểu/tối đa.
- Given chỉ còn 58 người, When 10 người CT-D xác nhận học thứ Tư, Then phương án 38/20 đạt sĩ số và lịch; nếu không phân bổ đủ 20 thì trình điều chỉnh/ngoại lệ theo thẩm quyền, chưa coi lớp đủ điều kiện vận hành.

Vì sức chứa chỉ là một ràng buộc, 80 suất không chứng minh khả năng phục vụ nếu chưa xét lịch, điều kiện ghép chương trình và phân bổ tối thiểu.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cùng khóa tuyển sinh vẫn phải xác minh chương trình áp dụng ở cấp người học?
2. Một lần thi lại có luôn tạo nhu cầu một lớp học phần mới không? Cần đọc dữ kiện nào trước khi kết luận?
3. Vì sao dự báo 120 người không đồng nghĩa 120 quyền đăng ký hoặc 120 suất đã giữ?
4. Điểm tiên quyết công bố sau thời điểm chụp nhưng trước đăng ký nên xuất hiện trong phiên bản nào, và có được sửa ngược giả định v1 không?
5. Khi hai học phần tự chọn thay thế nhau đều có nhiều lượt quan tâm, đơn vị đếm nào giúp tránh phóng đại tổng nhu cầu?
6. Nếu số đăng ký thực tế thấp hơn dự báo, vì sao chưa thể kết luận dự báo đã đánh giá quá cao ý định học?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Cùng khóa có thể khác chuyên ngành, chuyển ngành hoặc thuộc điều khoản chuyển tiếp riêng. Xác minh quan hệ người–chương trình–hiệu lực giúp áp dụng đúng nghĩa vụ và tiên quyết thay vì áp chương trình mới nhất cho mọi người.
2. Không. Cần đọc kết quả có hiệu lực, loại lần thi, điều kiện thi lại/học lại và chính sách cơ sở; có cơ chế chỉ thi lại mà không học lại. Chỉ phát sinh nhu cầu lớp khi hành động cần thiết thực sự là học theo một lần tổ chức giảng dạy mới.
3. Dự báo còn dựa trên lựa chọn và kết quả chờ; quyền đăng ký cần kiểm tra học vụ tại thời điểm thực hiện, còn suất cần giao dịch xác nhận hợp lệ. Ngay cả người đủ điều kiện cũng có thể chưa có lịch phù hợp hoặc hết chỗ.
4. Lưu vào phiên bản cập nhật sau khi nhận kết quả, kèm thời điểm hiệu lực và lý do chênh lệch. Không sửa ngược v1 như thể đã biết kết quả, vì v1 là bằng chứng về thông tin dùng khi lập kế hoạch ban đầu.
5. Bắt đầu bằng người–nhóm yêu cầu–kỳ, sau đó phân bổ vào học phần ưu tiên; thay thế nhu cầu gốc khi chốt lựa chọn. Nhiều lượt quan tâm không đồng nghĩa người học cần hoàn thành mọi học phần thay thế.
6. Người học có thể thiếu suất, trùng lịch, đang chờ quyết định hoặc hủy theo chính sách; số đăng ký chỉ đo nhu cầu được phục vụ tại một mốc. Cần đối soát nhu cầu hợp lệ chưa phục vụ và nguyên nhân, cùng mốc điều chỉnh/hủy, trước khi đánh giá sai số dự báo.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Gắn từng người với chương trình và chính sách có hiệu lực, gồm căn cứ chuyển tiếp; không mặc định cùng khóa là cùng mọi quy tắc.
- [ ] Đối chiếu nghĩa vụ còn thiếu với công nhận tín chỉ, tương đương, học cải thiện và phân bổ tự chọn theo đúng chương trình.
- [ ] Đếm người–yêu cầu/học phần–kỳ duy nhất; lần đăng ký, lớp học phần và lần thi không bị cộng thành người mới.
- [ ] Tách các nhóm chờ kết quả, ghi giả định thấp/cơ sở/cao và mốc quyết định; đối soát các nhóm không chồng lấn.
- [ ] Báo riêng người bị chặn tiên quyết, chưa có phương án thay thế hoặc chưa có lịch khả thi, kèm tác động tiến độ.
- [ ] Đối soát tổng người duy nhất với từng khóa và nguồn; giải thích được phần đưa vào và loại ra của mọi kịch bản.
- [ ] Loại trùng tự chọn, đổi lớp và danh sách chờ; tách người chưa được phục vụ khỏi người đã có lớp nhưng muốn đổi lịch.
- [ ] Kiểm chứng sĩ số tối thiểu/tối đa, từng cấu phần thực hành, phòng, giảng viên và lịch của phương án, ghi rõ phần chưa xác minh.
- [ ] Phân biệt đề xuất dự báo với phê duyệt mở lớp, quyền đăng ký và suất đã xác nhận; tranh suất cuối không làm tăng sức chứa.
- [ ] Lưu ảnh chụp, phiên bản giả định, chênh lệch theo sự kiện, người phụ trách và hạn cập nhật; không dùng thông tin tương lai để sửa ngược v1.
- [ ] Chỉ chia sẻ tổng hợp theo quyền nhiệm vụ; danh sách kiểm tra ngoại lệ không làm lộ hồ sơ điểm, học phí hoặc phúc khảo ngoài phạm vi cần thiết.

**Điểm cốt lõi:** dự báo nhu cầu mở lớp bắt đầu từ nghĩa vụ học tập còn lại của từng người trên đúng chương trình của họ, rồi mới tổng hợp theo khóa và học phần. Một con số có giá trị khi giải thích được ai cần học, cần trong kỳ nào, còn phụ thuộc điều kiện gì và có thể được phục vụ bằng phương án lớp nào.

## Tài liệu tham khảo

1. [Bộ Giáo dục và Đào tạo — Thông tư 08/2021/TT-BGDĐT, ban hành Quy chế đào tạo trình độ đại học](https://vanban.chinhphu.vn/?docid=203159&pageid=27160).
   Tra cứu khung về chương trình, kế hoạch giảng dạy, đăng ký học tập và kết quả học tập để xác định căn cứ nghiệp vụ; khi triển khai phải kiểm tra văn bản áp dụng, sửa đổi và quy chế của đúng cơ sở/khóa, không lấy HV-2027.1 trong bài làm quy định thật.
2. [European Commission — ECTS Users’ Guide 2015](https://education.ec.europa.eu/document/ects-users-guide-2015).
   Tra cứu tích lũy/công nhận tín chỉ, kết quả học tập, tải học và lộ trình chương trình, phục vụ đối chiếu nghĩa vụ còn thiếu; không quy đổi tín chỉ ECTS sang tín chỉ của cơ sở một cách tự động.
3. [MIT Registrar — Pre-registration](https://registrar.mit.edu/registration-academics/pre-registration).
   Tham khảo một quy trình của cơ sở cụ thể về dự kiến học phần và chuẩn bị kế hoạch lịch cho kỳ tới; dùng để đối chiếu khái niệm kế hoạch trước đăng ký, không áp quy tắc MIT sang Minh An hoặc cơ sở khác.

