# Đồng bộ lớp học phần sang hệ thống quản lý học tập

> **Trọng tâm bài học:** Xác định quyền truy cập LMS từ quyết định học vụ có hiệu lực, đúng lớp học phần, kỳ học và lần đăng ký. **Nguyên tắc cốt lõi:** Hệ thống học vụ quyết định tư cách học và suất lớp; LMS thực thi quyền theo căn cứ, phiên bản chính sách và thời hạn, không tự hợp thức hóa đăng ký.

## Mục tiêu học tập

- Phân biệt học phần, lớp học phần, kỳ học, lần đăng ký, lần thi và không gian LMS khi lập ánh xạ.
- Xác định nguồn có thẩm quyền và phiên bản chương trình, chính sách theo cơ sở và khóa người học cho từng quyền truy cập.
- Thiết kế bảng quyết định cấp, đổi và thu hồi quyền có truy vết căn cứ học vụ.
- Xử lý gửi lặp, thông điệp cũ, danh sách nguồn thiếu và nhiều căn cứ trong không gian ghép mà không làm sai tư cách học.
- Kiểm chứng các nhánh danh sách chờ, tranh suất cuối, học lại, thi lại, phúc khảo và công nhận tín chỉ.
- Lập báo cáo đối soát theo từng người, vai trò, nhóm và thời hạn thay vì chỉ so tổng số thành viên.

## 1. Mục tiêu và phạm vi

Hệ thống quản lý đào tạo ghi nhận một sinh viên đã được đăng ký vào lớp học phần nào. Hệ thống quản lý học tập, thường gọi là LMS, cung cấp không gian để giảng viên công bố học liệu, giao bài, trao đổi và theo dõi việc học. Đồng bộ lớp học phần là quá trình đưa **đúng lớp, đúng người, đúng vai trò và đúng thời gian truy cập** từ dữ liệu học vụ sang LMS.

Một lần đồng bộ thành công không chỉ là “tạo được khóa học trên LMS”. Người phân tích nghiệp vụ cần giải thích được:

- Không gian LMS này phục vụ lớp học phần nào, trong kỳ học nào, tại cơ sở đào tạo nào?
- Sinh viên xuất hiện trong danh sách học vì lần đăng ký nào đã có hiệu lực?
- Người đang chờ suất, học lại, chuyển lớp hoặc được công nhận tín chỉ có được truy cập không?
- Khi hủy lớp, rút học phần hoặc đổi giảng viên, quyền truy cập thay đổi như thế nào?
- Nếu hai hệ thống chưa khớp, dữ liệu nào có thẩm quyền và ai được giải quyết ngoại lệ?

Bài học tập trung vào phân tích nghiệp vụ giáo dục và đào tạo trong module BUSINESS_DOMAIN_EDUCATION. Các kỹ thuật BA cơ bản như cách tổ chức phỏng vấn hoặc cách viết yêu cầu tổng quát không được trình bày lại.

Sau bài học, người học có thể lập mô hình dữ liệu học vụ phục vụ đồng bộ, xác định quy tắc cấp và thu hồi quyền, mô tả luồng thay đổi, thiết kế đối soát và xây dựng các tình huống chấp nhận nghiệp vụ.

> Các tên cơ sở đào tạo, mã học phần và chính sách trong bài đều là dữ liệu giả định để học tập. Không được áp dụng chúng như quy định chung cho mọi trường. Khi triển khai thực tế phải dùng quy chế được cơ sở đào tạo phê duyệt, đúng phạm vi và phiên bản hiệu lực.

## 2. Đặt đồng bộ vào chuỗi nghiệp vụ đào tạo

Một chuỗi nghiệp vụ điển hình gồm:

```mermaid
flowchart TD
    A["Tuyển sinh và nhập học"] --> B["Xác định khóa và chương trình áp dụng"]
    B --> C["Lập kỳ học và mở lớp học phần"]
    C --> D["Tiếp nhận yêu cầu đăng ký"]
    D --> E{"Học vụ xác nhận đủ điều kiện và còn suất?"}
    E -->|Chưa| F["Chờ xét, danh sách chờ hoặc từ chối theo chính sách"]
    E -->|Có| G["Xác nhận lần đăng ký và căn cứ chính sách"]
    G --> H["Tạo hoặc xác định không gian LMS và ánh xạ tài khoản"]
    H --> I["Áp dụng quyền đúng vai trò, nhóm và hiệu lực"]
    I --> J["Đối soát quyền dự kiến với quyền thực tế"]
    J -->|Sai lệch| K["Xử lý định danh, quyền hoặc dữ liệu theo thẩm quyền"]
    K --> J
    J -->|Khớp| L["Tổ chức dạy học và đánh giá"]
    L --> M["Chốt kết quả học vụ"]
    M --> N["Xét tích lũy tín chỉ và tốt nghiệp theo chương trình"]
```

Không phải mọi bước đều do một ứng dụng thực hiện. Trong bài, **hệ thống quản lý đào tạo** là nguồn dữ liệu học vụ có thẩm quyền, gọi ngắn là hệ thống học vụ. LMS là nơi tổ chức hoạt động học tập trực tuyến. Hai hệ thống có thể thuộc cùng một nền tảng nhưng vẫn cần phân định trách nhiệm dữ liệu.

Đồng bộ LMS nằm sau hoặc song song với các quyết định học vụ đã được phê duyệt. Nó không được tự biến một yêu cầu đăng ký chưa hợp lệ thành quyền học chính thức. Ngược lại, một trục trặc cấp tài khoản LMS cũng không tự hủy lần đăng ký đang có hiệu lực.

### 2.1. Ranh giới trách nhiệm

| Dữ liệu hoặc quyết định | Nguồn có thẩm quyền trong mô hình bài học | Vai trò của LMS |
|---|---|---|
| Mã học phần, số tín chỉ, quan hệ tiên quyết | Danh mục học phần và chương trình áp dụng do cơ sở đào tạo quản lý | Hiển thị thông tin cần thiết, không tự sửa quy tắc học vụ |
| Mở, hủy, đóng lớp học phần | Hệ thống học vụ, sau quyết định của đơn vị có thẩm quyền | Tạo, đổi trạng thái hoặc lưu trữ không gian học tương ứng |
| Xác nhận đăng ký, rút học phần, chuyển lớp | Hệ thống học vụ | Cấp hoặc thay đổi quyền theo trạng thái được xác nhận |
| Giảng viên phụ trách, trợ giảng | Phân công giảng dạy được phê duyệt | Ánh xạ thành quyền giảng dạy phù hợp |
| Học liệu, bài tập, trao đổi trong lớp | LMS và người được phân quyền tại LMS | Là dữ liệu gốc của hoạt động học tập |
| Điểm bài tập trên LMS | LMS theo hoạt động đã cấu hình | Có thể là đầu vào của quy trình điểm, chưa mặc nhiên là điểm chính thức |
| Điểm học phần chính thức, phúc khảo, công nhận tín chỉ | Hệ thống học vụ và quy trình được phê duyệt | Nhận dữ liệu hiển thị nếu có nhu cầu; không tự quyết định kết quả |
| Tài khoản và xác thực người dùng | Nguồn định danh do cơ sở đào tạo chỉ định | Liên kết tài khoản, thực thi quyền đã ánh xạ |

Đây là cách phân chia cho tình huống minh họa, không phải khẳng định rằng mọi trường đều lưu từng loại dữ liệu tại cùng một sản phẩm.

## 3. Phân biệt các đối tượng trước khi nói đến “khóa học”

Từ “course” trong một LMS có thể chỉ một không gian học. Nó không đủ chính xác để thay thế mọi khái niệm học vụ.

| Đối tượng | Ý nghĩa nghiệp vụ | Ví dụ giả định |
|---|---|---|
| Học phần | Đơn vị học thuật trong danh mục; có mã, nội dung, số tín chỉ | EDU210 – Thiết kế học liệu, 3 tín chỉ |
| Kỳ học | Khoảng tổ chức đào tạo được cơ sở xác định | HK1-2027 |
| Lớp học phần | Một lần tổ chức dạy học phần trong kỳ, có lịch, sức chứa, giảng viên | EDU210-01 thuộc HK1-2027 |
| Khóa tuyển sinh | Nhóm người học nhập học theo đợt/khóa | K2025 |
| Chương trình áp dụng | Phiên bản chương trình gắn với người học hoặc khóa theo quyết định | CT-GD-K2025-v2 |
| Lần đăng ký | Bản ghi việc một người học đăng ký một lớp, kèm trạng thái và căn cứ xử lý | REG-7201 của SV001 vào EDU210-01 |
| Lần thi | Một lần dự thi/đánh giá theo quy định, không đồng nhất với lần đăng ký | EXAM-901, lần thi 1 của lần học liên quan |
| Không gian LMS | Nơi chứa học liệu và hoạt động trực tuyến | LMS-540 |
| Thành viên LMS | Quan hệ giữa tài khoản và không gian học cùng vai trò/quyền | SV001 là người học trong LMS-540 |

