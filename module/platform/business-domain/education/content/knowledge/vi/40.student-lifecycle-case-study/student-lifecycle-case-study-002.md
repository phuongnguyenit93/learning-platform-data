# Nhập học SV0241 và gán chương trình CT2024 trong kỳ 2026-1

> **Trọng tâm bài học:** Thiết lập quan hệ nhập học và chương trình áp dụng của đúng SV0241 mà không biến dữ kiện còn thiếu thành một quyết định đã hoàn tất. **Nguyên tắc cốt lõi:** Mỗi kết luận phải gắn với căn cứ, phạm vi và hiệu lực đã được xác minh; gán CT2024 không tự tạo kết quả HP101 hay quyền chiếm chỗ CSDL.

## Mục tiêu học tập

Bài thực hành thuộc chương **Thực hành xuyên suốt** của module **BUSINESS_DOMAIN_EDUCATION**. Trọng tâm là điểm chuyển từ một hồ sơ đầu vào sang tư cách sinh viên có chương trình đào tạo áp dụng, để những bước đăng ký học phần và xét kết quả sau này dùng đúng căn cứ.

Sau bài này, người học cần:

- Phân biệt quyết định nhập học, hồ sơ sinh viên, chương trình áp dụng theo khóa và tình trạng học tập trong một kỳ.
- Đề xuất cách gán CT2024 cho SV0241 có căn cứ, có hiệu lực và có lịch sử.
- Xác định khi nào đủ dữ kiện để xác nhận nhập học, khi nào chỉ được lưu hồ sơ chờ bổ sung.
- Truy vết từ quy tắc tiên quyết HP101 về đúng chương trình và chính sách của Trường Minh Sơn.
- Kiểm chứng việc xử lý lặp, gán sai chương trình và sửa thông tin mà không làm sai các quyết định học vụ đã phát sinh.

Kiến thức BA cơ bản đã có trong module BUSINESS_ANALYSIS. Bài này đi thẳng vào đối tượng, quyết định và bằng chứng của nghiệp vụ giáo dục, không nhắc lại quy trình thu thập yêu cầu chung.

> **Giới hạn áp dụng:** Trường Minh Sơn và bộ chính sách HV-2026.1 là dữ liệu giả lập để học. Không dùng các quy tắc trong bài làm quy định chung cho mọi cơ sở đào tạo. Tên các trạng thái xử lý dưới đây là mô hình đề xuất cho bài tập, không phải trích dẫn một quy chế đã ban hành.

## 2. Đề thực hành: dữ kiện và phần còn thiếu

Mã tình huống xuyên suốt: **hoc-phan-csdl**. Trong bài này chỉ sử dụng nhánh chuẩn bị hồ sơ SV0241 trước đăng ký học phần.

### 2.1. Dữ kiện đã có

| Nội dung | Giá trị hoặc ràng buộc được giao |
|---|---|
| Cơ sở đào tạo | Trường Minh Sơn |
| Chính sách học vụ của tình huống | HV-2026.1, giả lập |
| Kỳ học đang xét | 2026-1 |
| Múi giờ nghiệp vụ | UTC+7 |
| Sinh viên cần xử lý | SV0241 |
| Chương trình cần gán | CT2024 |
| Điều kiện tiên quyết liên quan đến đăng ký CSDL | SV0241 theo CT2024 phải đạt HP101 |
| Tình trạng công nợ trong các ca đăng ký đã cho | SV0241 không nợ; dữ kiện này không thay thế việc kiểm tra hồ sơ nhập học |

**CT2024 là mã chương trình trong đề.** Không tự suy ra mã khóa tuyển sinh, năm nhập học hoặc phiên bản chi tiết của chương trình chỉ từ chuỗi “2024”. Khi áp dụng chương trình theo khóa, phải có bản ghi xác định khóa và căn cứ ánh xạ khóa đó sang CT2024.

Quy tắc “phải đạt HP101” cũng **không phải bằng chứng SV0241 đã đạt HP101**. Đây là yêu cầu để kiểm tra ở bước học vụ liên quan.

### 2.2. Chưa được cung cấp

Đề không cung cấp kết luận trúng tuyển, danh mục hồ sơ bắt buộc, kết quả đối chiếu giấy tờ, quyết định tiếp nhận, mã khóa tuyển sinh, văn bản ánh xạ khóa với CT2024, thời gian hiệu lực chi tiết của chương trình hoặc người có thẩm quyền duyệt nhập học.

Vì vậy, bài tập không yêu cầu kết luận rằng SV0241 **đã đủ điều kiện nhập học thực tế**. Người học phải:

1. Lập được hồ sơ đích và xác định các bằng chứng cần bổ sung.
2. Thiết kế nhánh xác nhận có điều kiện sau khi các bằng chứng được xác minh.
3. Chỉ ra rằng với dữ kiện hiện có, chưa được ghi nhận một quyết định nhập học hoàn tất.

Không tự điền “đã kiểm tra” vào một mục còn thiếu. Nếu triển khai tại một cơ sở thật, các mục bắt buộc và thẩm quyền phải lấy từ chính sách tuyển sinh, nhập học và đào tạo có hiệu lực của cơ sở đó; chỉ mã HV-2026.1 chưa đủ chứng minh nội dung từng điều khoản.

### 2.3. Sản phẩm người học cần nộp

- Một phiếu xác định dữ kiện đã có, dữ kiện còn thiếu và đơn vị cần xác minh.
- Một hồ sơ nhập học dự kiến của SV0241, liên kết với bản gán CT2024 và kỳ 2026-1.
- Luồng xử lý bình thường và các nhánh chặn xác nhận.
- Một bảng quyết định gán chương trình và một bộ ca kiểm thử.
- Phần giải thích tác động của việc gán nhầm chương trình đến xét tiên quyết HP101.

Hãy làm các sản phẩm trên trước khi đọc phần tự đối chiếu ở cuối bài.

## 3. Các đối tượng không được gộp làm một

### 3.1. Từ nhập học đến đăng ký học phần

