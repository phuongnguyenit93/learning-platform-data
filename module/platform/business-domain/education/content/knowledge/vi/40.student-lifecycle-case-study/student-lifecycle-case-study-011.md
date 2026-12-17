# Phân biệt lần thi được hoãn, lịch thi bù và lần thi lại theo quy chế HV-2026.1

> **Trọng tâm bài học:** Đối chiếu căn cứ hoãn, quyền thi và lịch tổ chức trước khi ghi nhận một lần thi hoặc kết quả học vụ. **Nguyên tắc cốt lõi:** Tạo lịch bù hay điều chỉnh điểm không tự tạo một lần thi mới, còn mọi quyền thi lại và tác động tích lũy phải được xét trên chính sách cùng nguồn kết quả có hiệu lực.

## Mục tiêu học tập

- Phân biệt quyết định hoãn, phân công lịch thi bù và quyết định cho thi lại của đúng lần đăng ký.
- Thiết kế quan hệ truy vết để thay lịch mà không tự tăng số lần thi đã sử dụng.
- Áp dụng ngưỡng 5,0 và phân loại kết quả chưa có, kết quả không đạt và kết quả sau phúc khảo.
- Xác định các hồ sơ phụ thuộc cần rà soát khi điểm 4,8 được thay bằng 5,2 mà không cộng lặp 3 tín chỉ CSDL.
- Xây dựng tiêu chí nghiệm thu cho hồ sơ thiếu căn cứ, thông báo lặp và thay đổi kết quả có hiệu lực.

## 1. Bài toán nghiệp vụ cần giải quyết

Trong quản lý đào tạo, một dòng “sinh viên chưa thi” có thể biểu thị nhiều tình huống khác nhau: đang chờ quyết định hoãn, đã được hoãn nhưng chưa xếp lịch thi bù, đã thi nhưng chưa có điểm, hoặc đã không đạt và đang chờ xét thi lại. Nếu gom các trường hợp này thành “chưa đạt”, hệ thống dễ tiêu nhầm lượt thi, tạo nhầm nghĩa vụ thi lại hoặc đưa sinh viên vào danh sách học lại khi chưa có kết quả.

Bài thuộc chương **Thực hành xuyên suốt** của module **BUSINESS_DOMAIN_EDUCATION**, tập trung vào tổ chức thi và các tác động đến quản lý điểm, quyền học lại, hồ sơ tích lũy của sinh viên. Những kiến thức BA nền tảng không được trình bày lại. Người học cần phân tích được:

- Quyết định hoãn tác động đến lần thi và quyền dự thi như thế nào.
- Một lịch thi bù thực hiện lần thi nào, thay vì mặc định tạo lần thi mới.
- Khi nào có căn cứ xét thi lại và thông tin nào còn phải xác minh.
- Kết quả phúc khảo làm thay đổi các quyết định học vụ phụ thuộc ra sao.
- Chứng cứ cần có để giải thích lịch sử xử lý cho sinh viên và phòng đào tạo.

## 2. Phạm vi chính sách và dữ kiện dùng trong bài

### 2.1. Nguồn quy tắc của tình huống

Đây là dữ liệu học tập của **Trường Minh Sơn**, sử dụng **quy chế giả lập HV-2026.1**, trong kỳ học **2026-1**, múi giờ **UTC+7**. Không áp dụng các kết luận của bài cho cơ sở đào tạo khác hoặc cho một phiên bản quy chế khác.

Các quy tắc đã được cung cấp:

| Nội dung | Dữ kiện dùng để phân tích |
|---|---|
| Hoãn thi | Hoãn được duyệt chưa tiêu lần thi |
| Thi bù | Thi bù khác thi lại |
| Ngưỡng đạt | Kết quả được xét đạt từ 5,0 |
| Phúc khảo | Kết quả 4,8 được phúc khảo thành 5,2 thì đạt |
| Hệ quả phúc khảo | Cập nhật quyền học lại và điểm tích lũy theo kết quả mới |

HV-2026.1 trong bài không cung cấp toàn bộ quy chế. Chưa có dữ liệu về số lần thi tối đa, hạn nộp đơn, thẩm quyền phê duyệt, lệ phí, thời hạn bảo lưu quyền thi, công thức điểm học phần, quy tắc chọn điểm hoặc cách tính điểm trung bình tích lũy. Không tự bổ sung những nội dung này thành quy định của Trường Minh Sơn.

Các mã trạng thái và mã bản ghi ở phần sau là cách biểu diễn đề xuất cho bài tập, không phải các điều khoản được trích từ một văn bản quy chế thật.

### 2.2. Các đối tượng không được gộp

Bối cảnh chung có học phần **CSDL**, lớp học phần **CSDL-261-01**, kỳ **2026-1**. Hai sinh viên trong tình huống xuyên suốt là **SV0241** theo chương trình **CT2024** và **SV0242** theo **CT2025**.

| Khái niệm | Ý nghĩa trong bài | Sai lầm cần tránh |
|---|---|---|
| Học phần | Đơn vị kiến thức CSDL trong chương trình | Đồng nhất với một lớp mở trong một kỳ |
| Lớp học phần | CSDL-261-01, một đợt tổ chức giảng dạy cụ thể | Cho rằng mọi người học CSDL cùng một lịch thi |
| Kỳ học | 2026-1, ngữ cảnh của lần tổ chức đào tạo | Đổi kỳ hiển thị rồi làm mất quyền thi đang chờ |
| Lần đăng ký | Hồ sơ một sinh viên đăng ký một lớp học phần | Dùng mã học phần làm khóa cho toàn bộ lịch sử của sinh viên |
| Lần thi | Một cơ hội thi cần được theo dõi riêng cho lần đăng ký phù hợp | Tăng số thứ tự chỉ vì đổi lịch |
| Lịch thi | Sự kiện tổ chức với ngày, giờ, địa điểm và danh sách dự thi | Dùng lịch thi thay cho hồ sơ quyền dự thi |
| Kết quả/phúc khảo | Kết quả và quyết định điều chỉnh có lịch sử | Ghi đè điểm cũ mà không còn chứng cứ |