Các hệ quả cần giữ rõ:

1. Một học phần có thể được mở thành nhiều lớp trong cùng kỳ.
2. Một sinh viên học lại học phần ở kỳ sau có lần đăng ký mới, không sửa lần học cũ thành lần hiện tại.
3. Một lần đăng ký có thể liên quan nhiều lần thi theo chính sách. Thi lại không mặc nhiên tạo lớp học phần mới hoặc quyền học lại toàn bộ.
4. Một bài kiểm tra hoặc một lượt làm bài trên LMS không mặc nhiên bằng một lần thi chính thức.
5. Khóa tuyển sinh không phải kỳ học, cũng không phải không gian “khóa học” trên LMS.
6. Hoàn thành một không gian LMS không tự chứng minh sinh viên đã được tích lũy tín chỉ hoặc đủ điều kiện tốt nghiệp.

### 3.1. Khóa định danh và khóa hiển thị

Cần thống nhất định danh bền vững, có phạm vi cơ sở đào tạo:

```text
institutionId + sectionId           → định danh lớp học phần nguồn
institutionId + personId            → định danh người
institutionId + registrationId      → định danh lần đăng ký
institutionId + termId              → định danh kỳ học
sourceSectionId + targetWorkspaceId → bản ghi ánh xạ lớp – không gian LMS
```

Tên “Thiết kế học liệu – Lớp 01” hoặc email không nên là khóa duy nhất. Tên lớp có thể đổi; email có thể thay đổi hoặc được tái sử dụng. Nếu hệ thống nguồn chưa có mã bền vững, phải làm rõ cơ chế cấp mã và chuyển đổi định danh trước khi vận hành.

## 4. Chọn mô hình ánh xạ lớp học phần sang LMS

### 4.1. Một lớp học phần, một không gian LMS

Đây là mô hình dễ đối soát:

```text
EDU210-01 / HK1-2027 → LMS-540
EDU210-02 / HK1-2027 → LMS-541
```

Ưu điểm là danh sách học, lịch, bài tập và quyền giảng viên dễ phân tách. Mô hình này phù hợp làm mặc định nếu nhà trường chưa có nhu cầu khác.

Không tạo một không gian dùng chung qua mọi kỳ chỉ vì cùng mã EDU210. Làm vậy có thể trộn người học cũ, bài nộp cũ, lần học lại và thời hạn công bố điểm.

### 4.2. Nhiều lớp cùng một không gian

Nhà trường có thể phê duyệt ghép các lớp để dùng chung học liệu hoặc học một số buổi chung:

```text
EDU210-01 ─┐
           ├→ LMS-600, có nhóm phân biệt lớp nguồn
EDU210-02 ─┘
```

Phải xác định:

- Lớp nào được ghép và ai phê duyệt?
- Có dùng chung toàn bộ bài tập, hạn nộp và giảng viên không?
- Người học có nhìn thấy danh sách, bài nộp hoặc trao đổi của lớp khác không?
- Điểm và minh chứng được trả về đúng lớp, đúng lần đăng ký như thế nào?
- Một lớp bị hủy có ảnh hưởng lớp còn lại không?
- Nếu một tài khoản có nhiều căn cứ thành viên trong cùng không gian, khi nào mới thu hồi quyền?

**Nguyên tắc quan trọng:** ghép không gian học không được xóa ranh giới học vụ của lớp nguồn. Một sinh viên rút khỏi lớp A nhưng vẫn có căn cứ truy cập hợp lệ qua lớp B thì không được bị loại khỏi toàn bộ không gian chung.

### 4.3. Một lớp có nhiều không gian hoặc nhóm hoạt động

Một lớp có thể có không gian lý thuyết, thực hành, hoặc nhóm thảo luận riêng. Cần phân biệt:

- **Nhóm LMS** chỉ tổ chức hoạt động học, không nhất thiết là một lớp học phần độc lập.
- Nếu nhóm thực hành có sức chứa, lịch và quy trình đăng ký riêng, phải lấy đúng mô hình nghiệp vụ nguồn thay vì mặc định rằng nó chỉ là nhóm kỹ thuật.
- Quy tắc một sinh viên được vào nhóm nào phải xác định được từ nguồn, không dựa vào việc họ bấm tham gia trước.

Với mọi mô hình, cần lưu ánh xạ được phê duyệt và thời gian hiệu lực. Việc đổi mô hình giữa kỳ phải có kế hoạch bảo toàn bài nộp, quyền truy cập và dữ liệu đối soát.

## 5. Gắn quy tắc với cơ sở và phiên bản chính sách

Giả sử **Cơ sở đào tạo Minh An (MA)** có bộ dữ liệu sau:

| Dữ kiện | Giá trị minh họa |
|---|---|
| Khóa người học | K2025 |
| Chương trình áp dụng | CT-GD-K2025-v2 |
| Kỳ học | HK1-2027 |
| Chính sách đăng ký | MA-DK-v3, áp dụng cho đợt đăng ký HK1-2027 |
| Chính sách truy cập trực tuyến | MA-LMS-v2, áp dụng cho các lớp của HK1-2027 |
| Học phần | EDU210, 3 tín chỉ |
| Lớp | EDU210-01, sức chứa 30 |
| Tiên quyết trong CT-GD-K2025-v2 | Đã đạt EDU110 hoặc có quyết định công nhận tương đương được duyệt |
| Lịch lớp | Thứ Ba, 08:00–10:00, từ 08/03/2027 đến 21/06/2027, giờ Việt Nam |
| Quy tắc xung đột lịch | MA-DK-v3 không cho xác nhận nếu trùng buổi bắt buộc, trừ ngoại lệ được duyệt |
| Điều kiện cấp quyền học | Lần đăng ký đã XÁC_NHẬN và không có quyết định đình chỉ truy cập có hiệu lực |
| Danh sách chờ | Chưa có quyền người học trong không gian chính thức |
| Sau rút học phần | Dừng quyền tham gia ngay khi thay đổi đến LMS; giữ dữ liệu đã nộp theo MA-LMS-v2 |
| Sau kết thúc kỳ | Chuyển chỉ đọc 60 ngày từ ngày kết thúc lớp, sau đó ẩn với người học; không tự xóa dữ liệu |

Dữ liệu lịch trên là khoảng áp dụng lịch; chỉ các ngày thực sự phát sinh theo lịch và ngoại lệ của cơ sở mới tạo buổi học. Không coi ngày bắt đầu khoảng là một buổi học nếu nó không rơi đúng thứ đã quy định.

MA-DK-v3 và MA-LMS-v2 có vai trò khác nhau. Chính sách đăng ký quyết định ai có tên trong lớp; chính sách LMS quyết định quyền truy cập được thực thi ra sao.

### 5.1. Lưu căn cứ, không chỉ lưu kết quả

Bản ghi phục vụ đối soát nên truy ra được:

- Cơ sở đào tạo, kỳ học và lớp học phần.
- Lần đăng ký nguồn và phiên bản thay đổi của nó.
- Chương trình áp dụng đã dùng khi kiểm tra điều kiện.
- Chính sách và quyết định ngoại lệ được dùng để xác nhận đăng ký.
- Quy tắc ánh xạ vai trò và chính sách truy cập áp dụng.
- Thời điểm quyết định có hiệu lực, thời điểm LMS nhận và thực thi.

Không được suy chương trình áp dụng chỉ từ “năm hiện tại”. Sinh viên bảo lưu hoặc chuyển ngành có thể theo một phiên bản được xác định bằng quyết định riêng.

### 5.2. Khi chính sách thay đổi

Một chính sách mới có thể chỉ áp dụng cho đợt đăng ký mới, hoặc áp dụng hồi tố có kiểm soát. Người phân tích phải làm rõ phạm vi chuyển tiếp. Không tự chạy lại mọi lần đăng ký cũ theo chính sách mới rồi thu hồi quyền.

Nếu phúc khảo làm thay đổi điểm học phần tiên quyết, hệ thống học vụ phải xử lý tác động học vụ theo quy trình của cơ sở. LMS chỉ phản ánh quyết định cuối cùng hoặc quyết định tạm thời đã được phê duyệt, không tự “hủy đăng ký vì điểm vừa đổi”.

## 6. Mô hình trạng thái: học vụ và đồng bộ là hai trục

### 6.1. Trạng thái học vụ

Ví dụ cho lớp học phần:

```text
DỰ_KIẾN → ĐƯỢC_MỞ → ĐANG_DẠY → KẾT_THÚC → LƯU_TRỮ
                    ↘ HỦY theo quyết định được duyệt
```

Ví dụ cho lần đăng ký:

```text
YÊU_CẦU → CHỜ_XÉT → XÁC_NHẬN → HOÀN_THÀNH
             ↘ DANH_SÁCH_CHỜ
             ↘ TỪ_CHỐI
XÁC_NHẬN → RÚT_HỌC_PHẦN / CHUYỂN_LỚP / HỦY_ĐĂNG_KÝ
```