| Đối tượng | Câu hỏi nghiệp vụ mà nó trả lời | Không được hiểu thành |
|---|---|---|
| Hồ sơ tiếp nhận/nhập học | Cơ sở đã tiếp nhận ai, theo căn cứ nào, đã kiểm tra đến đâu? | Một tài khoản đăng nhập được tạo thành công |
| Hồ sơ sinh viên SV0241 | Ai là người học được quản lý, với định danh nào? | Mọi chương trình mà người đó có thể theo học |
| Bản gán chương trình | CT2024 áp dụng cho SV0241 trong phạm vi đào tạo nào, từ khi nào, dựa trên khóa và quyết định nào? | Chỉ một nhãn CT2024 trên màn hình |
| Tình trạng học tập trong kỳ | SV0241 có tình trạng gì trong kỳ 2026-1 theo quyết định liên quan? | Đã đăng ký tất cả học phần của kỳ |
| Học phần | Đơn vị kiến thức trong chương trình, chẳng hạn CSDL hoặc HP101 | Một lớp có giảng viên, lịch và sĩ số cụ thể |
| Lớp học phần | Một lần tổ chức dạy học phần, chẳng hạn CSDL-261-01 | Bản thân học phần CSDL |
| Lần đăng ký | Một yêu cầu hoặc kết quả đăng ký của một sinh viên vào một lớp học phần | Tư cách sinh viên sau nhập học |
| Lần thi | Một cơ hội dự thi được quản lý theo quy định học vụ | Lần đăng ký học phần hoặc một lần nhập học |

Kỳ **2026-1** là kỳ học trong tình huống, không tự đồng nghĩa với khóa tuyển sinh của SV0241. Việc nhập học trong kỳ này cũng không tự tạo lần thi.

### 3.2. Điểm kiểm soát quan trọng

Sau khi được nhập học hợp lệ và gán CT2024, SV0241 mới có căn cứ chương trình để các bước sau xét điều kiện học tập. Tuy nhiên:

- Chưa có kết quả HP101 thì chưa được tự đánh dấu tiên quyết “đạt”.
- Chưa có yêu cầu đăng ký lớp thì chưa có quyền chiếm chỗ của lớp.
- Không nợ không có nghĩa là đã nộp đủ mọi khoản hoặc đủ hồ sơ nhập học.
- Tài khoản học tập được mở không thay thế quyết định nhập học.
- Một chương trình hợp lệ không tự chứng minh sinh viên được phép học trong mọi kỳ.

Việc tách các đối tượng giúp truy ra đúng nguyên nhân khi một sinh viên bị chặn đăng ký: sai chương trình, thiếu kết quả tiên quyết, tình trạng học tập không phù hợp hoặc điều kiện khác ở bước đăng ký. Không nên gom tất cả thành lỗi “chưa nhập học”.

## 4. Hồ sơ đích và căn cứ áp dụng CT2024

### 4.1. Phiếu hồ sơ dự kiến

Dưới đây là biểu mẫu nghiệp vụ cho tình huống, chưa phải hồ sơ đã được duyệt:

| Nhóm | Thông tin cần quản lý | Giá trị trong bài |
|---|---|---|
| Định danh | Cơ sở và mã sinh viên | Trường Minh Sơn / SV0241 |
| Đầu vào | Tham chiếu hồ sơ tiếp nhận hoặc quyết định nguồn | Chưa được cung cấp |
| Khóa | Mã khóa tuyển sinh và bằng chứng xác định khóa | Chưa được cung cấp |
| Chương trình | Mã chương trình mục tiêu | CT2024 |
| Bản áp dụng | Tham chiếu bản chương trình đã được phê duyệt, phạm vi và thời gian áp dụng | Cần xác minh |
| Ánh xạ theo khóa | Quyết định hoặc bản ghi quy định khóa của SV0241 dùng CT2024 | Cần xác minh |
| Chính sách | Mã và điều khoản làm căn cứ cho từng quyết định | HV-2026.1; nội dung điều khoản cần đối chiếu |
| Kỳ | Kỳ tiếp nhận/tình trạng học tập đang xét | 2026-1 |
| Hiệu lực | Thời điểm bắt đầu có hiệu lực của quyết định | Chưa được cung cấp, ghi theo UTC+7 khi xác định |
| Duyệt | Người duyệt, vai trò, thời điểm, tham chiếu quyết định | Chưa được cung cấp |
| Theo dõi | Trạng thái xử lý, lý do chờ, chứng cứ và lịch sử thay đổi | Đề xuất khởi tạo ở “Chờ xác minh” |

Không cần sao chép mọi giấy tờ cá nhân vào từng bản ghi gán chương trình. Có thể lưu tham chiếu tới hồ sơ được kiểm soát quyền truy cập, kèm kết quả xác minh và người chịu trách nhiệm.

### 4.2. Ba căn cứ phải đi cùng nhau

Một bản gán có thể giải thích được phải nối được ba mắt xích:

1. **Đúng người và đúng phạm vi đào tạo:** SV0241 tại Trường Minh Sơn, không nhầm với một hồ sơ trùng tên hoặc một chương trình thứ hai.
2. **Đúng chương trình theo khóa:** có căn cứ khóa của SV0241 thuộc phạm vi áp dụng của CT2024; không chọn chương trình chỉ vì đó là bản đang mở trên màn hình.
3. **Đúng hiệu lực và chính sách:** bản chương trình được phê duyệt và quyết định nhập học/gán chương trình có hiệu lực ở thời điểm đang xét.

Cơ sở có thể quản lý nhiều chương trình đồng thời cho một người học. Bài tập này chỉ xử lý **một bản gán chính trong phạm vi đang xét của SV0241**. Không biến yêu cầu tránh gán trùng trong phạm vi đó thành lệnh cấm học song ngành hoặc học nhiều chương trình ở mọi cơ sở.

### 4.3. Chương trình và chính sách là hai trục khác nhau

- **CT2024** xác định chương trình áp dụng, từ đó tra các yêu cầu như học phần và tiên quyết.
- **HV-2026.1** là mã chính sách học vụ của tình huống, dùng cùng điều khoản và phạm vi hiệu lực tương ứng.
- Phiên bản chương trình chi tiết, nếu cơ sở quản lý riêng, phải được tham chiếu rõ; không tự tạo một phiên bản mới từ tên CT2024.
- Một thay đổi chính sách trong tương lai không tự chuyển SV0241 sang chương trình mới.
- Một sửa đổi chương trình không được tự động hồi tố mọi quyết định đăng ký đã có.

Nếu phát hiện CT2024 không phù hợp với khóa sau khi đã có giao dịch học vụ, phải xác định đó là **sửa dữ liệu gán nhầm** hay **chuyển chương trình được phê duyệt**. Hai loại việc này cần căn cứ và cách đánh giá ảnh hưởng khác nhau.

## 5. Luồng xử lý nhập học có kiểm soát