CT2024 yêu cầu SV0241 đạt HP101; CT2025 chấp nhận HP101 tương đương đã được duyệt cho SV0242. Đây là căn cứ của bài toán đăng ký học phần, không tự động chứng minh một người đủ điều kiện dự thi. Khi chuyển sang quy trình thi, vẫn cần xác nhận đúng lần đăng ký hợp lệ và các điều kiện dự thi do chính sách áp dụng quy định.

Bài này không yêu cầu giải lại việc tranh chỗ, danh sách chờ hay học phí. Trong các nhánh thi dưới đây, giả định lần đăng ký CSDL đang được phân tích đã hợp lệ. Không cộng dồn dữ liệu của những ca độc lập để tạo ra một lịch sử giả.

## 3. Tách ba loại quyết định

### 3.1. Quyết định hoãn

Hoãn thi là quyết định cho phép chưa thực hiện việc thi ở lịch ban đầu. Theo dữ kiện HV-2026.1, **hoãn đã được duyệt chưa tiêu lần thi**. Do đó, tại thời điểm này:

- Không sinh điểm không đạt chỉ vì không xuất hiện ở lịch ban đầu.
- Không coi việc chưa thi là đã sử dụng một cơ hội thi.
- Phải giữ được căn cứ quyền thi còn chờ thực hiện.
- Có thể cần xếp lịch thi bù, nhưng quyết định hoãn không tự nó chứa đầy đủ lịch thi mới.

Cần phân biệt đơn xin hoãn với quyết định chấp thuận. Một đơn đang chờ duyệt chưa đủ căn cứ để áp dụng quy tắc “hoãn được duyệt chưa tiêu lần thi”. Nếu sinh viên vắng khi đơn còn chờ xử lý, phải chuyển hồ sơ sang quy trình xác minh; dữ kiện bài chưa đủ để kết luận vắng có phép, cho điểm 0 hay tiêu lần thi.

### 3.2. Quyết định xếp lịch thi bù

Thi bù là hoạt động tổ chức cho phần thi đang cần được thực hiện bù. Với nhánh **hoãn được duyệt** trong bài này, lịch thi bù phải truy ngược được về quyền thi chưa sử dụng và lần đăng ký gốc.

Lịch thi bù mới có thể tạo thêm một bản ghi lịch và một liên kết phân công dự thi. Việc đó không phải căn cứ độc lập để tăng số lần thi đã sử dụng. Nếu lịch thi bù bị đổi phòng hoặc đổi giờ, hệ thống cần lưu thay đổi lịch; không tự chuyển người học sang “thi lại”.

Một đợt thi có thể được tổ chức chung về hậu cần, nhưng từng sinh viên vẫn có căn cứ dự thi riêng. Tên đợt thi hoặc phòng thi giống nhau không chứng minh họ cùng loại lần thi.

### 3.3. Quyết định cho thi lại

Thi lại cần căn cứ về một lần thi trước đã có kết quả không đạt hoặc một điều kiện khác được chính sách quy định rõ. Trong phạm vi dữ kiện bài, kết quả dưới 5,0 là căn cứ về không đạt, nhưng **không đủ để tự suy ra toàn bộ quyền thi lại**.

Phải tách hai câu hỏi:

1. Sinh viên đã có kết quả không đạt hay chưa?
2. Theo đúng phiên bản chính sách và hồ sơ hiện tại, sinh viên có được đăng ký thi lại không?

Số lần tối đa, điều kiện, lệ phí và quy trình phê duyệt chưa được cung cấp. Vì vậy, đầu ra an toàn là “cần xét điều kiện thi lại” khi có kết quả không đạt, thay vì tự động cho phép hoặc từ chối. Thi lại cũng không đồng nhất với **học lại**: việc phải học lại cả học phần là một quyết định học vụ khác cần căn cứ riêng.

## 4. Mô hình hồ sơ phục vụ truy vết

### 4.1. Các nhóm dữ liệu tối thiểu

Phòng đào tạo cần giải thích được vì sao một người có tên trong một lịch thi mà chưa bị tính là đã sử dụng thêm lần thi. Có thể biểu diễn hồ sơ bằng các nhóm sau:

| Nhóm hồ sơ | Dữ liệu cần có | Mục đích |
|---|---|---|
| Ngữ cảnh áp dụng | Trường Minh Sơn, HV-2026.1, kỳ 2026-1, chương trình của sinh viên | Không áp nhầm quy tắc giữa cơ sở, khóa hoặc phiên bản |
| Lần đăng ký | Sinh viên, học phần, lớp học phần, kỳ, mã lần đăng ký | Gắn thi và kết quả vào đúng hoạt động học |
| Quyền/lần thi | Mã nhận diện, loại căn cứ, trạng thái thực hiện, trạng thái sử dụng lần thi | Tách quyền dự thi khỏi lịch tổ chức |
| Đơn và quyết định hoãn | Người đề nghị, thời điểm, tình trạng duyệt, quyết định và phạm vi được duyệt | Chứng minh vì sao chưa tiêu lần thi |
| Lịch và phân công thi | Mã lịch, thời điểm UTC+7, quan hệ với lịch cũ, người được xếp | Cho phép đổi lịch mà không mất căn cứ |
| Kết quả | Giá trị điểm, trạng thái kết quả, phiên bản hiệu lực, nguồn xác nhận | Xác định đạt/chưa đạt đúng dữ liệu |
| Phúc khảo | Kết quả trước, kết quả sau, quyết định, thời điểm có hiệu lực | Sửa hệ quả học vụ có kiểm soát |

Không nhất thiết phải triển khai mỗi nhóm thành một bảng dữ liệu riêng. Yêu cầu nghiệp vụ quan trọng là giữ được quan hệ và lịch sử.

### 4.2. Không dùng một bộ đếm duy nhất

Ba con số dễ bị nhầm cần được báo cáo tách nhau:

- **Số lịch từng được phân công:** có thể tăng khi lịch thay đổi hoặc tổ chức bù.
- **Số lần thực sự dự thi:** phản ánh hoạt động đã xảy ra, còn cần đối chiếu biên bản.
- **Số lần thi đã sử dụng theo chính sách:** phụ thuộc quy tắc tính lần thi có hiệu lực.

Ví dụ, sinh viên được phân công lịch ban đầu rồi được hoãn hợp lệ và xếp một lịch bù có thể xuất hiện ở hai bản ghi phân công. Tại thời điểm đã duyệt hoãn nhưng chưa thi bù, không vì có hai bản ghi đó mà kết luận sinh viên đã dùng hai lần thi.