Tên và chuyển trạng thái cụ thể phải được cơ sở đào tạo định nghĩa. Sơ đồ chỉ giúp chỉ ra các phân biệt cần có; không khẳng định mọi cơ sở đều có cùng vòng đời.

### 6.2. Trạng thái đồng bộ

Ví dụ cho một thay đổi đã được học vụ xác nhận:

```text
CHỜ_ĐỒNG_BỘ → ĐANG_XỬ_LÝ → ĐÃ_ÁP_DỤNG → ĐÃ_ĐỐI_SOÁT
                       ↘ LỖI_TẠM_THỜI → THỬ_LẠI
                       ↘ CẦN_XỬ_LÝ_NGHIỆP_VỤ
```

Sinh viên có thể đang **XÁC_NHẬN đăng ký nhưng CHỜ_ĐỒNG_BỘ LMS**. Giao diện phải nói rõ điều đó thay vì báo “chưa đăng ký”.

Ngược lại, tài khoản đang còn quyền trên LMS không đủ chứng minh lần đăng ký nguồn vẫn có hiệu lực. Khi thu hồi quyền chưa đến đích, hệ thống phải ghi nhận sai lệch và xử lý theo mức ưu tiên.

### 6.3. Tách các loại quyền

| Tình trạng | Quyền dự kiến trong ví dụ MA | Lưu ý |
|---|---|---|
| Lớp mới được chuẩn bị | Giảng viên được chuẩn bị học liệu; sinh viên chưa nhìn thấy lớp | Tạo không gian không đồng nghĩa công bố |
| Đăng ký đã xác nhận, trong thời gian học | Người học tham gia theo vai trò | Chờ đồng bộ phải được hiển thị và theo dõi |
| Danh sách chờ | Không cấp quyền người học chính thức | Nếu có học thử, phải là luồng riêng được phê duyệt |
| Rút học phần | Dừng tham gia; không xóa bài nộp tự động | Quyền xem dữ liệu cũ cần chính sách cụ thể |
| Kết thúc lớp | Chỉ đọc trong cửa sổ đã quy định | Không cho nộp/sửa bài chỉ vì vẫn đăng nhập được |
| Hủy lớp | Ngừng hoạt động học; bảo toàn dữ liệu cần giữ | Không mặc định xóa không gian và toàn bộ minh chứng |
| Ngoại lệ được duyệt | Quyền theo phạm vi và hạn của ngoại lệ | Không đổi ngoại lệ thành đăng ký chính thức nếu chưa có quyết định |

Tình trạng nợ học phí không tự động đồng nghĩa khóa LMS. Chỉ thực hiện hạn chế khi chính sách áp dụng và quyết định từ nguồn có thẩm quyền yêu cầu; phải phân biệt hạn chế đăng ký mới với hạn chế tham gia lớp đã đăng ký.

## 7. Dữ liệu tối thiểu cần đồng bộ

### 7.1. Lớp và không gian học

| Nhóm dữ liệu | Trường cần cân nhắc | Quy tắc nghiệp vụ |
|---|---|---|
| Định danh | institutionId, sectionId, termId, courseId | Bền vững, không trùng giữa cơ sở/kỳ |
| Hiển thị | Mã và tên lớp, tên học phần | Đổi tên không tạo lớp mới |
| Tổ chức | Đơn vị phụ trách, hình thức học, múi giờ | Dùng để quản trị và hiển thị phù hợp |
| Thời gian | Ngày bắt đầu/kết thúc, thời gian mở/đóng quyền | Không gộp thời gian dạy với thời gian truy cập |
| Trạng thái | Trạng thái lớp, hiệu lực quyết định hủy/đóng | Nguồn học vụ quyết định |
| Ánh xạ | Không gian LMS, nhóm nguồn nếu ghép | Có lịch sử thay đổi và người phê duyệt |
| Chính sách | Phiên bản quy tắc truy cập, phiên bản ánh xạ vai trò | Có thể truy ra căn cứ áp dụng |

Sức chứa có thể được hiển thị để giải thích lớp, nhưng quyền phân bổ suất thuộc quy trình đăng ký nguồn. LMS không được tự nhận người học mới chỉ vì thấy số thành viên nhỏ hơn sức chứa.

### 7.2. Người và quan hệ tham gia

| Nhóm dữ liệu | Trường cần cân nhắc | Điểm cần kiểm chứng |
|---|---|---|
| Liên kết định danh | Mã người nguồn, mã tài khoản đích | Một người không bị tạo trùng do đổi email |
| Thông tin hiển thị | Tên hiển thị, mã sinh viên khi cần | Không đồng bộ quá mức mục đích sử dụng |
| Căn cứ thành viên | registrationId hoặc assignmentId | Phân biệt đăng ký học với phân công giảng dạy |
| Trạng thái và hiệu lực | Đã xác nhận, rút, chuyển, ngày hiệu lực | Không chỉ gửi danh sách người đang thấy |
| Vai trò | Người học, giảng viên, trợ giảng, quan sát viên | Quyền sửa điểm, xuất dữ liệu phải tách rõ |
| Truy vết | Phiên bản nguồn, mã thay đổi, thời gian xử lý | Hỗ trợ chống trùng và xử lý sai thứ tự |

Không cần chuyển hồ sơ tuyển sinh, địa chỉ cá nhân, thông tin gia đình hoặc toàn bộ lịch sử học phí chỉ để tạo thành viên LMS. Nếu phải chuyển một thuộc tính bổ sung, cần nêu mục đích, người được xem và thời gian giữ.

## 8. Luồng đồng bộ nghiệp vụ từ đầu đến cuối

### 8.1. Chuẩn bị và tạo không gian

1. Đơn vị đào tạo phê duyệt mở lớp.
2. Hệ thống nguồn cung cấp định danh lớp, kỳ, học phần và phân công ban đầu.
3. Bộ phận tích hợp kiểm tra ánh xạ, trạng thái nguồn và điều kiện tạo không gian.
4. LMS tạo hoặc cập nhật đúng không gian đã liên kết; ghi nhận mã đích.
5. Giảng viên được cấp quyền chuẩn bị phù hợp.
6. Kiểm tra thời điểm công bố. Không tự công bố cho sinh viên chỉ vì tạo thành công.

Nếu LMS tạo thành công nhưng phản hồi bị thất lạc, lần thử lại phải tìm đúng kết quả đã tạo theo khóa liên kết, không tạo không gian thứ hai.

### 8.2. Cấp quyền cho người học

1. Hệ thống học vụ xử lý đăng ký theo chương trình và chính sách áp dụng.
2. Chỉ khi lần đăng ký được xác nhận mới phát sinh yêu cầu cấp quyền chính thức.
3. Định danh nguồn được ánh xạ đến tài khoản LMS hợp lệ.
4. Quyền được áp dụng vào không gian và nhóm tương ứng.
5. Ghi nhận kết quả, trạng thái đích và thời điểm có hiệu lực.
6. Đối soát để xác nhận thành viên thực tế phù hợp với quyền dự kiến.

Nếu tài khoản chưa sẵn sàng, giữ yêu cầu ở trạng thái có thể xử lý lại và báo đúng nguyên nhân. Không tạo tài khoản ghép theo tên gần giống hoặc dùng chung tài khoản với sinh viên khác.

### 8.3. Cập nhật và thu hồi

Các thay đổi có thể gồm đổi lịch, phân công giảng viên mới, chuyển lớp, rút học phần hoặc hủy lớp. Với mỗi loại phải mô tả rõ:

- Ai phát sinh quyết định và thời điểm nào có hiệu lực?
- Đổi phần thông tin hiển thị, quyền tham gia, hay cả hai?
- Bài nộp và kết quả trước đó được giữ ở đâu?
- Có tác vụ đánh giá đang mở hoặc đang chấm cần xử lý không?
- Người nào được nhận cảnh báo nếu đích chưa áp dụng?

Thay đổi giảng viên không nhất thiết có nghĩa xóa ngay mọi quyền của giảng viên cũ. Nếu họ còn nhiệm vụ chấm hoặc bàn giao, phải có quyết định phân quyền chuyển tiếp, phạm vi và ngày hết hạn. Không giữ quyền vô thời hạn chỉ vì “để phòng khi cần”.

### 8.4. Chuyển lớp là một quy trình, không chỉ hai thao tác rời

Giả sử SV001 chuyển từ EDU210-01 sang EDU210-02:

1. Nguồn xác nhận lớp đích còn suất, không vi phạm điều kiện và lịch.
2. Quyết định chuyển liên kết lần đăng ký cũ với lần đăng ký hoặc bản ghi chuyển mới theo mô hình của cơ sở.
3. Quyền lớp đích được thiết lập theo thời điểm có hiệu lực.
4. Quyền lớp cũ được chấm dứt hoặc thu hẹp theo chính sách.
5. Bài nộp, điểm thành phần và minh chứng được xử lý theo phương án đã phê duyệt.
6. Đối soát kết quả tổng thể và xử lý phần còn dang dở.