```mermaid
flowchart TD
    A["Tiếp nhận yêu cầu SV0241 tại Minh Sơn"] --> B["Đối chiếu định danh và kết quả yêu cầu đã có"]
    B --> C{"Cùng yêu cầu đã hoàn tất?"}
    C -->|Đã có| D["Trả đúng kết quả đã lưu, không tạo thêm"]
    C -->|Chưa có| E["Xác minh tiếp nhận, khóa và chính sách"]
    E --> F{"Căn cứ đủ, hợp lệ và khớp CT2024?"}
    F -->|Thiếu hoặc mâu thuẫn| G["Giữ chờ xác minh, ghi chủ xử lý và lý do"]
    G -->|Có căn cứ bổ sung| E
    F -->|Đã khớp| H["Kiểm bản chương trình và hiệu lực áp dụng"]
    H --> I["Xác định tình trạng kỳ 2026-1 riêng"]
    I --> J{"Người duyệt có thẩm quyền?"}
    J -->|Chưa có| K["Giữ chờ duyệt, không tự xác nhận"]
    J -->|Có| L["Lưu quyết định và bản gán bắt buộc nhất quán"]
    L --> M{"Đã lưu đủ trạng thái đích?"}
    M -->|Chưa đủ hoặc gián đoạn| B
    M -->|Đủ| N["Trả kết quả nhập học, giữ lịch sử và phạm vi"]
```

Sơ đồ là mô hình kiểm soát của bài, không thay quy trình tổ chức cụ thể của cơ sở. Bước N chưa xét đăng ký CSDL; điểm HP101, lịch học, chỗ còn lại và lần thi thuộc các quyết định sau.

### Bước 1. Xác định đúng hồ sơ

Tìm SV0241 theo định danh trong phạm vi Trường Minh Sơn. Nếu đã tồn tại hồ sơ nhập học hoặc bản gán cùng phạm vi, đối chiếu thay vì tạo thêm một sinh viên mới.

Cần biết yêu cầu đang được gửi lần đầu, gửi lại sau lỗi hay là yêu cầu thay đổi có chủ đích. Một lần bấm lại “Xác nhận” không được làm phát sinh hai quyết định nhập học.

### Bước 2. Đối chiếu căn cứ tiếp nhận

Kiểm tra những điều kiện nhập học mà cơ sở quy định là bắt buộc tại thời điểm tiếp nhận. Với mỗi điều kiện, hồ sơ cần cho biết:

- Điều khoản và phiên bản quy định áp dụng.
- Chứng cứ nguồn, kết quả và thời điểm xác minh.
- Người hoặc đơn vị có thẩm quyền xác nhận.
- Cách xử lý khi thiếu, hết hiệu lực hoặc mâu thuẫn.

Bài không có đủ chứng cứ này nên kết quả hiện tại là **Chờ xác minh**, không phải “Đã nhập học”. Cũng không được kết luận “Không đủ điều kiện” chỉ vì dữ liệu chưa được cung cấp cho bài tập; thiếu thông tin và có bằng chứng không đạt là hai tình trạng khác nhau.

### Bước 3. Đối chiếu khóa và CT2024

Xác minh mã khóa của SV0241 và căn cứ khóa đó áp dụng CT2024. Kiểm tra bản chương trình, phạm vi áp dụng và thời gian hiệu lực.

Nếu người thao tác chọn nhầm chương trình hoặc căn cứ ánh xạ mâu thuẫn với yêu cầu CT2024, chặn xác nhận và đưa hồ sơ về bước làm rõ. Không tự thay bằng CT2025 hoặc “chương trình mới nhất”.

### Bước 4. Gắn kỳ 2026-1 đúng ý nghĩa

Ghi nhận kỳ 2026-1 là kỳ đang xét trong hồ sơ. Nếu cơ sở yêu cầu thêm quyết định kích hoạt tình trạng học tập theo kỳ, kiểm tra quyết định đó riêng.

Không suy ra ngày bắt đầu và kết thúc kỳ từ mã kỳ. Các giới hạn thời gian như đợt tiếp nhận hoặc khoảng được phép thao tác phải lấy từ cấu hình/quyết định đã được phê duyệt.

### Bước 5. Xác nhận sau khi đủ căn cứ

Nhánh thành công chỉ được thực hiện khi các mục bắt buộc đã được xác minh và người duyệt có đúng thẩm quyền theo quy định của Trường Minh Sơn.

Trước khi hoàn tất, hệ thống phải bảo đảm trạng thái đích nhất quán: quyết định nhập học hợp lệ liên kết được với bản gán CT2024 đã được chấp thuận trong phạm vi đang xét. Không hiển thị “Hoàn tất” khi bản gán bắt buộc còn thiếu hoặc chưa được lưu.

Đây là yêu cầu nhất quán của ca thực hành, không bắt buộc mọi cơ sở phải nhập học và gán chương trình trong cùng một thao tác màn hình.

### Bước 6. Lưu bằng chứng và trả kết quả

Kết quả cần phân biệt:

- Hồ sơ đang chờ xác minh điều gì.
- Đã xác nhận nhập học theo quyết định nào.
- CT2024 được áp dụng từ thời điểm nào, dựa trên căn cứ nào.
- Kỳ 2026-1 có tình trạng học tập ra sao.
- Những bước học vụ nào **chưa** được thực hiện, như xét HP101 hoặc đăng ký CSDL.

Chỉ gửi kết quả “Đã nhập học” hoặc thông tin tương đương sau khi trạng thái đích đã lưu thành công. Nếu xử lý bị gián đoạn, tra lại kết quả đã lưu trước khi cho phép thử lại.

## 6. Bảng quyết định cho ca SV0241

Bảng này là công cụ tự kiểm tra phương án, không thay thế nội dung quy chế của cơ sở.