Sau khi dự thi và có kết quả được xác nhận, việc ghi nhận lần thi đã sử dụng phải dựa trên sự kiện và quy tắc đã xác định. Dữ kiện “hoãn được duyệt chưa tiêu lần thi” không phải lý do để giữ bộ đếm bằng 0 mãi sau khi sinh viên đã thi.

### 4.3. Sơ đồ quyết định cho nhánh đã được duyệt

```mermaid
flowchart TD
    A["Xác nhận lần đăng ký và quyền thi"] --> B["Đối chiếu quyết định hoãn và phạm vi"]
    B --> C{"Đã có căn cứ hoãn được duyệt?"}
    C -->|Chưa rõ| D["Chờ xác minh, không tự chốt vắng hoặc điểm 0"]
    C -->|Đã duyệt| E["Giữ quyền thi chờ thực hiện, chưa tiêu lần vì hoãn"]
    E --> F["Kiểm tra và phân công lịch bù"]
    F --> G{"Lịch bù đã diễn ra?"}
    G -->|Chưa| H["Theo dõi hoặc đổi phân công, không tăng lần thi"]
    H --> F
    G -->|Đã diễn ra| I["Xác nhận dự thi và kết quả của quyền thi gốc"]
    I --> J{"Đã có kết quả xét đạt hợp lệ?"}
    J -->|Chưa| K["Chờ xác nhận, không thay điểm trống bằng 0"]
    J -->|Đã có| L{"Kết quả được xét từ 5,0?"}
    L -->|Có| M["Ghi nhận đạt và rà soát phần tích lũy"]
    L -->|Không| N["Xét điều kiện thi lại hoặc học lại theo quy tắc"]
    I --> O["Tiếp nhận phúc khảo có hiệu lực nếu phát sinh"]
    O --> P["Giữ lần thi, thay phiên bản kết quả và xét lại hệ quả"]
    P --> L
```

Sơ đồ không bao quát vắng không phép, hủy bài, kỷ luật hoặc quá hạn bảo lưu. Không gán các trường hợp chưa có quy tắc vào nhánh đã được duyệt.

## 5. Các điểm kiểm soát theo tiến trình

### 5.1. Khi tiếp nhận và duyệt hoãn

Trước khi ghi nhận “hoãn được duyệt”, cần xác nhận:

1. Đúng sinh viên và đúng lần đăng ký đang có quyền dự thi.
2. Quyết định liên quan đến lịch nào, phần thi nào.
3. Quyết định do chủ thể có thẩm quyền theo HV-2026.1 đưa ra.
4. Trạng thái và thời điểm có hiệu lực đã rõ, không chỉ có tệp đính kèm chưa được xét.
5. Hồ sơ không bị áp dụng nhầm sang lần đăng ký học lại hoặc kỳ khác.

Nếu danh sách điểm danh ban đầu ghi vắng trước khi quyết định được cập nhật, cần xử lý đối chiếu bằng lịch sử quyết định và quy tắc hiệu lực. Không xóa biên bản gốc để làm hồ sơ trông như không có vướng mắc.

### 5.2. Khi lập lịch thi bù

Cần kiểm tra lại quyền thi còn hiệu lực, tình trạng lần đăng ký và xung đột lịch theo chính sách áp dụng. Không lấy việc đủ điều kiện đăng ký học phần từ đầu kỳ làm bảo đảm rằng mọi điều kiện dự thi hiện tại vẫn đúng.

Lịch bù cần thể hiện quan hệ với phần thi được hoãn. Nếu sinh viên đã có kết quả cho cùng quyền thi, một yêu cầu xếp lịch bù lặp lại không được tự tạo thêm cơ hội thi mới. Trường hợp trùng lịch hoặc quyền thi không rõ phải được xử lý trước khi chốt danh sách, không đổi loại sang thi lại để vượt qua bước kiểm tra.

### 5.3. Khi nhận và công bố kết quả

Cần xác định điểm đang nhập là điểm bài thi, điểm thành phần hay kết quả dùng để xét đạt. Bài không cung cấp công thức tổng hợp; không được lấy mọi điểm thi cuối kỳ để thay cho điểm học phần.

Trong các câu hỏi số liệu dưới đây, **4,8 và 5,2 là kết quả dùng để xét đạt**, không yêu cầu tính trọng số điểm thành phần. Ngưỡng được cung cấp là 5,0, vì vậy 5,0 thuộc phía đạt.

Chưa có điểm khác với không đạt. Chưa thi vì hoãn đã duyệt cũng khác với đã thi và nhận điểm dưới ngưỡng.

## 6. Phúc khảo và hệ quả dây chuyền

### 6.1. Chuyển từ 4,8 sang 5,2

Giả sử một lần thi đã có kết quả xét đạt 4,8. Theo ngưỡng của bài, kết quả này là không đạt. Khi quyết định phúc khảo có hiệu lực đưa kết quả thành 5,2, kết quả xét đạt trở thành đạt.

Đây là điều chỉnh kết quả của lần thi đã có, không phải:

- Một lần thi bù vừa diễn ra.
- Một lần thi lại mới.
- Một lần đăng ký học phần khác.
- Một lý do để xóa dấu vết kết quả 4,8 và các quyết định trước đó.

Hồ sơ phải cho thấy kết quả cũ, kết quả thay thế, căn cứ điều chỉnh và kết quả nào đang có hiệu lực. Không lấy thời điểm nhân viên mở màn hình làm thời điểm có hiệu lực của quyết định.

### 6.2. Cập nhật quyền học lại và điểm tích lũy

Khi 5,2 đã có hiệu lực, các đánh giá phụ thuộc vào việc “chưa đạt CSDL” phải được xét lại:

| Đối tượng phụ thuộc | Việc cần làm | Điều không được tự suy ra |
|---|---|---|
| Trạng thái đạt CSDL | Chuyển sang đạt theo kết quả xét đạt mới | Có thêm một lần thi |
| Quyền/nhu cầu học lại | Đánh giá lại nhánh phát sinh do không đạt | Mọi hình thức học cải thiện đều bị cấm |
| Hồ sơ thi lại đang chờ | Kiểm tra và xử lý theo quy tắc khi căn cứ không đạt không còn | Tự hủy mọi đăng ký hoặc thu/hoàn phí chưa có chính sách |
| Hồ sơ tích lũy | Cập nhật kết quả được công nhận và tính lại phần bị ảnh hưởng | Biết ngay điểm trung bình tích lũy khi chưa có công thức và toàn bộ điểm |
| Điều kiện học phần tiếp theo | Xét lại nếu điều kiện phụ thuộc việc đạt CSDL | Tự đăng ký lớp tiếp theo cho sinh viên |
| Đối chiếu, thông báo | Ghi nhận các quyết định đã được cập nhật hoặc còn chờ xử lý | Chỉ thay số trên một màn hình là hoàn tất |

Học phần CSDL trong bối cảnh là **3 tín chỉ**. Nếu đây là kết quả hợp lệ được công nhận của học phần và chưa được tính trước đó, hồ sơ tích lũy phải phản ánh đúng 3 tín chỉ đạt này. Không cộng thêm 3 tín chỉ lần nữa chỉ vì nhận lại cùng quyết định phúc khảo. Khi có nhiều lần học hoặc công nhận chuyển đổi, phải dùng quy tắc chọn kết quả của chương trình và phiên bản chính sách tương ứng, không cộng tất cả.

Bài không đủ dữ liệu để tính điểm trung bình tích lũy cụ thể hoặc quy đổi sang một thang điểm khác.

## 7. Bảng phân biệt các tình huống dễ nhầm

| Tình huống tại thời điểm xét | Kết luận có căn cứ | Hành động tiếp theo |
|---|---|---|
| Đã nộp đơn hoãn, chưa có quyết định | Chưa chứng minh được hoãn đã duyệt | Theo dõi quyết định, không tự áp dụng miễn tiêu lần thi |
| Đã duyệt hoãn, chưa có lịch bù | Chưa tiêu lần thi; chưa thi không đồng nghĩa không đạt | Giữ căn cứ quyền thi và tổ chức bước xếp lịch |
| Đã duyệt hoãn, có lịch bù, chưa thi | Có lịch thực hiện quyền đang chờ | Không tăng lần thi chỉ vì tạo lịch |
| Đổi lịch bù trước khi diễn ra | Thay đổi tổ chức thi | Giữ lịch sử, đối chiếu phân công, không tự tạo thi lại |
| Đã thi, chưa có kết quả xét đạt | Chưa đủ căn cứ kết luận đạt/không đạt | Chờ xác nhận kết quả |
| Kết quả xét đạt là 4,8 | Không đạt theo ngưỡng 5,0 | Xét điều kiện thi lại/học lại; không tự bịa quyền và hạn |
| Kết quả xét đạt đúng 5,0 | Đạt theo ngưỡng đã cho | Cập nhật kết quả theo quy trình công nhận |
| Phúc khảo có hiệu lực thành 5,2 | Đạt; kết quả của lần thi cũ được điều chỉnh | Đánh giá lại quyền học lại và hồ sơ tích lũy |
| Đơn phúc khảo mới được gửi | Chưa có kết quả thay thế | Không tự đổi 4,8 thành 5,2 |
| Vắng lịch bù, không có dữ kiện bổ sung | Chưa đủ quy tắc để quyết định cách tính lần thi | Cần quy định về vắng/hoãn tiếp và hồ sơ thực tế |

## 8. Sản phẩm mẫu: hồ sơ thi bù và điều chỉnh kết quả của Minh Sơn

### 8.1. Dữ liệu giao cho người học

Sử dụng Trường Minh Sơn, HV-2026.1, kỳ 2026-1, UTC+7 và học phần CSDL trong bối cảnh **hoc-phan-csdl**. Các nhãn “lịch gốc”, “lịch bù” chỉ để phân biệt sự kiện, không thay cho mã chính thức của nhà trường. Không tự bổ sung ngày thi, số lần tối đa hoặc lệ phí.

**Nhánh A: hoãn đã được duyệt**

SV0241, chương trình CT2024, có lần đăng ký hợp lệ với CSDL-261-01. Sinh viên đã có lịch thi gốc. Quyết định hoãn cho phần thi này đã được duyệt. Sau đó nhà trường xếp lịch thi bù; tại thời điểm cần báo cáo, lịch bù chưa diễn ra.

**Nhánh B: cùng một lần thi, kết quả thay đổi**

Xét một hồ sơ độc lập của SV0242, chương trình CT2025, có lần đăng ký hợp lệ với CSDL. Sinh viên đã dự thi và có kết quả dùng để xét đạt là 4,8. Sau phúc khảo, quyết định có hiệu lực xác nhận kết quả mới là 5,2. CSDL có 3 tín chỉ. Không cho sẵn điểm các học phần khác hoặc quy tắc tính điểm trung bình tích lũy.

**Nhánh C: chưa có phê duyệt**

Xét độc lập một đơn xin hoãn đang chờ quyết định; danh sách lịch thi gốc ghi sinh viên vắng. Không có dữ liệu về quyết định hoãn sau đó, quy định vắng thi hoặc việc bảo lưu quyền thi.

### 8.2. Yêu cầu

1. Với nhánh A, liệt kê các hồ sơ cần liên kết từ lần đăng ký đến lịch thi bù. Ở thời điểm báo cáo, đã tiêu lần thi vì hoãn hoặc vì tạo lịch bù chưa?
2. Giải thích vì sao một bản ghi lịch bù mới không đủ để tạo “lần thi thứ hai”.
3. Nếu lịch bù của nhánh A được đổi giờ trước khi thi, những thông tin nào thay đổi và những thông tin nào phải giữ liên kết?
4. Với nhánh B, phân loại kết quả trước và sau phúc khảo. Có tạo lần thi mới không? Cần rà soát những hồ sơ phụ thuộc nào?
5. Có thể kết luận điểm trung bình tích lũy mới bằng 5,2 hoặc cứ cộng thêm 3 tín chỉ sau mỗi lần nhận thông báo phúc khảo không? Giải thích.
6. Với nhánh C, có được áp dụng ngay quy tắc “hoãn được duyệt chưa tiêu lần thi”, hoặc tự chốt không đạt do vắng không? Ghi rõ thông tin cần bổ sung.