Không thể mặc định hai LMS space có cùng bài tập nên sao chép điểm sẽ luôn đúng. Nội dung, thang điểm, hạn nộp hoặc giảng viên chấm có thể khác.

Tích hợp giữa hai hệ thống thường không thực hiện được một giao dịch nguyên tử xuyên suốt. Vì vậy phải có trạng thái “chuyển lớp đang hoàn tất”, phát hiện cấp thiếu/cấp thừa quyền và người chịu trách nhiệm xử lý. Không tự hoàn tác quyết định học vụ chỉ vì một thao tác LMS thất bại.

## 9. Độ tin cậy phải bảo toàn được ý nghĩa học vụ

### 9.1. Gửi lại không tạo trùng

Cùng một thay đổi có thể được gửi nhiều lần. Kết quả nghiệp vụ phải tương đương với việc áp dụng một lần.

Ví dụ:

```text
Thay đổi: REG-7201, phiên bản 4, trạng thái XÁC_NHẬN
Đích: LMS-540, người SV001, vai trò người học

Nhận 3 lần cùng thay đổi:
→ Vẫn chỉ một quan hệ tham gia hợp lệ
→ Không tạo ba tài khoản, ba nhóm hoặc ba dòng điểm
```

### 9.2. Đến sai thứ tự không làm sống lại quyền cũ

Ví dụ nguồn phát sinh:

| Phiên bản lần đăng ký | Trạng thái | Ý nghĩa |
|---|---|---|
| 4 | XÁC_NHẬN | Được cấp quyền |
| 5 | RÚT_HỌC_PHẦN | Chấm dứt căn cứ quyền theo chính sách |

Nếu phiên bản 5 đến trước phiên bản 4, quyền cuối phải phù hợp phiên bản 5. Thông điệp đến muộn không được mở lại quyền.

Cần lưu phiên bản nguồn ngay cả khi bản ghi ở trạng thái đã rút. Nếu xóa sạch dấu vết, một thông điệp cũ có thể bị hiểu là đăng ký mới.

Không dùng riêng thời gian đồng hồ của hai hệ thống để suy thứ tự. Cần một quy tắc phiên bản hoặc thứ tự có thẩm quyền trong phạm vi thực thể nguồn.

### 9.3. Khác thực thể không dùng chung một số phiên bản

Phiên bản 5 của REG-7201 không thể so với phiên bản 2 của REG-7302 để quyết định cái nào mới hơn. Khi cùng một sinh viên có nhiều căn cứ trong không gian ghép, quyền dự kiến phải tổng hợp từ các căn cứ còn hiệu lực, không ghi đè theo “thông điệp cuối cùng đến”.

### 9.4. Phân biệt thời điểm hiệu lực và thời điểm xử lý

Một quyết định rút học phần có thể hiệu lực lúc 10:00 nhưng LMS nhận lúc 10:07. Cần lưu cả hai để:

- Phát hiện độ trễ thu hồi.
- Giải thích hoạt động phát sinh trong khoảng chưa khớp.
- Xác định quy trình xử lý bài nộp hoặc lần làm bài trong khoảng đó.

Không âm thầm sửa thời gian nộp bài để làm dữ liệu “trông hợp lệ”. Việc công nhận một hoạt động phát sinh trong thời gian sai lệch phải theo quyết định nghiệp vụ có thẩm quyền.

### 9.5. Đồng bộ thay đổi và đối soát toàn phần bổ trợ nhau

Đồng bộ theo thay đổi giúp cập nhật nhanh. Đối soát toàn phần theo phạm vi giúp phát hiện thông điệp bị mất hoặc quyền được sửa trực tiếp trên LMS.

Một danh sách nguồn bị thiếu trang hoặc lấy dữ liệu lỗi không được coi là bằng chứng rằng tất cả người không xuất hiện đã rút học. Chỉ thực hiện thu hồi theo danh sách toàn phần khi đã xác nhận:

- Danh sách đầy đủ cho đúng lớp, cơ sở và thời điểm chụp.
- Không có lỗi phân trang hoặc phạm vi truy vấn.
- Có cách xử lý thay đổi phát sinh trong khi đang lấy danh sách.
- Quy trình thu hồi hàng loạt có giới hạn và phê duyệt phù hợp mức ảnh hưởng.

## 10. Kiểm chứng các ca học vụ quan trọng

Các ca dưới đây dùng chính sách MA và chương trình đã nêu. Không chuyển các giả định này thành quy tắc mặc định cho trường khác.

### 10.1. Điều kiện tiên quyết

SV001 thuộc CT-GD-K2025-v2, đã đạt EDU110. Nguồn xác nhận đăng ký EDU210-01; LMS cấp quyền khi nhận thay đổi hợp lệ.

SV002 thuộc cùng chương trình, chưa đạt EDU110 và không có quyết định tương đương. Nguồn từ chối hoặc giữ chờ xét theo quy trình; LMS không được cấp quyền chính thức chỉ vì SV002 có tài khoản.

Nếu một người học khác áp dụng chương trình khác, phải kiểm tra đúng chương trình của họ. Không lấy điều kiện của K2025 áp cho tất cả người học EDU210.

**Điểm kiểm chứng:** kết quả LMS phải truy ra quyết định đăng ký, không tự tính điều kiện tiên quyết bằng điểm bài tập hoặc trạng thái “hoàn thành” trên LMS.

### 10.2. Trùng lịch trong học trực tuyến

SV003 đã có lớp trực tuyến đồng bộ bắt buộc vào Thứ Ba 09:00–11:00 trong cùng khoảng tổ chức. Lớp EDU210-01 có phần giao nhau 09:00–10:00 vào các buổi trùng ngày.

Theo MA-DK-v3, nguồn không xác nhận khi chưa có ngoại lệ được duyệt. Gắn nhãn “online” không làm biến mất xung đột thời gian.

Với hoạt động không đồng bộ, hạn nộp trùng nhau chưa chắc là trùng lịch theo quy chế. Cần phân biệt thời gian bắt buộc hiện diện, thời lượng tự học, lịch thi, ngoại lệ nghỉ học và múi giờ. LMS nhận lịch đã được xác nhận, không trở thành nguồn tự quyết định hợp lệ đăng ký.

### 10.3. Hai người tranh suất cuối

EDU210-01 có sức chứa 30 và đã có 29 lần đăng ký xác nhận. SV004 và SV005 cùng yêu cầu suất còn lại; cả hai đều đủ điều kiện.

Kết quả chấp nhận được:

- Nguồn quyết định một người được xác nhận, người còn lại vào danh sách chờ theo thứ tự được MA-DK-v3 quy định.
- Tổng lần đăng ký xác nhận không vượt 30 nếu chưa có quyết định tăng sức chứa.
- LMS chỉ cấp quyền chính thức cho người được xác nhận.
- Số thành viên tạm thời trên LMS không được dùng để bán hoặc phân bổ lại suất.

LMS nhận yêu cầu của hai người ở thứ tự nào không được quyết định người thắng suất cuối. Việc kiểm soát tranh chấp nằm ở giao dịch đăng ký có thẩm quyền.

### 10.4. Danh sách chờ được nâng lên

SV006 đang chờ. Một người rút và nguồn giải phóng suất. Theo giả định MA-DK-v3, trước khi xác nhận SV006, nguồn kiểm tra lại điều kiện tiên quyết, xung đột lịch và hiệu lực yêu cầu.

Chỉ khi việc nâng trạng thái thành công mới cấp quyền LMS. Không lấy việc “đã có tên trong danh sách chờ” làm căn cứ truy cập lâu dài.

Nếu quy chế dùng cơ chế mời nhận suất có hạn, cần thêm trạng thái mời, chờ phản hồi và hết hạn. Không đồng nhất lời mời với đăng ký đã xác nhận.

### 10.5. Học lại và thi lại

SV007 từng học EDU210 ở kỳ trước nhưng chưa đạt. Trong HK1-2027, sinh viên đăng ký học lại EDU210-01:

- Có lần đăng ký mới, gắn lớp và kỳ hiện tại.
- Dữ liệu lần học trước vẫn giữ nguyên để truy vết.
- Không tự mang trạng thái hoàn thành, bài nộp hoặc điểm cũ vào lần học mới.
- Nếu được phép bảo lưu một thành phần đánh giá, cần quyết định và ánh xạ rõ thành phần nào được giữ.

Nếu SV007 chỉ được thi lại theo quyết định riêng, không mặc định cấp toàn bộ quyền người học trong lớp đang dạy. Có thể cần không gian thi hoặc quyền giới hạn với thời hạn riêng. Lần thi và lần đăng ký phải liên kết đúng theo mô hình học vụ.

### 10.6. Phúc khảo

Sau khi chốt lớp, SV008 có đơn phúc khảo. Có hai vấn đề khác nhau:

1. Người có thẩm quyền cần xem bài làm và minh chứng để xử lý.
2. Kết quả điểm chính thức có thể được điều chỉnh sau quyết định.

Phúc khảo không mặc nhiên mở lại lớp cho mọi người, cho nộp lại bài hoặc tạo một lần thi mới. Nếu cần xem lại bài, quyền chỉ xem phải có phạm vi và thời hạn theo chính sách phúc khảo của MA, không suy ra từ quyền đang học thông thường.

Khi có điểm chính thức mới, nguồn ghi nhận quyết định và lịch sử. Nếu phải phản ánh lên LMS, cần tránh việc điểm cũ trên LMS đồng bộ ngược và ghi đè kết quả đã phúc khảo. Luồng điểm chi tiết cần hợp đồng dữ liệu riêng, ngoài luồng tạo lớp và thành viên.

### 10.7. Công nhận tín chỉ và học phần tương đương

SV009 được công nhận EDU110 theo quyết định CR-101. Nguồn xác nhận rằng quyết định này thỏa điều kiện tiên quyết của EDU210 trong CT-GD-K2025-v2. Nếu các điều kiện còn lại đạt, đăng ký EDU210 có thể được xác nhận và cấp quyền LMS.

SV010 được công nhận chính EDU210. Quyết định công nhận có thể đủ cho tích lũy chương trình nhưng không tạo nghĩa vụ tham gia lớp EDU210-01. Không tự tạo thành viên LMS hoặc bản ghi hoàn thành giả để “khớp số tín chỉ”.

Nếu SV010 được phép dự thính, đó là căn cứ quyền riêng, có vai trò, phạm vi và hạn sử dụng. Không ghi thành một lần học chính thức nếu chưa có quyết định đăng ký tương ứng.

## 11. Đối soát: so sánh quyền đúng, không chỉ so sánh số lượng

Một lớp có 30 thành viên ở cả hai hệ thống vẫn có thể sai: LMS thiếu SV004 nhưng thừa một người đã rút.

### 11.1. Tập quyền dự kiến và tập quyền thực tế

```text
Quyền dự kiến
= các căn cứ học vụ đang có hiệu lực
+ ngoại lệ truy cập được duyệt còn hạn
+ chính sách truy cập áp dụng
+ ánh xạ vai trò và lớp – không gian

Quyền thực tế
= tài khoản, vai trò, nhóm và trạng thái truy cập tại LMS

Sai lệch
= thiếu quyền + thừa quyền + sai vai trò + sai nhóm + sai thời hạn
```

Dấu “+” ở đây diễn tả việc tổng hợp căn cứ và quy tắc, không phải cộng số thành viên. Trong không gian ghép, một người có nhiều căn cứ vẫn có thể chỉ có một tài khoản thành viên.

### 11.2. Báo cáo đối soát tối thiểu

| Trường | Mục đích |
|---|---|
| Cơ sở, kỳ, lớp nguồn, không gian đích | Xác định đúng phạm vi |
| Người và căn cứ đăng ký/phân công | Biết vì sao cần quyền |
| Quyền dự kiến và thực tế | Hiểu chênh lệch cụ thể |
| Phiên bản nguồn và thời điểm hiệu lực | Tránh sửa theo dữ liệu cũ |
| Lần kiểm tra gần nhất | Biết kết quả còn mới hay không |
| Nguyên nhân, mức ảnh hưởng, người phụ trách | Có hướng xử lý |
| Hành động sửa và kết quả sau sửa | Đóng vòng đối soát |

### 11.3. Phân loại xử lý

| Sai lệch | Hướng xử lý điển hình |
|---|---|
| Sinh viên đã xác nhận nhưng chưa có tài khoản | Xử lý định danh, sau đó cấp quyền lại đúng căn cứ |
| Quyền còn sau khi rút học phần | Ưu tiên thu hồi; kiểm tra có căn cứ hợp lệ khác trong không gian ghép không |
| Giảng viên nhận quyền quản trị toàn hệ thống | Xử lý khẩn theo quy trình phân quyền; sửa ánh xạ vai trò |
| Hai không gian cho cùng một lớp | Dừng tạo thêm, xác minh ánh xạ, bảo toàn dữ liệu trước khi hợp nhất |
| LMS tự thêm người không có căn cứ nguồn | Kiểm tra ngoại lệ; không tự ghi ngược thành đăng ký chính thức |
| Mất dữ liệu một phần khi lấy danh sách | Không thu hồi hàng loạt; lấy lại bản dữ liệu đầy đủ |

Nếu cho phép thêm người thủ công trên LMS để xử lý khẩn, ngoại lệ phải có người duyệt, căn cứ, thời hạn và kế hoạch đưa về trạng thái chuẩn. Tác vụ đồng bộ không được âm thầm xóa ngoại lệ hợp lệ, cũng không được giữ mãi quyền không có căn cứ.

## 12. Trách nhiệm vận hành và tiêu chí dịch vụ

### 12.1. Ai giải quyết điều gì?

| Vai trò | Trách nhiệm |
|---|---|
| Đơn vị quản lý đào tạo | Quyết định lớp, đăng ký, chuyển lớp, điều kiện học vụ và chương trình áp dụng |
| Khoa/bộ môn | Xác nhận phân công, nhu cầu ghép lớp và tổ chức học theo thẩm quyền |
| Quản trị LMS | Quản lý không gian, cấu hình vai trò và thực thi quyền tại đích |
| Bộ phận định danh | Liên kết tài khoản, xử lý trùng người hoặc tài khoản bị khóa |
| Nhóm vận hành tích hợp | Theo dõi luồng thay đổi, thử lại, cảnh báo và đối soát |
| Giảng viên | Kiểm tra khả năng tổ chức dạy học, báo sai lệch; không tự hợp thức hóa đăng ký |
| Người phê duyệt ngoại lệ | Quyết định quyền tạm thời, phạm vi và ngày hết hạn |

Khi sinh viên báo “đã đăng ký nhưng không thấy lớp”, cần tra đồng thời trạng thái đăng ký, tài khoản, ánh xạ lớp, quyền LMS và thời điểm công bố. Không yêu cầu sinh viên đăng ký lại ngay, vì có thể tạo thêm yêu cầu hoặc ảnh hưởng suất đang giữ.

### 12.2. Tiêu chí minh họa cần được thống nhất

MA có thể đặt các mục tiêu vận hành sau cho bài tập thiết kế, không phải chuẩn chung:

- 95% thay đổi đăng ký xác nhận được áp dụng vào LMS trong 5 phút kể từ hiệu lực, với dữ liệu được phát đúng thời điểm.
- Thu hồi quyền do rút/hủy có ưu tiên cảnh báo nếu quá 5 phút.
- Đối soát toàn bộ lớp đang dạy ít nhất mỗi ngày.
- Trước buổi học hoặc đánh giá quan trọng, kiểm tra bổ sung các lỗi còn mở.
- Với thay đổi có hiệu lực trong tương lai, đo độ trễ từ mốc hiệu lực, không từ lúc lập lịch thay đổi.

Khi đo cần xác định mẫu tính, khoảng thời gian, trường hợp nguồn hoặc đích ngừng hoạt động và cách báo phần còn lại chưa đạt. Một tỷ lệ trung bình đẹp không được che việc một sinh viên bị mất quyền suốt buổi thi.

Không đưa mật khẩu, mã truy cập hoặc toàn bộ danh sách sinh viên vào nhật ký tích hợp. Báo cáo có dữ liệu cá nhân phải giới hạn người xem theo nhiệm vụ.

## 13. Tiêu chí chấp nhận nghiệp vụ

Các tiêu chí sau dùng dữ kiện MA, có thể chuyển thành kiểm thử khi triển khai.