| Tình trạng quan sát được | Xử lý phù hợp | Trạng thái/kết quả phải tránh |
|---|---|---|
| Chưa có căn cứ xác minh hồ sơ tiếp nhận | Lưu hồ sơ chờ, nêu rõ mục cần xác minh | Tự đánh dấu đã nhập học |
| Có hồ sơ tiếp nhận nhưng chưa biết khóa hoặc thiếu căn cứ ánh xạ CT2024 | Chặn xác nhận bản gán có hiệu lực; yêu cầu làm rõ nguồn | Suy khóa từ tên CT2024 |
| Khóa đã xác minh nhưng nguồn ánh xạ không khớp CT2024 | Đưa xung đột về đơn vị có thẩm quyền | Âm thầm chọn CT2025 |
| Đủ căn cứ nhập học, ánh xạ CT2024 hợp lệ, hiệu lực phù hợp, đúng thẩm quyền | Cho phép đi theo nhánh xác nhận | Tạo kèm đăng ký CSDL mà không có yêu cầu |
| Cùng một yêu cầu đã hoàn tất, người dùng gửi lại | Trả về kết quả đã có hoặc thông báo đã xử lý | Tạo bản gán hiệu lực thứ hai |
| Một yêu cầu mới muốn thay chương trình sau khi đã xác nhận | Xử lý như thay đổi cần căn cứ, kiểm tra ảnh hưởng | Ghi đè CT2024 và xóa lịch sử |
| Đã nhập học và gán CT2024, chưa có chứng cứ đạt HP101 | Giữ nguyên hồ sơ nhập học; xét tiên quyết ở bước đăng ký bằng dữ liệu kết quả phù hợp | Hủy nhập học chỉ vì chưa đạt tiên quyết CSDL |

Tách thiếu chứng cứ, chứng cứ không hợp lệ và kết quả xác minh không đạt giúp thông báo đúng việc cần làm. Một thông báo chung “Sai dữ liệu sinh viên” không đủ cho người phụ trách biết phải kiểm tra lại nguồn nào.

## 7. Dòng thời gian và sửa sai

### 7.1. Phân biệt thời điểm ghi nhận và thời điểm hiệu lực

Có ít nhất hai câu hỏi khác nhau:

- Người phụ trách đã ghi nhận hoặc duyệt thay đổi khi nào?
- Quyết định đó có hiệu lực học vụ từ khi nào?

Bài chưa cho thời điểm cụ thể nên không tự gán ngày giờ. Khi thu thập được, ghi rõ UTC+7 theo bối cảnh Trường Minh Sơn. Nếu hai thời điểm khác nhau, phải lưu cả hai cùng căn cứ, không thay giờ hệ thống để tạo cảm giác giao dịch đã diễn ra trước đó.

Nếu một quyết định nhập học được nhập muộn, việc cho phép hiệu lực trước thời điểm nhập liệu phải dựa trên quyết định có thẩm quyền. Không tự hồi tố quyền đăng ký hay kết quả xét điều kiện.

### 7.2. Hai loại thay đổi chương trình

| Loại thay đổi | Ví dụ trong phạm vi bài | Cách phân tích |
|---|---|---|
| Sửa sai dữ liệu | Người thao tác đã chọn nhầm mã chương trình so với quyết định nguồn | Xác minh nguồn đúng, lưu lý do sửa, người duyệt và đánh giá các giao dịch đã dùng bản gán sai |
| Thay đổi học vụ có chủ đích | Có quyết định hợp lệ chuyển SV0241 khỏi CT2024 | Xác định hiệu lực mới, yêu cầu chuyển đổi kết quả và các quyền/nghĩa vụ phát sinh theo quy định cụ thể |

Không mặc định hai thay đổi có cùng hiệu lực hoặc cùng cách bảo lưu kết quả. Không xóa bản gán cũ chỉ để màn hình còn một dòng đẹp mắt.

Những quyết định có thể cần rà soát sau khi sửa gán chương trình gồm xét tiên quyết, đăng ký học phần, công nhận tín chỉ và kiểm tra hoàn thành chương trình. Rà soát không đồng nghĩa tự hủy hoặc tự chấp nhận toàn bộ; phải xác định từng quyết định bị ảnh hưởng và căn cứ xử lý.

## 8. Kiểm chứng bằng điều kiện HP101

Bản gán CT2024 có giá trị vì nó dẫn đến cách xét học vụ cụ thể, không chỉ để phân loại sinh viên trong báo cáo.

Đối với SV0241, tình huống yêu cầu **phải đạt HP101** khi xét đăng ký CSDL. Chuỗi truy vết cần có:

1. SV0241 được gán CT2024 theo một căn cứ hợp lệ.
2. Tra đúng bản chương trình và yêu cầu tiên quyết áp dụng cho ca đăng ký.
3. Tìm kết quả HP101 hợp lệ của đúng SV0241, kèm trạng thái và hiệu lực.
4. Kết luận riêng về tiên quyết ở thời điểm nộp yêu cầu đăng ký.
5. Tiếp tục xét các điều kiện đăng ký khác; đạt tiên quyết chưa đủ để bảo đảm có chỗ.

Không tự kết luận SV0241 đạt HP101 từ mã CT2024. Không sao chép quy tắc của sinh viên chương trình khác. Trong bộ tình huống, SV0242 theo CT2025 có quy tắc chấp nhận tương đương đã được duyệt; chi tiết đó không phải sự cho phép áp dụng tương đương cho SV0241.

Đặc biệt, một hồ sơ nhập học được xác nhận **không tự cấp chỗ CSDL-261-01**, không đưa SV0241 vào danh sách chờ và không tạo lần thi. Tranh suất cuối, mời người chờ và xung đột lịch là các quyết định của bước đăng ký lớp, không giải quyết bằng cách sửa nhãn chương trình.

Những dữ liệu như học lại, phúc khảo và công nhận tín chỉ cũng phải gắn với đúng chương trình, kết quả có hiệu lực và phiên bản chính sách. Bài này chỉ tạo căn cứ để các bước đó tra cứu, không thực hiện các ca học vụ độc lập hoặc cộng dồn chúng vào hồ sơ nhập học.

## 9. Bộ ca kiểm thử người học cần thiết kế

Mỗi ca kiểm thử là một trạng thái đầu vào riêng. Không lấy kết quả của ca trước làm dữ liệu ca sau nếu chưa nêu rõ.