Hãy tự lập bảng trả lời trước khi đọc phần đối chiếu. Mỗi kết luận cần đi kèm căn cứ dữ liệu, phiên bản chính sách và điểm còn chưa xác định.

### 8.3. Phiếu đầu ra để bàn giao và rà soát

Đơn vị xử lý nhận dữ kiện ở mục 8.1, xác nhận đúng chương trình và lần đăng ký, lập phiếu phân loại rồi chuyển các đầu việc cho đơn vị sở hữu nguồn. Mã **MS-THI-011-01** chỉ là mã phiếu học tập đề xuất. Ba hàng A/B/C là **ba nhánh hồ sơ độc lập của bài này**, không phải ba bước nối tiếp và không được ghép với chuỗi tranh chỗ của bối cảnh đăng ký CSDL.

| Nhánh / phạm vi | Kết quả có căn cứ trong phiếu | Đầu ra và việc cần bàn giao |
|---|---|---|
| A: SV0241, CT2024, CSDL-261-01, kỳ 2026-1, HV-2026.1 | Hoãn đã duyệt; đã có lịch bù nhưng chưa diễn ra; chưa tiêu lần thi do hoãn hoặc do tạo lịch | Giữ liên kết lần đăng ký → quyền thi → lịch gốc → quyết định hoãn → phân công lịch bù; ghi chưa thi, chưa có điểm; theo dõi tổ chức lịch phù hợp |
| B trước phúc khảo: SV0242, CT2025, CSDL 3 tín chỉ | Kết quả dùng xét đạt 4,8 dưới 5,0 nên không đạt; chưa đủ dữ kiện để khẳng định được thi lại | Lưu nguồn kết quả hiện hành, các đánh giá đang dựa vào không đạt và bước xác minh điều kiện thi lại/học lại |
| B sau quyết định phúc khảo có hiệu lực | Kết quả được chọn là 5,2, đạt; vẫn cùng lần thi, không cộng thêm một cơ hội thi vì phúc khảo | Liên kết 4,8 → quyết định → 5,2; rà soát quyền học lại, hồ sơ thi lại chờ và phần tích lũy. Nếu kết quả hợp lệ được chọn và chưa tính trước đó thì ghi nhận 3 tín chỉ một lần, không tự tính GPA |
| C: đơn hoãn đang chờ, biên bản lịch gốc ghi vắng | Chưa đủ căn cứ xác định hoãn được duyệt hoặc chế tài vắng; không mặc định điểm 0 hay không tiêu lần | Giữ biên bản gốc, mở yêu cầu bổ sung quyết định cuối cùng, hiệu lực/phạm vi và quy tắc vắng thi; chuyển đơn vị có trách nhiệm xác minh |

**Bộ hồ sơ bàn giao hoàn chỉnh** gồm phiếu phân loại trên, liên kết tới nguồn có thẩm quyền, định danh lần đăng ký/quyền thi, phiên bản lịch và kết quả đang dùng, danh sách đầu việc đã xử lý/còn chờ cùng người hoặc đơn vị chịu trách nhiệm. Với B, đầu việc chưa đủ quy tắc phải giữ ở trạng thái chờ xử lý chứ không báo toàn bộ quyền học lại hoặc học phí đã tự đổi xong. Với A, không ghi tổng số lần thi lịch sử bằng 0 vì đề chỉ xác định hai thao tác hiện tại không làm tiêu thêm lần thi.

Ba lựa chọn thiết kế và lý do:

1. **Tách quyền thi khỏi phân công lịch.** Một lịch bù hoặc một lần đổi giờ chỉ thay cách tổ chức thực hiện; giữ cùng quyền thi giúp phát hiện việc tạo nhầm lần thi thứ hai và truy được quyết định hoãn.
2. **Tách kết quả có hiệu lực khỏi lịch sử kết quả.** Giữ 4,8 cùng căn cứ thay bằng 5,2 giải thích được các đánh giá không đạt trước đó, trong khi các bước xét hiện tại dùng đúng bản mới.
3. **Theo dõi từng hệ quả riêng.** Nguồn điểm đã đổi không chứng minh hồ sơ thi lại, tích lũy và thông báo đều cập nhật thành công; bảng bàn giao buộc từng nơi xác nhận xử lý hoặc nêu căn cứ còn thiếu.

**Nhánh biên.** Nếu lịch bù A đổi giờ trước khi diễn ra, lập phiên bản phân công mới và giữ lịch cũ để truy vết, không chuyển nhãn sang thi lại. Nếu B chỉ mới nộp đơn phúc khảo, chưa có quyết định thay thế có hiệu lực thì 4,8 vẫn là nguồn hiện hành, không cho đạt bằng số dự kiến 5,2. Nếu cùng quyết định 5,2 được nhận lại, đối chiếu cùng định danh và phiên bản, không thêm lần thi hoặc thêm lần công nhận 3 tín chỉ.

## 9. Gợi ý tự đối chiếu

<details>
<summary>Đối chiếu sáu yêu cầu của sản phẩm mẫu</summary>

### Câu 1 và 2: giữ quyền thi, không đếm lịch thành lần thi

Chuỗi hồ sơ tối thiểu của nhánh A:

```text
SV0241 / CT2024
  -> lần đăng ký CSDL-261-01 / kỳ 2026-1
  -> quyền/lần thi gắn với lần đăng ký
  -> phân công lịch gốc
  -> quyết định hoãn đã duyệt theo HV-2026.1
  -> phân công lịch bù cho phần thi đang chờ
```

Hoãn được duyệt chưa tiêu lần thi. Lịch bù chưa diễn ra nên không có căn cứ từ sự kiện tạo lịch để tính thêm lần thi đã sử dụng. Hai lịch/phân công không tương đương hai lần thi. Kết quả “chưa thi” cần được trình bày riêng, không tự đưa về điểm 0 hoặc trạng thái không đạt.

### Câu 3: thay đổi lịch, giữ căn cứ

Cập nhật thời gian và phiên bản lịch, trạng thái phân công cũ/mới cùng lịch sử xử lý. Giữ liên kết đến lần đăng ký, quyền thi và quyết định hoãn. Kiểm tra lại tính phù hợp của lịch trước khi chốt; không đổi nhãn nghiệp vụ sang thi lại chỉ vì có lần đổi giờ.