| Mã | Điều kiện và hành động | Kết quả cần quan sát |
|---|---|---|
| AC01 | EDU210-01 được mở hợp lệ; yêu cầu tạo gửi lại nhiều lần | Chỉ một không gian được ánh xạ; đúng cơ sở, kỳ và lớp |
| AC02 | SV001 có REG-7201 đã xác nhận và tài khoản hợp lệ | Đúng tài khoản có quyền người học, đúng nhóm; truy ra REG-7201 |
| AC03 | SV002 không đạt tiên quyết, không có ngoại lệ | Không được cấp quyền chính thức qua luồng đăng ký |
| AC04 | SV003 trùng buổi bắt buộc và nguồn chưa duyệt ngoại lệ | Chưa có lần đăng ký xác nhận; LMS không cấp quyền học chính thức |
| AC05 | Hai người tranh suất cuối của lớp 29/30 | Chỉ người được nguồn xác nhận có quyền; không vượt sức chứa vì thứ tự LMS |
| AC06 | Người chờ được mời nhận suất nhưng chưa xác nhận | Không tự nâng thành người học chính thức |
| AC07 | Phiên bản rút học phần đến trước phiên bản xác nhận cũ | Không cấp lại quyền theo thông điệp cũ |
| AC08 | Học lại EDU210 trong kỳ mới | Có căn cứ lần học mới; không dùng điểm/bài nộp cũ như kết quả mới |
| AC09 | Chỉ có quyết định thi lại | Không tự cấp quyền toàn bộ lớp đang dạy |
| AC10 | Phúc khảo đã duyệt sửa điểm | Không mở lại quyền nộp bài; điểm cũ không ghi đè quyết định mới |
| AC11 | Công nhận EDU210 không kèm đăng ký học | Không tạo thành viên hoặc hoạt động hoàn thành giả |
| AC12 | Hai lớp dùng chung không gian; một căn cứ của sinh viên bị rút, căn cứ khác còn hiệu lực | Cập nhật nhóm/căn cứ đúng; không thu hồi mọi quyền của người đó |
| AC13 | Danh sách nguồn chỉ tải được một phần | Không diễn giải phần thiếu thành yêu cầu xóa/thu hồi |
| AC14 | Đích ngừng hoạt động rồi phục hồi | Trạng thái học vụ không bị đảo; thay đổi còn thiếu được xử lý, không tạo trùng |
| AC15 | Lớp kết thúc và hết cửa sổ 60 ngày theo MA-LMS-v2 | Quyền người học được điều chỉnh; dữ liệu không tự bị xóa |
| AC16 | Đổi tên lớp hoặc email người học | Giữ định danh, ánh xạ và lịch sử; không tạo lớp hoặc người mới |

Kết quả kiểm thử cần gồm cả bằng chứng từ nguồn và đích. Chỉ thấy thông báo “đồng bộ thành công” chưa đủ nếu quyền thực tế vẫn sai.

## Sản phẩm mẫu: hồ sơ cấp quyền rồi rút học phần

Đây là một ca độc lập dùng quy tắc MA tại mục 5. Lớp EDU210-01 đã được mở trong HK1-2027 và ánh xạ riêng tới LMS-540; không có căn cứ thành viên khác hoặc ngoại lệ truy cập cho SV001 trong không gian này. SV001 thuộc K2025, áp dụng CT-GD-K2025-v2, đã đạt EDU110, không trùng buổi bắt buộc; đăng ký hợp lệ trong sức chứa 30. Tài khoản nguồn SV001 đã liên kết tới tài khoản đích U001.

### Diễn tiến đầu-cuối và hồ sơ kết quả

1. Nguồn học vụ xác nhận REG-7201 phiên bản 4, lưu kết quả kiểm tra theo MA-DK-v3. Người học được cấp quyền tham gia theo MA-LMS-v2 khi quyết định có hiệu lực và lớp được công bố.
2. LMS áp dụng quyền người học của U001 trong LMS-540. Đối soát kiểm tra tài khoản, vai trò và căn cứ REG-7201; gửi lại phiên bản 4 không tạo thành viên thứ hai.
3. Nguồn ghi quyết định rút học phần REG-7201 phiên bản 5. LMS dừng quyền tham gia, bảo toàn bài nộp theo MA-LMS-v2; kết quả học vụ không bị đổi ngược vì thao tác LMS bị chậm.
4. Khi phiên bản 4 đến muộn sau khi phiên bản 5 đã áp dụng, quyền vẫn bị dừng. Đối soát cuối xác nhận không còn quyền tham gia từ REG-7201 và lưu lịch sử cả hai quyết định.

**Sản phẩm bàn giao hoàn chỉnh cho ca này** gồm bảng quyết định và bản ghi đối soát sau; đây là đặc tả nghiệp vụ, không phải cấu hình API của một LMS cụ thể.

| Mã | Điều kiện có thẩm quyền | Quyết định quyền tại LMS | Bằng chứng nghiệm thu |
|---|---|---|---|
| Q1 | Lớp đã mở, ánh xạ EDU210-01 → LMS-540 tồn tại | Dùng lại LMS-540; chỉ công bố theo lịch được duyệt | Một ánh xạ đang hiệu lực, đúng MA và HK1-2027 |
| Q2 | REG-7201 v4 xác nhận, tới thời điểm cấp quyền, U001 liên kết đúng | Cấp quyền người học trong LMS-540 | Quyền thực tế đúng U001, truy ra v4, MA-DK-v3 và MA-LMS-v2 |
| Q3 | Cùng REG-7201 v4 được gửi lại | Không tạo thêm thành viên hoặc căn cứ trùng | Một căn cứ v4 đã áp dụng; không tăng số quan hệ tham gia |
| Q4 | REG-7201 v5 rút học phần có hiệu lực, không còn căn cứ khác | Dừng quyền tham gia; giữ minh chứng đã nộp | Trạng thái đích đã dừng, dấu vết v5 còn lưu, bài nộp không bị xóa |
| Q5 | v4 đến sau khi v5 đã áp dụng | Không cấp lại quyền cũ | Phiên bản hiện hành của REG-7201 vẫn là v5 |
| Q6 | Khi xử lý v4 phát hiện chưa liên kết được tài khoản | Chờ xử lý định danh, chưa cấp cho tài khoản đoán theo tên | Học vụ vẫn xác nhận; lỗi định danh có người phụ trách và được đối soát sau sửa |
| Q7 | Khi xử lý v5, LMS tạm ngừng hoạt động | Ghi thu hồi chưa hoàn tất, cảnh báo và xử lý lại; không hủy quyết định rút | So sánh thời điểm hiệu lực với thời điểm đích thực thi; đóng lỗi chỉ khi quyền đã dừng |

| Đối tượng | Trạng thái nguồn cuối | Quyền dự kiến | Quyền thực tế sau xử lý | Kết luận |
|---|---|---|---|---|
| MA / HK1-2027 / EDU210-01 | Lớp đã mở, ánh xạ LMS-540 còn hiệu lực | Không tạo thêm không gian vì một sinh viên rút | Vẫn một LMS-540 | Ánh xạ lớp được giữ |
| SV001 / U001 / REG-7201 | v5 RÚT_HỌC_PHẦN | Không còn quyền tham gia từ lần đăng ký này | Quyền tham gia đã dừng | Không thiếu/thừa quyền sau đối soát |
| Bài nộp của REG-7201 | Minh chứng của lần học đã rút | Giữ theo MA-LMS-v2, không chuyển thành kết quả của lần học mới | Được bảo toàn, không mở lại quyền nộp | Đạt yêu cầu bảo toàn dữ liệu |

### Vì sao chọn thiết kế này?

- **Giữ ranh giới quyết định:** Điều kiện tiên quyết, lịch và sức chứa được xác nhận ở nguồn. Số thành viên LMS thấp hơn 30 không phải căn cứ cấp thêm suất.
- **Gắn quyền với lần đăng ký:** REG-7201 giúp phân biệt lần học hiện tại với học lại kỳ sau. Giữ v5 sau thu hồi ngăn thông điệp v4 làm sống lại quyền.
- **Tách trạng thái và minh chứng:** Lỗi áp dụng quyền không sửa tư cách học vụ; dừng tham gia cũng không xóa bài nộp. Nhờ vậy vẫn giải quyết được khiếu nại hoặc phúc khảo đúng phạm vi.
- **Kiểm tra trạng thái thực tế:** Bảng đối soát chốt bằng quyền quan sát được tại đích, không bằng thông báo đã gửi yêu cầu.

**Nhánh ngoại lệ:** Nếu v5 có hiệu lực khi LMS đang ngừng hoạt động, hồ sơ tạm ghi “đã rút ở nguồn, thu hồi chưa hoàn tất ở đích”, giữ thời điểm hiệu lực và người xử lý. Sau phục hồi, áp dụng v5, bỏ qua v4 đến muộn và đối soát lại trước khi đóng lỗi. Nếu phát hiện căn cứ hợp lệ khác trong không gian ghép thì phải tính lại quyền theo mục 4.2, không dùng kết luận “dừng mọi quyền” của ca ánh xạ riêng này.

## Bài thực hành

Các bài là các ca độc lập, không cộng dồn người học hoặc phiên bản giữa các bài. Riêng Bài 4 có các bước liên tiếp như đề nêu.

### Bài 1. Phân loại và ánh xạ theo lần học

**Đầu vào:** MA mở EDU210-01 trong HK1-2027 và EDU210-01 trong HK1-2028; hai lớp có sectionId bền vững khác nhau lần lượt là SEC27 và SEC28. Sinh viên Lan có REG-L1 xác nhận ở SEC27; học lại bằng REG-L2 xác nhận ở SEC28. EXAM-L2-1 là lần thi đầu gắn REG-L2. MA chọn mô hình mỗi lớp một không gian, không sao chép dữ liệu lần học cũ.

**Đầu ra:** Lập bảng phân loại EDU210, HK1-2027, SEC27, REG-L2, EXAM-L2-1; đề xuất hai khóa ánh xạ lớp và nêu dữ liệu nào không được mang từ REG-L1 sang REG-L2.

### Bài 2. Ngoại lệ công nhận tín chỉ và quyền giới hạn