| Mã ca | Đầu vào hoặc sự kiện | Kết quả cần kiểm chứng |
|---|---|---|
| NH-01 | Chỉ có đúng dữ kiện đã cho trong đề | Hồ sơ SV0241/CT2024/2026-1 ở trạng thái chờ xác minh; không khẳng định đã nhập học |
| NH-02 | Bổ sung đầy đủ chứng cứ bắt buộc hợp lệ, ánh xạ khóa sang CT2024 và đúng thẩm quyền | Xác nhận được nhánh nhập học và bản gán có hiệu lực; truy được nguồn, người duyệt và thời điểm |
| NH-03 | Hồ sơ tiếp nhận hợp lệ nhưng chưa xác định khóa | Không xác nhận bản gán theo khóa bằng suy đoán từ CT2024 |
| NH-04 | Chọn CT2025 trong khi căn cứ đã xác minh chỉ định CT2024 | Chặn xung đột; không âm thầm thay chương trình |
| NH-05 | Bản chương trình hoặc quyết định nguồn không có hiệu lực tại thời điểm đang xét | Không tự dùng bản mới nhất; yêu cầu làm rõ căn cứ áp dụng |
| NH-06 | Cùng yêu cầu xác nhận gửi hai lần | Không tạo hai hồ sơ nhập học hoặc hai bản gán hiệu lực trong cùng phạm vi |
| NH-07 | Bị gián đoạn sau khi lưu nhưng trước khi người dùng thấy kết quả | Tra được giao dịch đã hoàn tất; thử lại không nhân đôi |
| NH-08 | Cố hoàn tất khi phần bản gán bắt buộc chưa được lưu | Không trả thông báo hoàn tất; trạng thái xử lý cho biết phần còn thiếu |
| NH-09 | Đã gán CT2024, chưa có kết quả HP101 | Không đánh dấu đạt tiên quyết; không tự tạo đăng ký CSDL; hồ sơ nhập học không bị hủy tùy tiện |
| NH-10 | Có yêu cầu sửa bản gán sau khi đã có quyết định đăng ký dùng bản cũ | Có lịch sử, lý do, thẩm quyền và danh sách quyết định cần đánh giá ảnh hưởng; không ghi đè mất dấu |
| NH-11 | Một người khác trùng tên SV0241 nhưng khác định danh | Không gộp hồ sơ dựa vào tên; không gán chương trình cho nhầm người |
| NH-12 | Người thao tác có quyền nhập liệu nhưng không có quyền duyệt theo quy định đã xác minh | Lưu dự thảo/chờ duyệt; không tự chuyển thành đã nhập học |

Trong NH-02, “bổ sung đầy đủ” là giả thiết của ca kiểm thử, không phải một dữ kiện mới về SV0241 trong đề gốc. Khi chạy thử trên hệ thống thật, phải thay cụm này bằng danh mục chứng cứ cụ thể của cơ sở.

Đối với mỗi ca, người học nên chỉ ra cả trạng thái nhìn thấy và dấu vết cần tra lại. Ví dụ, NH-06 không chỉ kiểm tra thông báo “đã xử lý”, mà còn kiểm tra không phát sinh thêm quyết định nhập học và bản gán có hiệu lực trùng trong cùng phạm vi.

## Sản phẩm mẫu: phiếu NH-SV0241-01 và kết quả bàn giao

Phiếu NH-SV0241-01 là sản phẩm phân tích cho đúng dữ kiện `hoc-phan-csdl`, không phải số quyết định nhập học thật. Kịch bản bắt đầu khi tiếp nhận yêu cầu gán CT2024 trong kỳ 2026-1, đi qua kiểm tra chứng cứ và kết thúc ở một kết quả có thể bàn giao. Với đầu vào hiện có, kết thúc đúng là **chờ xác minh**, không phải giả định đã có giấy tờ hoặc phê duyệt.

| Thành phần phiếu NH-SV0241-01 | Kết quả phải ghi được từ bộ đầu vào |
|---|---|
| Định danh và phạm vi | Trường Minh Sơn; SV0241; phạm vi chương trình đang xét; kỳ 2026-1; UTC+7 |
| Chương trình đề nghị | CT2024; chưa kết luận mã khóa hoặc phiên bản chi tiết từ tên mã |
| Chính sách liên quan | HV-2026.1 là mã giả lập; còn phải xác minh điều khoản nhập học và phạm vi áp dụng |
| Bằng chứng đã biết | SV0241 theo CT2024 phải đạt HP101 ở bước đăng ký CSDL; không nợ trong các ca đăng ký đã cho |
| Nhóm chứng cứ còn thiếu | Tiếp nhận hợp lệ; khóa và căn cứ ánh xạ CT2024; bản áp dụng/hiệu lực; thẩm quyền duyệt; tình trạng kỳ nếu cơ sở yêu cầu |
| Kết luận nhập học hiện tại | Chờ xác minh, chưa có quyết định nhập học được chứng minh bởi đề |
| Kết luận gán chương trình hiện tại | CT2024 là mục tiêu cần xác nhận; chưa tạo thêm bản gán có hiệu lực chỉ vì có mã trên màn hình |
| Việc cần bàn giao | Bộ phận tiếp nhận xác minh đầu vào; đơn vị quản lý đào tạo xác minh khóa/chương trình/hiệu lực; người có thẩm quyền duyệt theo phân công thật |
| Kết quả học vụ không được tạo kèm | Không ghi HP101 đã đạt, không đăng ký hoặc giữ chỗ CSDL-261-01, không tạo lần thi |
| Dấu vết cần giữ | Yêu cầu gốc, từng kết quả xác minh, căn cứ nguồn, người thực hiện, hai loại thời điểm và quan hệ giữa các bản xử lý |

**Đi từ tiếp nhận đến kết thúc:** người xử lý tìm đúng hồ sơ SV0241, đối chiếu yêu cầu đã xử lý để tránh tạo trùng, lập phiếu còn thiếu và giao từng nhóm chứng cứ cho đúng đầu mối. Người nhận phiếu biết hồ sơ đang chờ điều gì và không thông báo đã nhập học. Mỗi bằng chứng bổ sung được đối chiếu với bản đang xử lý trước khi chuyển tiếp, thay vì cứ có tài liệu mới là đổi nhãn thành hoàn tất.

**Nhánh xác nhận có điều kiện của NH-02.** Đây là một ca kiểm thử độc lập bổ sung giả thiết, không bổ sung sự kiện cho đề gốc. Nếu đã xác minh đủ căn cứ tiếp nhận, khóa thực của SV0241, ánh xạ hợp lệ sang CT2024, bản chương trình/hiệu lực và thẩm quyền thì kết quả đích cần gồm quyết định nhập học có nguồn, bản gán CT2024 đã lưu, phạm vi kỳ 2026-1 được xác định và thông tin người duyệt/thời điểm. Chỉ khi các thành phần bắt buộc ấy cùng nhất quán mới trả thông báo hoàn tất; tài liệu thật nào chưa có thì không tự tạo số hoặc thời điểm để lấp chỗ trống.

Ba lựa chọn thiết kế của phiếu:

1. **Giữ mã chương trình, khóa và kỳ thành các trường khác nhau.** Không suy khóa từ CT2024 hoặc năm nhập học từ 2026-1, nên có thể chỉ đúng chứng cứ còn thiếu thay vì gán nhầm một thế hệ chương trình.
2. **Tách kết luận hiện tại khỏi nhánh kiểm thử được giả định đủ chứng cứ.** Nhờ vậy phiếu giải quyết hết tình huống đầu vào nhưng không biến một Acceptance Criterion thành bằng chứng SV0241 đã nhập học ngoài thực tế.
3. **Lưu quyết định nhập học và bản gán theo cùng phạm vi có truy vết.** Có thể trả lại kết quả cũ khi yêu cầu lặp, đồng thời vẫn theo dõi được việc sửa bản gán hoặc thay đổi học vụ có thẩm quyền mà không xóa lịch sử.

**Ngoại lệ phải chặn:** nếu quyết định nguồn chỉ định CT2024 nhưng màn hình chọn CT2025, giữ kết quả chờ xử lý xung đột, không tạo bản gán có hiệu lực. Nếu người dùng chưa thấy thông báo vì gián đoạn sau lưu, tra quyết định và bản gán đã tồn tại trước khi thử lại; thiếu một phần trạng thái đích thì không báo hoàn tất. Không dùng sửa CT2024 thành CT2025 để hợp thức hóa kết quả tương đương HP101 hoặc giải quyết chỗ CSDL trong một ca đăng ký khác.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa có thể kiểm chứng |
|---|---|---|
| Tạo tài khoản xong là thông báo đã nhập học | Tài khoản là khả năng truy cập, chưa chứng minh quyết định tiếp nhận và chương trình | Kiểm căn cứ tiếp nhận, người duyệt và bản gán bắt buộc đã lưu; thiếu thì giữ chờ xác minh |
| Lấy chuỗi CT2024 làm mã khóa tuyển sinh | Nhầm mã chương trình với thuộc tính khóa; có thể áp sai phạm vi | Yêu cầu bằng chứng khóa và ánh xạ khóa sang CT2024, không tự điền năm |
| Thấy CT2025 mới hơn nên tự thay CT2024 | Chương trình mới không tự có hiệu lực cho người học cũ; quy tắc HP101 có thể bị đổi sai | Đối chiếu quyết định nguồn và chương trình áp dụng, chặn xung đột hoặc mở luồng thay đổi có thẩm quyền |
| Không nợ học phí nên bỏ qua hồ sơ nhập học | Một điều kiện tài chính bị dùng thay cho căn cứ tuyển sinh, tiếp nhận và thẩm quyền | Ghi dữ kiện công nợ đúng phạm vi đã biết; kiểm chứng riêng từng nhóm hồ sơ bắt buộc |
| Gán CT2024 đồng thời đánh dấu HP101 đạt và giữ chỗ CSDL | Nhầm quan hệ chương trình với kết quả học phần và lần đăng ký; có thể tạo quyền học không có căn cứ | Chỉ lưu kết quả nhập học/gán chương trình, để bước đăng ký kiểm tiên quyết, lịch và chỗ độc lập |
| Bấm lại sau gián đoạn là tạo quyết định thứ hai | Không tra trạng thái đã lưu, làm trùng quyết định hoặc bản gán hiệu lực | Đối chiếu cùng yêu cầu, đúng người và phạm vi; trả kết quả đã có hoặc tiếp tục phần chưa hoàn tất theo quy trình |
| Sửa bản gán bằng cách ghi đè và lùi ngày nhập liệu | Mất lý do thay đổi và dấu vết các quyết định đăng ký dùng bản cũ | Giữ lịch sử, ngày ghi nhận thật, hiệu lực theo căn cứ; xác định sửa sai hay thay đổi học vụ và đánh giá tác động trước áp dụng |

## Bài thực hành

Các bài dưới đây là **bốn ca độc lập** cùng bối cảnh Minh Sơn, không cộng dồn dữ liệu hoặc kết quả giữa các ca A/B/C đăng ký CSDL. Nhánh nào bổ sung giả thiết đều nêu rõ, không được ghi ngược thành sự kiện của đề gốc.

### Bài 1. Chốt kết quả bằng đúng dữ kiện hiện có

Chỉ dùng dữ kiện gốc: SV0241, CT2024, kỳ 2026-1, HV-2026.1, UTC+7 và không nợ trong các ca đăng ký; chưa có căn cứ tiếp nhận, khóa, ánh xạ chương trình, hiệu lực hay người duyệt. Hãy lập phiếu tối thiểu gồm kết luận nhập học, kết luận bản gán, ba nhóm bằng chứng cần bổ sung và hai quyết định học vụ tuyệt đối chưa được tạo. Giải thích vì sao không chọn nhãn “không đủ điều kiện” hoặc “đã nhập học”.

### Bài 2. Đủ hồ sơ nhưng chương trình trên màn hình bị chọn sai

Ca độc lập giả định toàn bộ chứng cứ tiếp nhận và khóa đã được xác minh hợp lệ; quyết định nguồn có hiệu lực chỉ định CT2024 cho đúng SV0241 và người thao tác có quyền nhập liệu. Màn hình đang chọn CT2025; chưa có quyết định chuyển chương trình, chưa duyệt hoặc lưu bản gán mới.

Hãy viết ít nhất ba tiêu chí Given–When–Then cho việc phát hiện sai, sửa lựa chọn theo nguồn và giới hạn quyền nhập liệu so với duyệt. Nêu kết quả nào được lưu ở từng bước và vì sao không dùng quy tắc tương đương HP101 của CT2025.

### Bài 3. Gián đoạn ở hai thời điểm khác nhau

Hai nhánh kiểm thử độc lập bổ sung đủ căn cứ hợp lệ cho SV0241/CT2024/2026-1 và đúng người duyệt. Trong nhánh 3A, quyết định nhập học và bản gán bắt buộc đã lưu nhất quán, nhưng thông báo hoàn tất chưa đến người dùng; người dùng gửi lại cùng yêu cầu. Trong nhánh 3B, chỉ có bằng chứng quyết định đã lưu, chưa có bản gán bắt buộc; quy trình không cho coi trạng thái đó là hoàn tất.

Lập bảng gồm kết luận quan sát được, hành động khi thử lại và bằng chứng cần tra cho từng nhánh. Chỉ ra hai tiêu chí nghiệm thu để không sinh quyết định trùng và không báo thành công một phần.

### Bài 4. Thiết kế sửa bản gán sau khi đã có giao dịch học vụ