Nếu cần ra quyết định về xung đột, thời hạn hoặc quá số lần hoãn, phải có quy tắc cụ thể. Nhánh A không cung cấp những quy tắc này.

### Câu 4: điều chỉnh kết quả của lần thi cũ

Trước phúc khảo: 4,8 < 5,0, không đạt theo ngưỡng đã cho. Sau quyết định có hiệu lực: 5,2 >= 5,0, đạt.

Không tạo lần thi mới do phúc khảo. Lưu lịch sử kết quả và căn cứ thay thế; rà soát quyền học lại, hồ sơ thi lại đang chờ, kết quả tích lũy và điều kiện phụ thuộc. Việc xử lý hồ sơ đã đăng ký hoặc phí phát sinh cần chính sách riêng; không xóa hàng loạt vì thấy điểm đã tăng.

### Câu 5: cập nhật tích lũy có căn cứ, không cộng lặp

5,2 là kết quả CSDL trong nhánh này, không phải điểm trung bình của toàn bộ quá trình học. Muốn tính điểm trung bình tích lũy cần đủ điểm, trọng số, thang quy đổi và quy tắc chọn kết quả.

CSDL có 3 tín chỉ, nhưng việc công nhận vào hồ sơ tích lũy phải căn cứ đúng kết quả được chọn và tránh tính lặp. Nhận lại cùng quyết định phúc khảo chỉ xác nhận cùng một thay đổi, không sinh thêm một học phần đã hoàn thành.

### Câu 6: giữ trạng thái cần xác minh

Đơn đang chờ không phải quyết định đã duyệt. Chưa đủ căn cứ áp dụng quy tắc dành cho hoãn được duyệt. Đồng thời, dữ kiện cũng chưa đủ để tự kết luận điểm 0, không đạt hoặc tiêu lần thi do vắng.

Cần bổ sung ít nhất quyết định cuối cùng, phạm vi và hiệu lực của quyết định; quy tắc xử lý vắng thi áp dụng tại Trường Minh Sơn; trạng thái quyền thi và hồ sơ đối chiếu. Trong khi chưa rõ, đầu ra cần ghi nhận hồ sơ đang chờ xác minh thay vì bịa kết luận học vụ.

</details>

## Lỗi thường gặp và cách sửa

| Cách làm sai / biểu hiện | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Tăng số lần thi khi tạo hoặc sửa lịch bù | Đếm bản ghi tổ chức thay hoạt động sử dụng quyền thi; người học có thể mất quyền thi sai | Giữ định danh quyền thi và lần đăng ký; ghi phiên bản lịch riêng, chỉ ghi sử dụng theo sự kiện và quy tắc đã xác nhận |
| Đơn hoãn đang chờ được xem như đã duyệt | Áp dụng quy tắc không tiêu lần thi cho người chưa có quyết định có hiệu lực | Xác minh phạm vi, hiệu lực và quyết định cuối; trong lúc chờ giữ hồ sơ cần xử lý, không tự kết luận miễn hoặc phạt |
| Ghi điểm 0 cho mọi người chưa thi bù | Dữ liệu chưa phát sinh bị biến thành kết quả không đạt, kéo theo học lại sai | Giữ giá trị chưa có điểm, nêu lý do và nguồn chờ; chỉ dùng điểm 0 khi đó là kết quả hợp lệ đã xác nhận |
| Gọi lịch bù do hoãn là lịch thi lại | Dùng tên đợt hậu cần để thay căn cứ dự thi, có thể phát sinh yêu cầu sai | Phân loại theo quyết định và quyền của từng người, không suy từ phòng/đợt hoặc tên nút trên phần mềm |
| Phúc khảo 4,8 thành 5,2 tạo lần thi mới | Lẫn sửa kết quả của lần thi với tổ chức một lần thi khác; lịch sử và bộ đếm bị nhân đôi | Liên kết quyết định thay thế tới cùng lần thi, giữ cả bản cũ và bản mới cùng hiệu lực |
| Nhận lặp quyết định thì cộng thêm 3 tín chỉ | Xem thông báo đến như một kết quả học phần mới; tổng tích lũy bị thổi phồng | Đối soát định danh quyết định, lần đăng ký và kết quả được chọn; một thay đổi được áp dụng một lần, giữ lịch sử tiếp nhận lặp |
| Điểm đã đạt nên tự hủy mọi học lại/thi lại và hoàn phí | Không phân biệt căn cứ không đạt đã đổi với quyền xử lý các hồ sơ hoặc khoản thu đã phát sinh | Mở rà soát từng phụ thuộc; áp chính sách hiện hành và ghi xác nhận xử lý, không tự xóa hoặc hoàn tiền khi chưa có căn cứ |

## Bài thực hành

Mỗi bài là một hồ sơ hoặc biến thể độc lập, dùng Trường Minh Sơn, HV-2026.1, kỳ 2026-1 và UTC+7; không cộng dồn lịch sử giữa các bài. Các biến thể ghi rõ bên dưới chỉ phục vụ kiểm thử, không bổ sung điều khoản còn thiếu của HV-2026.1.

### Bài 1. Hai phân công nhưng quyền thi còn chờ

SV0241 theo CT2024 có lần đăng ký CSDL-261-01 hợp lệ. Quyết định hoãn lịch gốc đã duyệt; trường đã phân công một lịch bù, chưa diễn ra. Không có kết quả thi trong phạm vi dữ kiện giao. Hãy lập bảng gồm căn cứ hoãn, quan hệ hồ sơ, kết quả báo cáo về sử dụng lần thi, tình trạng điểm và việc tiếp theo; chỉ rõ con số nào không thể tự suy ra từ hai phân công.

### Bài 2. Kết quả ở ranh giới và kết quả sau phúc khảo

SV0242 theo CT2025 có lần đăng ký CSDL hợp lệ; các số sau đều là kết quả dùng xét đạt, không phải điểm thành phần. Xét ba biến thể **độc lập**: B2a kết quả đã xác nhận đúng 5,0; B2b kết quả hiện hành 4,8 và đơn phúc khảo mới gửi; B2c có quyết định phúc khảo có hiệu lực thay 4,8 bằng 5,2 của cùng lần thi. CSDL có 3 tín chỉ, chưa có công thức GPA hoặc hồ sơ các học phần khác.