**Đầu vào:** Ba người không có căn cứ hoặc ngoại lệ nào khác: Mai được công nhận chính EDU210, không đăng ký lớp; Nam chỉ có quyết định thi lại EDU210 tại EXAM-N2 với quyền vào không gian thi X, không có quyết định học lại; Hoa đã đạt EDU110 nhưng đang danh sách chờ EDU210-01, chưa được xác nhận. Các quyết định đều thuộc MA và áp dụng đúng chương trình của từng người.

**Đầu ra:** Lập bảng cho từng người: có cấp quyền người học trong LMS-540 không, có quyền đặc thù nào, căn cứ và phạm vi nào phải kiểm tra trước khi thực thi. Không suy quyền nộp bài thường xuyên từ quyết định thi lại.

### Bài 3. Nhiều căn cứ và thông điệp đến muộn

**Đầu vào:** Theo quyết định ghép được MA phê duyệt, lớp A và B cùng dùng LMS-600, có nhóm A và B riêng. Tài khoản U có REG-A v8 xác nhận vào A và REG-B v2 xác nhận vào B. REG-A v9 rút học phần đã có hiệu lực; sau đó REG-A v8 được gửi lại. REG-B v2 vẫn hợp lệ. Một bản chụp nguồn chỉ tải được trang đầu, thiếu B.

**Đầu ra:** Thiết kế bảng quyền cuối theo không gian và nhóm; nêu cách xử lý từng đầu vào, ít nhất ba bằng chứng đối soát và điều kiện để đóng lỗi. Không so v9 của REG-A với v2 của REG-B như hai phiên bản cùng một bản ghi.

### Bài 4. Đối soát tổng hợp và nâng danh sách chờ

Dùng toàn bộ dữ kiện MA trong mục 5. Giả định lớp EDU210-01 ánh xạ riêng tới LMS-540; EDU210-02 ánh xạ riêng tới LMS-541.

Tại thời điểm chụp đối soát:

- EDU210-01 có 30 lần đăng ký xác nhận, trong đó có An; Bình đang danh sách chờ nên không nằm trong 30 người.
- An có REG-A phiên bản 7, trạng thái XÁC_NHẬN.
- Bình có REG-B phiên bản 3, trạng thái DANH_SÁCH_CHỜ.
- Chi có tài khoản trên LMS-540 nhưng không có lần đăng ký, phân công hoặc ngoại lệ truy cập còn hiệu lực.
- Dũng đã rút học phần: REG-D phiên bản 6, trạng thái RÚT_HỌC_PHẦN. LMS từng áp dụng phiên bản 5 là XÁC_NHẬN và hiện vẫn còn quyền tham gia.
- Dũng và Chi không nằm trong 30 lần đăng ký xác nhận hiện tại. Hai mươi chín sinh viên được xác nhận ngoài An đều đã có quyền đúng.
- An chưa có quyền do ánh xạ tài khoản lỗi.
- Sau thời điểm chụp, thông điệp REG-D phiên bản 5 được gửi lại.
- Sau đó một người trong 30 sinh viên rút học hợp lệ. Theo MA-DK-v3, Bình được kiểm tra lại đủ điều kiện và nâng lên XÁC_NHẬN bằng REG-B phiên bản 4.
- Không có ngoại lệ ngầm nào khác.

Yêu cầu:

1. Tính số người có quyền tham gia thực tế tại thời điểm chụp và phân loại từng sai lệch.
2. Xác định nguồn cần kiểm tra và người chịu trách nhiệm cho mỗi sai lệch.
3. Nêu tác động của thông điệp REG-D phiên bản 5 đến muộn.
4. Mô tả khi nào Bình được vào LMS và bằng chứng cần giữ.
5. Sau khi sửa sai lệch ban đầu, xử lý người rút và cấp quyền cho Bình thành công, tính số người có quyền tham gia cuối cùng.
6. Bổ sung trường hợp An chuyển sang EDU210-02: liệt kê dữ liệu cần biết thêm trước khi quyết định chuyển bài nộp.

Không dùng số lượng LMS làm căn cứ xác nhận Bình có suất. Suất được phân bổ ở nguồn học vụ.

## Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4 sau khi tự làm</summary>

**Bài 1.** EDU210 là học phần; HK1-2027 là kỳ; SEC27 là lớp học phần; REG-L2 là lần đăng ký học lại; EXAM-L2-1 là lần thi gắn lần học đó. Dùng MA + SEC27 và MA + SEC28 làm hai khóa nguồn, mỗi khóa ánh xạ tới một không gian riêng; lưu kỳ để kiểm chứng ngữ cảnh. Không lấy tên hiển thị EDU210-01 làm khóa dùng chung. Không chép trạng thái hoàn thành, bài nộp hoặc điểm REG-L1 thành kết quả REG-L2 vì đó là hai lần học khác nhau, và đề không có quyết định bảo lưu.

**Bài 2.** Mai không có quyền người học trong LMS-540 chỉ vì đã được công nhận tín chỉ; quyết định công nhận phục vụ tích lũy, không phải đăng ký tham gia lớp. Nam chỉ nhận quyền thi theo quyết định tại X, đúng EXAM-N2, thời hạn và vai trò được duyệt; cần kiểm tra liên kết lần thi với lần học, hiệu lực quyết định và ánh xạ tài khoản trước cấp quyền, không tự cấp học lại. Hoa chưa được cấp quyền chính thức trong LMS-540 vì danh sách chờ chưa là lần đăng ký xác nhận; đạt tiên quyết mới chỉ là một điều kiện, còn phải có kết quả phân bổ suất và kiểm tra điều kiện hiện hành.

**Bài 3.** U giữ quyền người học tại LMS-600 từ REG-B v2, giữ nhóm B; chấm dứt căn cứ REG-A và quyền nhóm A theo v9. REG-A v8 đến muộn không khôi phục nhóm A. Bản chụp thiếu trang chưa chứng minh B bị rút nên không thu hồi căn cứ REG-B. Bằng chứng tối thiểu: quyết định ghép và ánh xạ nhóm; trạng thái/phiên bản từng REG; kết quả kiểm tra quyền thực tế của U tại LMS-600 và từng nhóm. Lấy lại bản nguồn đầy đủ đúng phạm vi trước khi kết luận đối soát toàn phần đã đạt. Chỉ đóng lỗi khi dữ liệu nguồn đã xác minh, nhóm A hết quyền, nhóm B và quyền còn hiệu lực được giữ đúng; giữ dấu vết v9 để chống phát lại.

**Bài 4.** Đối chiếu từng yêu cầu:

1. Tại thời điểm chụp có **31 người** có quyền: 29 người đúng, Chi và Dũng. An thiếu quyền. Vì vậy có một thiếu quyền và hai thừa quyền; không phải “thừa một người nên chỉ xóa một người”.
2. An cần sửa ánh xạ định danh rồi áp dụng REG-A phiên bản 7. Chi cần kiểm tra đầy đủ căn cứ, sau đó thu hồi quyền không có căn cứ theo quy trình. Dũng cần áp dụng phiên bản 6 và đối soát lại. Bộ phận học vụ xác nhận trạng thái nguồn; định danh xử lý tài khoản An; quản trị LMS và vận hành tích hợp xử lý quyền đích.
3. Phiên bản 5 của REG-D không được mở lại quyền sau phiên bản 6. Phải giữ được dấu vết phiên bản 6 để chống hồi sinh quyền cũ.
4. Bình chỉ được cấp quyền sau REG-B phiên bản 4 được xác nhận. Bằng chứng gồm kết quả kiểm tra điều kiện hiện tại, trạng thái và phiên bản nguồn, căn cứ chính sách, ánh xạ tài khoản, kết quả áp dụng LMS.
5. Sửa ban đầu: 31 - 2 + 1 = **30**. Người rút tiếp theo làm còn 29; Bình được xác nhận và cấp quyền làm trở lại **30**. Đây là các bước liên tiếp của cùng tình huống, không cộng chồng thành 31.
6. Cần biết quyết định chuyển và thời điểm hiệu lực; căn cứ đăng ký lớp đích; lịch và suất lớp đích; bài tập tương ứng; thang điểm, trọng số, hạn nộp; ai có quyền công nhận bài/điểm đã có; chính sách giữ minh chứng; trạng thái quyền tại cả hai không gian. Chưa đủ dữ kiện thì không tự chép bài và điểm.

</details>

## Lỗi thường gặp và cách sửa