Ca độc lập: SV0241 đã có kết quả nhập học và bản gán CT2024 được lưu, một yêu cầu đăng ký CSDL đã dùng bản gán đó để xét điều kiện. Đơn vị có thẩm quyền tiếp nhận phản ánh bản gán có khả năng sai nhưng chưa kết luận nguồn đúng; không có quyết định chuyển sang CT2025 hoặc kết luận xử lý đăng ký.

Hãy thiết kế bốn bước rà soát từ lúc nhận phản ánh đến khi có kết luận sửa hoặc giữ nguyên. Sản phẩm phải chỉ rõ bản cũ, nguồn cần xác minh, người có thẩm quyền, các quyết định học vụ cần đánh giá và trạng thái không được tự thay đổi. Không giả định phản ánh đã chứng minh CT2024 sai hoặc đã cho phép hủy đăng ký.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Bài 1:** nhập học chờ xác minh; CT2024 là chương trình đề nghị chưa có căn cứ xác nhận bản gán hiệu lực. Ba nhóm cần bổ sung là căn cứ tiếp nhận; khóa/ánh xạ/bản chương trình và hiệu lực; thẩm quyền duyệt cùng tình trạng theo kỳ nếu quy định yêu cầu. Không tạo kết quả HP101 đạt hoặc đăng ký/giữ chỗ CSDL. Chưa đủ dữ kiện không chứng minh hồ sơ đã đạt, cũng không phải chứng cứ không đạt, nên hai nhãn cực đoan đều sai.
2. **Bài 2:** (a) **Given** nguồn chỉ định CT2024, **When** màn hình chọn CT2025, **Then** chặn xác nhận và lưu lý do xung đột, không tạo bản gán có hiệu lực. (b) **Given** lựa chọn đã sửa thành CT2024 và các chứng cứ đã khớp, **When** người nhập liệu lưu, **Then** chỉ lưu dự thảo hoặc chờ duyệt theo quyền, không dùng quyền nhập để thay dấu duyệt. (c) **Given** người được phân quyền duyệt đã kiểm đủ nguồn/hiệu lực, **When** xác nhận hợp lệ, **Then** kết quả hoàn tất phải truy được quyết định, bản gán đã lưu và người duyệt. Chưa có người có quyền duyệt thì dừng ở chờ duyệt; CT2025 không phải chương trình áp dụng nên quy tắc tương đương của nó không được dùng cho SV0241.
3. **Bài 3:** 3A có trạng thái đích nhất quán, nên tra cùng yêu cầu và trả đúng kết quả đã lưu, không tạo thêm quyết định/bản gán. 3B chưa hoàn tất, phải giữ trạng thái xử lý phần gán còn thiếu và xử lý theo quy trình nhất quán của cơ sở, không báo thành công hoặc tự tạo một quyết định nhập học khác. Hai tiêu chí là: gửi lại yêu cầu đã hoàn tất vẫn chỉ có cùng tập kết quả hiệu lực; gửi lại nhánh thiếu bản gán không trả nhãn hoàn tất trước khi kiểm được toàn bộ trạng thái đích. Cả hai phải tra định danh, phạm vi, quyết định và bản gán, không chỉ nội dung thông báo.
4. **Bài 4:** (1) Giữ bản CT2024 cũ và phản ánh, định danh đúng yêu cầu/đăng ký đã dùng nó; không kết luận sai ngay. (2) Yêu cầu đầu mối có thẩm quyền đối chiếu hồ sơ tiếp nhận, khóa, chương trình nguồn và hiệu lực. (3) Nếu có sai, phân loại sửa dữ liệu với chuyển chương trình, lập phương án có lý do/hiệu lực và chỉ rõ kết quả xét tiên quyết, đăng ký, quyền học liên quan; nếu nguồn vẫn đúng thì ghi kết luận giữ nguyên cùng căn cứ. (4) Trình xác nhận phương án, lưu bản mới có liên kết lịch sử và xử lý từng tác động theo quyết định được duyệt. Phản ánh không tự đổi CT2024 sang CT2025, không tự công nhận HP101, hủy nhập học hoặc hủy đăng ký; các kết luận ấy cần căn cứ riêng.

</details>

## Câu hỏi tự kiểm tra

1. Có thể xác nhận SV0241 đã nhập học ngay bằng dữ kiện gốc chưa, và vì sao?
2. Bản ghi đích cần mô tả những liên kết và căn cứ nào trước, sau xác minh?
3. Nếu đã đủ căn cứ nhập học nhưng HP101 chưa đạt thì phải chặn quyết định nào?
4. Gán CT2024 xong có được dùng quy tắc tương đương của CT2025 cho SV0241 không?
5. Ngày nhập liệu và thời điểm hiệu lực khác nhau thì cần giữ thông tin gì, không được làm gì?
6. Bài làm cần chứng minh những điều gì để xác nhận mô hình nhập học đã đủ chặt?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

### Đáp án 1. Kết luận hiện tại

**Chưa.** Dữ kiện xác định được sinh viên mục tiêu, cơ sở, chương trình mục tiêu, kỳ học, múi giờ và yêu cầu HP101 cho bước đăng ký. Chưa có đủ căn cứ tiếp nhận, xác định khóa, ánh xạ chương trình, hiệu lực và thẩm quyền để kết luận nhập học hoàn tất.

Kết quả đúng của bước chuẩn bị là một hồ sơ **Chờ xác minh** có danh sách thiếu rõ ràng, không phải một quyết định từ chối vĩnh viễn.

### Đáp án 2. Bản ghi đích

Mô tả tối thiểu:

> Hồ sơ SV0241 tại Trường Minh Sơn được đề nghị gán CT2024 trong phạm vi đào tạo đang xét, liên hệ kỳ 2026-1. Cần xác minh hồ sơ tiếp nhận, khóa, căn cứ ánh xạ khóa với chương trình, bản áp dụng, hiệu lực và thẩm quyền trước khi xác nhận. Các quyết định học vụ sử dụng chính sách giả lập HV-2026.1 phải truy được điều khoản và phạm vi áp dụng.

Sau khi đủ chứng cứ, kết quả xác nhận cần bổ sung tham chiếu quyết định, người duyệt, thời điểm ghi nhận, thời điểm hiệu lực và bản gán chương trình. Không điền các giá trị này bằng phỏng đoán.

### Đáp án 3. Phạm vi của điều kiện HP101

Phải xác định HP101 đang là điều kiện của **quyết định nào**. Dữ kiện của bài nêu nó là điều kiện tiên quyết khi xét đăng ký CSDL, không nêu là điều kiện nhập học. Vì vậy không được tự thêm HP101 thành điều kiện nhập học.