Hãy lập bảng đạt/không đạt cho từng biến thể; xác định có lần thi mới vì phúc khảo hay không, các hồ sơ cần rà soát và giới hạn kết luận về tích lũy. Không tự cho phép thi lại ở B2b.

### Bài 3. Xử lý mâu thuẫn giữa đơn và biên bản

Hồ sơ độc lập C3 chỉ có đơn hoãn đang chờ duyệt và biên bản lịch gốc ghi vắng; chưa có quy tắc xử lý vắng, thời hạn bảo lưu hay quyết định cuối. Nhân viên đề nghị chọn một trong hai mặc định: “đã hoãn, không tiêu lần thi” hoặc “không đạt, tiêu một lần”. Hãy viết kết luận tạm thời có thể bàn giao, liệt kê tối thiểu bốn thông tin/căn cứ cần bổ sung và cách giữ biên bản gốc để xử lý sau xác minh.

### Bài 4. Thiết kế tiếp nhận lặp và xử lý phụ thuộc

Hồ sơ độc lập D4 của SV0242/CT2025 đã có kết quả 4,8. Một đề nghị thi lại do không đạt đang chờ xử lý. Có quyết định phúc khảo hợp lệ, có hiệu lực thay điểm bằng 5,2 của đúng lần thi; hệ thống nhận cùng thông báo đó hai lần. Giả định riêng của biến thể kiểm thử: quyết định này chưa được ghi vào tích lũy trước đó và CSDL là một khoản được chọn hợp lệ 3 tín chỉ, không có công nhận trùng. Quy tắc xử lý đề nghị thi lại đang chờ chưa được cung cấp.

Hãy thiết kế bốn bước xử lý cùng tối thiểu bốn tiêu chí Given–When–Then, phủ lần nhận đầu, thông báo lặp, hồ sơ thi lại chưa rõ chính sách và việc một đầu ra phụ thuộc cập nhật lỗi. Đầu ra phải phân biệt điểm đã có hiệu lực, tín chỉ được ghi nhận, số lần thi và công việc còn mở; không tự ban hành quyết định hủy đề nghị thi lại.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Bài 1:** Giữ chuỗi SV0241/CT2024 → lần đăng ký CSDL-261-01/kỳ 2026-1 → quyền thi → lịch gốc → quyết định hoãn đã duyệt → phân công lịch bù. Quyết định hoãn và việc tạo phân công chưa làm tiêu thêm lần thi; lịch bù chưa diễn ra nên trạng thái là chưa thi, chưa có điểm, không phải không đạt. Tiếp theo kiểm tra tính phù hợp của lịch và quyền thi còn hiệu lực trước tổ chức. Hai phân công không đủ để kết luận đã dùng hai lần thi, cũng không chứng minh toàn bộ lịch sử từng thi của người học bằng 0.
2. **Bài 2:** B2a đạt vì 5,0 thuộc ngưỡng từ 5,0 trở lên. B2b chưa đạt theo kết quả hiện hành 4,8; đơn mới gửi chưa thay điểm, cần theo dõi quyết định và xác minh điều kiện thi lại/học lại. B2c đạt theo bản 5,2 có hiệu lực, không tạo lần thi mới. Với B2c, rà soát quyền học lại, đề nghị thi lại còn mở, nguồn tích lũy và điều kiện phụ thuộc; 3 tín chỉ chỉ được ghi khi kết quả được chọn hợp lệ và chưa tính trước đó. Không có đủ dữ liệu để tính GPA, tự quy đổi điểm hay cho rằng tất cả hồ sơ phụ thuộc đã xử lý xong.
3. **Bài 3:** Kết luận tạm là chờ xác minh quyết định và cách xử lý vắng, chưa đủ căn cứ chọn một trong hai mặc định. Cần (a) quyết định cuối và chủ thể có thẩm quyền; (b) đúng phạm vi phần thi/lần đăng ký; (c) thời điểm và điều kiện hiệu lực; (d) quy tắc xử lý vắng và trạng thái quyền thi/bảo lưu theo hồ sơ thực tế. Giữ đơn, biên bản vắng và thời điểm tiếp nhận; bổ sung liên kết quyết định mới khi có, không xóa bằng chứng hoặc sửa ngày để tạo cảm giác đã có phép từ đầu.
4. **Bài 4:** Bốn bước là: xác minh đúng quyết định/lần thi và hiệu lực; ghi bản 5,2 thay 4,8 nhưng giữ lịch sử; đối soát tích lũy và từng phụ thuộc; theo dõi xác nhận xử lý hoặc lỗi trước khi đóng đầu việc. Các tiêu chí mẫu:
   - **Given** quyết định đúng hồ sơ có hiệu lực và chưa áp dụng, **When** nhận lần đầu, **Then** chọn kết quả 5,2, ghi đạt và liên kết bản 4,8, không tạo thêm lần thi. Với giả định đề, ghi CSDL 3 tín chỉ một lần.
   - **Given** cùng định danh quyết định và phiên bản đã xử lý, **When** nhận lại nguyên thông báo, **Then** không có lần thi mới hoặc khoản 3 tín chỉ thứ hai; lưu dấu vết tiếp nhận lặp mà không nhân đôi tác động.
   - **Given** đề nghị thi lại đang chờ nhưng thiếu quy tắc xử lý sau phúc khảo, **When** rà soát, **Then** đánh dấu cần quyết định có thẩm quyền theo căn cứ đã đổi; không báo đã hủy hoặc tự hoàn phí.
   - **Given** điểm có hiệu lực đã cập nhật nhưng một nơi nhận tích lũy lỗi, **When** đối soát, **Then** giữ kết quả điểm đúng và đầu việc tích lũy chưa hoàn tất, thử lại có đối soát cùng thay đổi; không đảo điểm về 4,8 hoặc cộng thêm tín chỉ khi gửi lại.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao lịch thi, lần thi và lần đăng ký cần ba định danh hoặc quan hệ phân biệt?