| Lỗi hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Dùng mã EDU210 cho mọi không gian, dùng email làm định danh người | Nhầm học phần với lớp tổ chức; tên/email thay đổi gây trộn kỳ hoặc tạo người mới | Dùng định danh MA + sectionId, liên kết personId với tài khoản đích; đổi tên/email chỉ cập nhật hiển thị, không đổi căn cứ |
| Gửi toàn bộ hồ sơ cá nhân hoặc cấp quyền quản trị rộng cho giảng viên để xử lý tạm | Không giới hạn dữ liệu và vai trò theo nhiệm vụ, làm lộ hồ sơ hoặc cho phép sửa ngoài lớp | Chỉ chuyển thuộc tính cần tạo thành viên; tách quyền giảng dạy/chấm/xuất dữ liệu; ngoại lệ phải có phạm vi và ngày hết hạn |
| Cấp quyền cho danh sách chờ, để LMS xét tiên quyết hoặc tranh suất cuối | Lấy quyền đích thay cho quyết định đăng ký, có thể cấp cho người chưa hợp lệ hoặc vượt sức chứa | Nguồn kiểm tra chương trình, lịch, suất theo chính sách; chỉ cấp khi đã xác nhận, kiểm tra lại khi nâng người chờ |
| Gộp đăng ký với trạng thái đồng bộ; báo thành công chỉ vì gửi yêu cầu được nhận | Lỗi LMS bị hiểu thành chưa đăng ký, hoặc đích còn sai dù báo thành công | Giữ hai trục trạng thái; hiển thị “đã xác nhận, chờ LMS”; chỉ hoàn tất đối soát khi quyền quan sát được đúng |
| Gửi lặp tạo trùng; thông điệp cũ khôi phục quyền; xóa dấu vết khi rút | Không giữ ánh xạ, căn cứ và phiên bản theo thực thể, khiến quyền đã rút sống lại | Cùng thay đổi chỉ tạo một kết quả; lưu phiên bản rút và lịch sử; v4 đến sau v5 của cùng REG không mở quyền |
| Xóa người vì danh sách thiếu trang hoặc thu hồi cả không gian ghép khi một căn cứ mất hiệu lực | Nhầm “không thấy” với “đã rút”, hoặc nhầm một căn cứ với mọi quyền của người | Xác minh bản nguồn đầy đủ; tổng hợp các căn cứ còn hiệu lực; chỉ bỏ nhóm/căn cứ hết hạn, giữ quyền từ căn cứ khác |
| Xóa bài nộp khi rút/hủy lớp hoặc dùng hoàn thành LMS làm điểm/tín chỉ chính thức | Nhầm quyền hoạt động với lưu giữ minh chứng và thẩm quyền công nhận kết quả | Dừng/thu hẹp quyền theo chính sách nhưng giữ bài theo quy định; điểm chính thức, phúc khảo và công nhận phải có quyết định học vụ riêng |
| Áp phiên bản chính sách mới cho mọi đăng ký cũ | Không xác định phạm vi khóa, chương trình, cơ sở và chuyển tiếp, có thể thu hồi quyền hợp lệ | Lưu căn cứ đã dùng và kiểm tra quyết định chuyển tiếp; không chạy lại hàng loạt chỉ vì có phiên bản mới |

## Câu hỏi tự kiểm tra

1. Vì sao “course” trên LMS không đủ để xác định một lần học chính thức?
2. Một lần đăng ký có thể đã xác nhận nhưng đồng bộ LMS vẫn lỗi không? Tư cách học có tự mất không?
3. Vì sao phải giữ phiên bản của lần đăng ký đã rút thay vì xóa sạch bản ghi?
4. Hai hệ thống có cùng 30 thành viên đã đủ kết luận đối soát đạt chưa?
5. Khi chính sách truy cập mới được ban hành, cần biết điều gì trước khi áp cho lớp đang dạy?
6. Phúc khảo có mặc nhiên tạo lần thi mới hoặc mở quyền nộp lại bài trên LMS không?

<details>
<summary>Mở đáp án câu hỏi tự kiểm tra 1–6</summary>

1. “Course” có thể là một không gian ghép nhiều lớp hoặc chỉ một phần hoạt động. Cần xác định học phần, lớp, kỳ, người và lần đăng ký để không trộn các lần học; lần thi vẫn là đối tượng riêng.
2. Có. Quyết định học vụ và trạng thái thực thi quyền là hai trục độc lập; lỗi đích phải được xử lý/đối soát, không tự hủy đăng ký hợp lệ.
3. Phiên bản rút là bằng chứng trạng thái mới nhất và giúp chặn thông điệp xác nhận cũ. Xóa sạch căn cứ vừa mất truy vết vừa có thể làm quyền cũ sống lại.
4. Chưa. Cùng số lượng vẫn có thể thừa một người đã rút và thiếu một người đã xác nhận; còn phải so định danh, vai trò, nhóm, căn cứ và thời hạn từng quyền.
5. Cần phạm vi cơ sở, khóa/chương trình và lớp áp dụng, mốc hiệu lực, quy định chuyển tiếp và quyết định ngoại lệ còn hiệu lực. Ban hành mới không tự đồng nghĩa áp hồi tố cho mọi căn cứ cũ.
6. Không. Phúc khảo là quy trình xem xét kết quả và minh chứng; nếu cần quyền xem lại thì cấp giới hạn theo quyết định. Không suy ra một lần thi mới, quyền sửa bài hoặc quyền học lại toàn bộ.

</details>

## Checklist nghiệm thu

- [ ] Kiểm tra ánh xạ theo định danh cơ sở, lớp và kỳ; đổi tên lớp hoặc email không tạo bản ghi mới.
- [ ] Truy được từ quyền người học tới lần đăng ký, chương trình theo khóa và phiên bản chính sách/ngoại lệ có hiệu lực.
- [ ] Xác nhận nguồn học vụ kiểm tra tiên quyết, trùng lịch và suất cuối; danh sách chờ chưa được cấp quyền chính thức.
- [ ] Gửi lại cùng thay đổi không tăng số không gian, tài khoản hoặc quan hệ tham gia.
- [ ] Thử thông điệp xác nhận cũ đến sau rút; quyền không được khôi phục và phiên bản rút vẫn truy vết được.
- [ ] Kiểm tra không gian ghép: mất một căn cứ chỉ làm mất nhóm/quyền tương ứng khi căn cứ khác còn hiệu lực.
- [ ] Xác minh nguồn đầy đủ đúng phạm vi trước thu hồi hàng loạt; bản thiếu trang được giữ ở trạng thái cần xử lý.
- [ ] Học lại dùng lần đăng ký mới; thi lại, phúc khảo và công nhận tín chỉ không tự tạo quyền học toàn bộ hoặc kết quả giả.
- [ ] Rút/hủy/kết thúc lớp điều chỉnh đúng thời hạn quyền, không tự xóa bài nộp và minh chứng phải giữ.
- [ ] Đối soát quyền thực tế theo người, vai trò, nhóm và thời hạn; lỗi cấp/thu hồi có người phụ trách và bằng chứng sau sửa.
- [ ] Giới hạn dữ liệu đồng bộ và quyền người xem báo cáo; không ghi mật khẩu hay toàn bộ hồ sơ vào nhật ký.
- [ ] Kiểm tra quy định chuyển tiếp trước áp chính sách mới; quyết định học vụ không bị đảo vì lỗi tích hợp.

## 16. Kết luận

Đồng bộ lớp học phần sang LMS là việc thực thi các quyết định học vụ lên môi trường học tập trực tuyến. Thiết kế đúng cần bảo toàn định danh lớp, kỳ, người học, lần đăng ký và căn cứ chính sách.

Ba câu hỏi phải trả lời được cho mỗi quyền truy cập là:

1. **Vì quyết định học vụ hoặc ngoại lệ nào mà người này có quyền?**
2. **Quyền đó có phạm vi và thời hạn gì theo chính sách của cơ sở đào tạo?**
3. **Có bằng chứng nào cho thấy LMS đã áp dụng đúng trạng thái mới nhất?**

Khi ba câu trả lời rõ ràng, các tình huống tiên quyết, trùng lịch, tranh suất, danh sách chờ, học lại, phúc khảo và công nhận tín chỉ mới được phản ánh nhất quán, thay vì bị biến thành những thao tác thêm hoặc xóa thành viên rời rạc.

## Tài liệu tham khảo

- **1EdTech — OneRoster Specification**: [Trang chính thức 1EdTech](https://www.1edtech.org/). Tra cứu chuẩn trao đổi người dùng, lớp và quan hệ tham gia; kiểm tra phạm vi áp dụng, phiên bản và ánh xạ với mô hình học vụ của cơ sở, không coi chuẩn trao đổi là quy chế phân bổ suất.
- **1EdTech — Edu-API Specification**: [Trang chính thức 1EdTech](https://www.1edtech.org/). Tra cứu mô hình và hợp đồng trao đổi dữ liệu giáo dục đại học khi phân tích liên thông học vụ với nền tảng học tập; đối chiếu đúng đối tượng học phần, lớp tổ chức và quan hệ tham gia.
- **MoodleDocs — Enrolments, Roles and permissions**: [Tài liệu Moodle chính thức](https://docs.moodle.org/). Tra cứu cách một LMS quản lý ghi danh, vai trò và trạng thái tham gia để kiểm chứng khả năng thực thi chính sách; cấu hình sản phẩm không thay thế quyết định học vụ có thẩm quyền.