Một sinh viên có thể có hồ sơ nhập học hợp lệ nhưng chưa đủ điều kiện đăng ký một học phần cụ thể. Ở bước đăng ký, kết quả HP101 phải được kiểm tra riêng theo CT2024 và thời điểm xét.

### Đáp án 4. Chương trình áp dụng

Không có căn cứ để làm vậy. Cần tra đúng yêu cầu của chương trình áp dụng cho SV0241. Quy tắc tương đương dành cho SV0242/CT2025 trong bối cảnh chung không tự lan sang SV0241/CT2024.

Nếu phát sinh đề nghị công nhận tương đương cho SV0241, đó là một yêu cầu học vụ riêng, cần đúng thẩm quyền, phạm vi và hiệu lực trước khi dùng để xét điều kiện.

### Đáp án 5. Hai loại thời điểm

Giữ thời điểm ghi nhận thực tế, thời điểm có hiệu lực theo quyết định được chấp thuận và nguồn/thẩm quyền cho sự khác nhau, cùng múi giờ UTC+7. Không thay giờ hệ thống hoặc ghi lùi lịch sử để làm như hồ sơ đã được xử lý trước đó; nhập học có hiệu lực không tự hồi tố quyền đăng ký CSDL đã xét.

### Đáp án 6. Bằng chứng hoàn thành bài

Bài làm đạt mục tiêu khi người học chứng minh được:

- Không dùng dữ kiện thiếu làm kết luận đã nhập học.
- Có căn cứ gắn SV0241 với CT2024 theo khóa, thay vì suy khóa từ tên chương trình.
- Phân biệt chương trình, chính sách HV-2026.1 và kỳ 2026-1.
- Mô tả được nhánh thành công sau xác minh cùng các nhánh bị chặn.
- Không nhân đôi hồ sơ khi thao tác lặp và không xóa lịch sử khi sửa sai.
- Không nhầm nhập học với lần đăng ký học phần hoặc lần thi.
- Truy được yêu cầu HP101 về đúng SV0241/CT2024 mà không áp dụng nhầm quy tắc của chương trình khác.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Hồ sơ chọn đúng Trường Minh Sơn, SV0241 và phạm vi chương trình, không gộp người trùng tên.
- [ ] CT2024 được giữ là chương trình mục tiêu; khóa tuyển sinh và bản áp dụng có chứng cứ riêng, không suy từ mã.
- [ ] Kỳ 2026-1 được phân biệt với khóa và thời hạn đào tạo; UTC+7 được dùng cho dữ liệu thời gian đã xác minh.
- [ ] Các nhóm chứng cứ tiếp nhận, ánh xạ chương trình, hiệu lực và thẩm quyền được kiểm riêng, có đầu mối bổ sung.
- [ ] Chỉ dữ kiện hiện có dẫn tới chờ xác minh, không tự kết luận đủ hoặc không đủ điều kiện nhập học.
- [ ] Nhánh xác nhận kiểm đúng người có quyền duyệt, quyết định nguồn và bản gán bắt buộc đã lưu.
- [ ] Yêu cầu gửi lại hoặc gián đoạn không tạo quyết định hay bản gán hiệu lực thứ hai trong cùng phạm vi.
- [ ] Xung đột CT2024/CT2025 bị chặn và có lý do, không dùng chương trình mới để hợp thức hóa tiên quyết.
- [ ] Thời điểm ghi nhận và hiệu lực được giữ riêng theo chứng cứ, không sửa mất lịch sử.
- [ ] Sửa sai bản gán và chuyển chương trình được phân loại, có đánh giá tác động tới các quyết định học vụ liên quan.
- [ ] Nhập học không tự chứng minh HP101 đã đạt, không giữ chỗ CSDL-261-01, không đưa vào danh sách chờ hoặc tạo lần thi.
- [ ] Phiếu bàn giao đủ căn cứ nhưng không sao chép giấy tờ cá nhân ra ngoài phạm vi được phép.

**Kết luận:** Giá trị của một hồ sơ nhập học không nằm ở nhãn “Đã nhập học”, mà ở khả năng giải thích đúng người học được tiếp nhận theo căn cứ nào, chương trình nào áp dụng và từ khi nào. Với SV0241, chuẩn bị đúng mối liên kết với CT2024 là điều kiện để các bước học vụ sau ra quyết định có căn cứ, nhưng không thay thế việc xét từng quyền học tập.

## Tài liệu tham khảo

Các nguồn hỗ trợ tra khung đào tạo, chương trình và dấu vết dữ liệu. Chúng không xác nhận SV0241 đã nhập học và không biến quy chế HV-2026.1 giả lập thành quy định chung. Khi triển khai phải kiểm tra văn bản sửa đổi, thay thế, điều khoản chuyển tiếp và quy định của đúng cơ sở, khóa, thời điểm.

1. **Bộ Giáo dục và Đào tạo, Thông tư 56/2026/TT-BGDĐT, Ban hành Quy chế đào tạo trình độ đại học.** Tra khung đào tạo và trách nhiệm cụ thể hóa quy định của cơ sở để xác định căn cứ cho tình trạng học tập, chương trình và các quyết định học vụ; không lấy mã kỳ làm bằng chứng nhập học. [Hồ sơ văn bản trên Cổng Chính phủ](https://vanban.chinhphu.vn/?classid=1&docid=219044&orggroupid=4&pageid=27160).
2. **Bộ Giáo dục và Đào tạo, Thông tư 17/2021/TT-BGDĐT về chuẩn chương trình đào tạo; xây dựng, thẩm định và ban hành chương trình đào tạo các trình độ của giáo dục đại học.** Tra căn cứ xây dựng, ban hành và phạm vi chương trình để xác minh đúng bản áp dụng, thay vì chọn mã mới nhất trên màn hình. [Hồ sơ văn bản trên Cổng Chính phủ](https://vanban.chinhphu.vn/?docid=203478&pageid=27160).
3. **W3C, PROV-Overview, tổng quan họ tài liệu PROV.** Tra khái niệm nguồn dữ liệu, hoạt động tạo/thay đổi và chủ thể chịu trách nhiệm để thiết kế liên kết giữa yêu cầu, quyết định và bản gán; đây là hướng dẫn mô hình hóa dấu vết, không thay thẩm quyền nhập học. [Tài liệu chính thức W3C](https://www.w3.org/TR/prov-overview/).