2. Một đơn hoãn đang chờ có đủ để áp dụng quy tắc chưa tiêu lần thi không? Vì sao?
3. Đã duyệt hoãn nhưng chưa thi khác gì đã thi và đang chờ điểm?
4. Vì sao phúc khảo từ 4,8 thành 5,2 không phải một lần thi mới?
5. Sau khi điểm tăng lên đạt, vì sao quyền học lại và tích lũy vẫn cần đầu việc rà soát riêng?
6. Hai lần tiếp nhận cùng quyết định cần bảo toàn những gì mà không tạo tác động nghiệp vụ lần hai?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Lần đăng ký xác định hồ sơ học; lần thi/quyền thi xác định cơ hội cần thực hiện; lịch là cách tổ chức. Tách quan hệ mới đổi lịch hoặc sửa điểm mà không nhầm sang một hồ sơ học mới hay nhân đôi cơ hội thi.
2. Không. Quy tắc đã cho yêu cầu hoãn được duyệt; đơn đang chờ chưa có bằng chứng về phạm vi và hiệu lực của quyết định. Cần giữ trạng thái chờ xác minh thay vì tự miễn hoặc phạt.
3. Ở trường hợp đầu, hoạt động thi chưa xảy ra trong nhánh đang xét; ở trường hợp sau cần biên bản dự thi và nguồn kết quả. Cả hai đều có thể chưa có điểm nhưng lý do và công việc tiếp theo khác nhau, không gán 0 cho cả hai.
4. Quyết định chỉ thay kết quả của lần thi đã có. Giữ liên kết phiên bản 4,8/5,2 và thời điểm hiệu lực cho phép giải thích lịch sử mà không tạo sự kiện thi không xảy ra.
5. Điểm là nguồn thay đổi, còn hồ sơ đã phát sinh có chính sách và chủ xử lý riêng. Cần xác nhận từng hệ quả đã xử lý, bị lỗi hay còn thiếu quy tắc; không dùng một cờ đạt để khẳng định toàn bộ hệ thống đã nhất quán.
6. Giữ mã nguồn/quyết định, phiên bản, lần đăng ký/lần thi đích, trạng thái đã áp dụng và kết quả đối soát mỗi lần nhận. Nhờ vậy lịch sử nhận tin vẫn đủ nhưng một thay đổi không làm sinh thêm lần thi hoặc cộng lặp tín chỉ.

</details>

## Checklist nghiệm thu / rà soát

Trước khi chốt phương án, đối chiếu từng mục với hồ sơ và bằng chứng cụ thể:

- [ ] Mọi kết luận đều gắn với Trường Minh Sơn, HV-2026.1 và đúng kỳ, lần đăng ký; chương trình CT2024/CT2025 không bị gộp.
- [ ] Hoãn đã được duyệt, đơn đang chờ và vắng chưa rõ lý do có trạng thái riêng.
- [ ] Lịch thi, lần thi và lần đăng ký là các đối tượng phân biệt, có quan hệ truy vết.
- [ ] Hoãn được duyệt chưa tiêu lần thi; tạo hoặc sửa lịch bù không tự tăng lần thi đã sử dụng.
- [ ] Thi bù theo quyết định hoãn không bị xử lý như thi lại do đã không đạt.
- [ ] Điểm chưa có không bị biến thành không đạt; điểm thành phần không bị dùng nhầm thành kết quả xét đạt.
- [ ] Ngưỡng 5,0 được áp dụng đúng, bao gồm trường hợp đúng 5,0.
- [ ] Phúc khảo 4,8 thành 5,2 có hiệu lực làm đổi kết quả sang đạt, không tạo lần thi mới.
- [ ] Quyền học lại và hồ sơ tích lũy được rà soát theo kết quả mới; có kiểm soát tránh công nhận tín chỉ lặp.
- [ ] Các quyết định thiếu quy tắc được nêu là cần xác minh, không bị che bằng một mặc định của phần mềm.
- [ ] Lịch sử quyết định, lịch thi và kết quả đủ để giải thích với sinh viên và kiểm tra lại sau này.

- [ ] Đối soát thông báo lặp theo cùng quyết định và phiên bản; việc bàn giao chỉ chứa dữ liệu cần cho đơn vị xử lý, không lộ hồ sơ người học khác.

**Kết luận:** Đối tượng cần quản lý không chỉ là một lịch thi hoặc một con số điểm. Cần giữ được quyền thi, căn cứ hoãn, sự kiện tổ chức và kết quả có hiệu lực của đúng lần đăng ký. Nhờ đó, nhà trường phân biệt được việc chưa thực hiện một lần thi, việc tổ chức thi bù và việc xét thi lại, đồng thời cập nhật đúng các hệ quả khi kết quả được điều chỉnh.

## Tài liệu tham khảo

HV-2026.1 và các nhánh thi ở bài là giả lập học tập; không dùng chúng thay quy chế của một cơ sở thật. Khi triển khai cần kiểm tra văn bản sửa đổi/thay thế, điều khoản chuyển tiếp và chính sách áp dụng đúng khóa, chương trình, thời điểm; không suy ra số lần thi, hạn hoãn hoặc lệ phí từ các nguồn tham khảo dưới đây.

1. **Bộ Giáo dục và Đào tạo, Thông tư 56/2026/TT-BGDĐT, Quy chế đào tạo trình độ đại học.** Tra khung đào tạo và đánh giá kết quả, sau đó đối chiếu quy chế cụ thể của cơ sở để xác định quyền thi, công nhận kết quả và trách nhiệm xử lý; nguồn này không xác lập các giả định riêng của Minh Sơn. [Hồ sơ văn bản trên Cổng Chính phủ](https://vanban.chinhphu.vn/?classid=1&docid=219044&orggroupid=4&pageid=27160).
2. **European Commission, ECTS Users’ Guide 2015.** Tra nguyên tắc đánh giá, tích lũy và minh bạch hồ sơ kết quả để phân biệt điểm được điều chỉnh với việc công nhận tín chỉ; chỉ tham khảo mô hình, không tự quy đổi 3 tín chỉ CSDL thành ECTS hoặc thay quy tắc thi của Việt Nam. [Hướng dẫn trên European Education Area](https://education.ec.europa.eu/document/ects-users-guide-2015).
3. **W3C, PROV-DM: The PROV Data Model.** Tra quan hệ giữa dữ liệu, hoạt động tạo/thay thế và người chịu trách nhiệm để mô hình hóa dấu vết quyết định hoãn, phiên bản lịch và kết quả phúc khảo. Đây là chuẩn nguồn gốc dữ liệu, không phải quy định học vụ. [Đặc tả chính thức W3C](https://www.w3.org/TR/prov-dm/).
