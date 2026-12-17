# Đối chiếu bảng điểm nhập tay với biên bản chấm thi

> **Trọng tâm bài học:** Đối chiếu từng kết quả nhập tay với biên bản và hồ sơ điều chỉnh có hiệu lực, không chỉ so số dòng hoặc cột điểm. **Nguyên tắc cốt lõi:** Chỉ xác nhận khớp khi đúng khóa kết quả, đúng nguồn, đúng giá trị hoặc trạng thái và đúng phiên bản được kiểm tra; đối chiếu xong không đồng nghĩa có quyền công bố hay sửa điểm.

## Mục tiêu học tập

- Xác định khóa kết quả đủ phân biệt sinh viên, học phần, lớp học phần, kỳ học, lần đăng ký, lần thi và thành phần đánh giá.
- Lựa chọn nguồn kỳ vọng theo mốc chốt, thẩm quyền và phiên bản chính sách áp dụng cho cơ sở đào tạo, khóa học.
- Phân loại và kiểm đếm thiếu khóa, ngoài phạm vi, trùng dòng, sai giá trị và sai trạng thái mà không cộng lẫn các nhóm.
- Tính lại kết quả dẫn xuất sau sửa điểm thành phần và nhận diện tác động cần chuyển sang quy trình học vụ liên quan.
- Lập sổ sai lệch, tiêu chí nghiệm thu và đề nghị duyệt có bằng chứng, lịch sử cùng cơ chế xử lý ngoại lệ.

## 1. Mục tiêu và phạm vi đối chiếu

Một bảng điểm có đủ số dòng, đúng định dạng và nằm trong thang điểm vẫn có thể sai nghiệp vụ. Điểm 8,0 có thể thuộc lần thi khác; hai sinh viên trùng tên có thể bị đổi điểm; điểm sau phúc khảo có thể chưa được cập nhật. Nếu chỉ so tổng số người hoặc nhìn cột điểm, các sai lệch này rất dễ lọt qua.

Đối chiếu bảng điểm nhập tay với biên bản chấm thi là xác nhận đồng thời:

1. **Đúng người và đúng đối tượng kết quả:** sinh viên, học phần, lớp học phần, kỳ học, lần đăng ký và lần thi.
2. **Đúng nguồn đang có hiệu lực:** biên bản hợp lệ, phụ lục sửa đổi và quyết định điều chỉnh đã được phê duyệt.
3. **Đúng giá trị và trạng thái:** không biến chưa có điểm, vắng thi hoặc tạm giữ kết quả thành một con số tùy ý.
4. **Đủ dấu vết xử lý:** biết ai nhập, ai kiểm tra, sửa gì, căn cứ nào và ai cho phép công bố.

Đầu ra của công việc là tập kết quả đã được đối chiếu, danh sách sai lệch đã có cách xử lý và bằng chứng cho phép chuyển sang bước duyệt hoặc công bố. Việc đối chiếu không tự trao quyền đổi kết quả học tập, quyết định đỗ học phần hay ghi đè bảng điểm đã công bố.

Bài học tập trung vào nghiệp vụ quản lý điểm trong cơ sở đào tạo. Các mã, quy tắc và số liệu ở tình huống dưới đây đều là **giả định học tập của Học viện Minh Lâm**, không phải quy định chung cho mọi trường. Khi áp dụng thực tế, phải thay bằng quy chế của cơ sở đào tạo, chương trình áp dụng cho khóa và phiên bản chính sách có hiệu lực.

## 2. Khóa nhận diện kết quả phải đủ chi tiết

### 2.1. Các đối tượng không được dùng thay cho nhau

| Đối tượng | Ý nghĩa khi đối chiếu | Nhầm lẫn thường gặp |
|---|---|---|
| Học phần | Đơn vị kiến thức trong danh mục, ví dụ `CSDL201` | Coi mọi lần học cùng học phần là một kết quả |
| Lớp học phần | Lần tổ chức giảng dạy cụ thể, ví dụ `CSDL201-01` | Ghép điểm của lớp khác chỉ vì cùng giảng viên |
| Kỳ học | Bối cảnh thời gian mở lớp và ghi nhận kết quả | Lấy điểm ở kỳ cũ để lấp ô trống kỳ hiện tại |
| Lần đăng ký | Một lần sinh viên đăng ký học phần; lần học lại có định danh riêng | Ghi đè lần học cũ khi nhập điểm lần học lại |
| Lần thi | Một lần tham gia đánh giá cụ thể, gắn với đợt thi và danh sách dự thi | Đưa điểm lần thi thứ hai vào cột của lần thi thứ nhất |
| Thành phần đánh giá | Chuyên cần, giữa kỳ, cuối kỳ hoặc thành phần khác theo đề cương | So điểm cuối kỳ trong biên bản với điểm tổng kết học phần |
| Phiên bản kết quả | Kết quả ban đầu, kết quả điều chỉnh, kết quả sau phúc khảo | Chọn tệp mới nhất theo ngày sửa mà không kiểm tra phê duyệt |

Mã sinh viên là khóa nhận diện người học; họ tên chỉ là thông tin kiểm tra bổ sung. Số báo danh và số phách chỉ có nghĩa trong phạm vi kỳ thi tương ứng. Nếu cần ghép số phách với mã sinh viên, phải dùng bảng ghép đã được xác nhận và hạn chế người được xem, không suy ra từ vị trí dòng.

Một khóa đối chiếu có thể được biểu diễn như sau:

```text
cơ_sở_đào_tạo
+ mã_sinh_viên
+ mã_lần_đăng_ký
+ mã_lớp_học_phần
+ mã_kỳ_học
+ mã_lần_thi
+ mã_thành_phần_đánh_giá
```

Hệ thống có thể dùng một mã kết quả duy nhất thay cho khóa ghép dài. Dù vậy, những quan hệ trên vẫn phải kiểm tra được. Nếu lần thi hoặc lần đăng ký đã xác định duy nhất lớp và kỳ học, các trường còn lại trở thành điều kiện kiểm tra tính nhất quán, không phải lý do bỏ qua chúng.

### 2.2. Chương trình và chính sách là ngữ cảnh kiểm chứng

Điểm thi chỉ là một phần của kết quả học tập. Muốn xác nhận tác động của điểm, cần truy được:

- Cơ sở đào tạo và đơn vị quản lý kết quả.
- Chương trình, phiên bản chương trình áp dụng cho khóa của sinh viên.
- Đề cương học phần áp dụng cho lớp, cơ cấu thành phần và trọng số.
- Phiên bản quy chế chấm điểm, làm tròn, học lại, thi lại, phúc khảo và công nhận tín chỉ.
- Thời điểm hiệu lực và quy định chuyển tiếp của từng chính sách.

Không chọn quy chế chỉ vì đó là bản đang mới nhất. Một lớp thuộc khóa cũ có thể vẫn chịu quy định trước đó. Nếu chưa xác định được phiên bản áp dụng, có thể xác nhận điểm đã chép đúng biên bản nhưng chưa được khẳng định điểm tổng kết hoặc trạng thái đạt đã đúng.

## 3. Xác định nguồn hợp lệ trước khi so điểm

### 3.1. Hồ sơ cần có

| Hồ sơ | Điều cần xác minh |
|---|---|
| Danh sách dự thi được chốt | Đúng lớp, kỳ, lần thi; đủ điều kiện và các trường hợp được bổ sung hợp lệ |
| Biên bản chấm thi | Đúng phạm vi, đủ trang, rõ điểm và trạng thái, đủ xác nhận theo quy định của trường |
| Phụ lục hoặc biên bản sửa sai | Chỉ rõ dòng sửa, nội dung trước/sau và thẩm quyền xác nhận |
| Quyết định phúc khảo | Đúng sinh viên, học phần, lần thi; đã phê duyệt và có hiệu lực |
| Bảng điểm nhập tay | Đúng mẫu, đợt nhập, người nhập và thời điểm chốt phiên bản để kiểm tra |
| Đề cương và quy chế áp dụng | Xác định thang điểm, thành phần, cách tính và điều kiện công bố |

Biên bản có chữ ký là bằng chứng quan trọng nhưng không mặc nhiên không có lỗi. Nếu điểm trên biên bản không đọc được, hai trang mâu thuẫn hoặc danh sách không khớp, phải yêu cầu đơn vị có thẩm quyền làm rõ bằng hồ sơ sửa đổi. Người đối chiếu không được tự chọn con số “hợp lý nhất”.

### 3.2. Hiệu lực không đồng nghĩa với thứ tự thời gian của tệp

Ví dụ một sinh viên có các hồ sơ:

```text
Biên bản ban đầu:                 6,0
Đơn đề nghị phúc khảo:             đã tiếp nhận
Bản nháp kết quả chấm phúc khảo:    7,0
Quyết định phúc khảo được duyệt:    chưa có
```

Trong tình huống này không được tự đổi điểm thành 7,0. Việc đã nhận đơn hoặc có bản nháp không đồng nghĩa với việc kết quả điều chỉnh đã có hiệu lực.

Nếu quyết định được duyệt trước thời điểm chốt đối chiếu và theo chính sách của trường quyết định đó làm thay đổi kết quả, nguồn kỳ vọng phải phản ánh quyết định mới. Vẫn giữ liên kết đến biên bản ban đầu để giải thích vì sao giá trị hiện hành khác giá trị trên bản giấy đầu tiên.

Khi hai hồ sơ có vẻ cùng hiệu lực nhưng mâu thuẫn, ghi nhận trạng thái chờ xác minh, chỉ rõ cơ quan cần kết luận và chặn việc duyệt phần bị ảnh hưởng. Không mặc định “phúc khảo luôn thay thế” hoặc “biên bản đầu luôn ưu tiên” nếu quy chế của cơ sở chưa xác định điều đó.

### 3.3. Chốt phạm vi và phiên bản

Trước khi đối chiếu, xác định một **mốc chốt** gồm:

- Lớp học phần, kỳ học, lần thi và thành phần điểm cần kiểm tra.
- Danh sách sinh viên và trường hợp bổ sung/rút khỏi phạm vi đã được duyệt.
- Tập hồ sơ có hiệu lực tại mốc chốt.
- Phiên bản bảng nhập tay được kiểm tra.

Nếu người nhập tiếp tục sửa bảng trong lúc người kiểm tra đang đối chiếu, kết luận có thể không còn đúng với bản hiện tại. Vì vậy nên kiểm tra trên một bản chốt có định danh phiên bản; mọi thay đổi sau đó phải được đối chiếu lại ở phạm vi bị ảnh hưởng. Không để kết quả “đã kiểm tra” gắn với một tệp có thể bị sửa mà không lưu lịch sử.

## 4. Quy trình đối chiếu theo từng lớp kiểm soát

### Bước 1: Kiểm tra tính sẵn sàng của hồ sơ

Xác nhận hồ sơ đúng cơ sở đào tạo, đủ trang, đủ thông tin nhận diện và đủ phê duyệt cần thiết. Những ô khó đọc hoặc thiếu xác nhận phải được giải quyết trước khi xem là nguồn kỳ vọng.

Nếu phải tạm dừng, ghi rõ lý do: “thiếu trang 3 của biên bản” hữu ích hơn “hồ sơ không hợp lệ”. Có thể tiếp tục kiểm tra phần độc lập, nhưng chưa cho phép công bố phần đang thiếu căn cứ.

### Bước 2: Lập tập kết quả kỳ vọng

Với mỗi khóa kết quả, ghi lại điểm hoặc trạng thái kỳ vọng và tham chiếu nguồn: mã biên bản, phiên bản, trang, dòng, quyết định điều chỉnh nếu có. Đây là cơ sở đối chiếu, không phải một bản chép tay mới không có kiểm soát.

Nếu nguồn ở dạng giấy, hai lần nhập độc lập hoặc kiểm tra chéo theo quy định của trường có thể giảm sai sót. Hai bản nhập giống nhau chỉ tăng độ tin cậy của việc sao chép; chúng không thay thế phê duyệt và không chứng minh bản gốc không sai.

### Bước 3: Kiểm tra cấu trúc và nhận diện

Thực hiện trước khi so giá trị:

1. Có đủ trường bắt buộc để biết mỗi dòng thuộc kết quả nào không?
2. Có khóa nào xuất hiện nhiều lần trong cùng phạm vi không?
3. Có sinh viên thuộc nguồn nhưng chưa có dòng nhập không?
4. Có dòng nhập không thuộc tập nguồn đã chốt không?
5. Lần đăng ký, lớp học phần, kỳ học và lần thi có quan hệ nhất quán không?

Đối với dòng thiếu hoặc sai khóa, chưa được kết luận “sai điểm” bằng cách ghép gần đúng theo họ tên. Phải xác minh khóa trước, sau đó mới so điểm. Hai dòng có cùng mã sinh viên và mã học phần vẫn có thể là hai lần học hợp lệ khác nhau.

### Bước 4: Chuẩn hóa cách biểu diễn, không tự sửa nghĩa

Những biến đổi có thể được cho phép theo mẫu dữ liệu của trường:

- Bỏ khoảng trắng thừa quanh mã; giữ mã dưới dạng văn bản để không mất số 0 đầu.
- Chuyển dấu phẩy thập phân sang biểu diễn số nội bộ theo quy ước đã xác định.
- Chuẩn hóa nhãn trạng thái bằng danh mục ánh xạ được phê duyệt.

Những biến đổi không được tự làm:

- Đổi ô trống thành 0.
- Đổi điểm 11 thành 10 để vượt kiểm tra thang điểm.
- Đổi `V-KP` thành điểm số gốc 0 chỉ vì khi tính tổng kết trạng thái này được quy đổi ra 0.
- Làm tròn sớm để hai giá trị nhìn giống nhau.
- Dùng kết quả của lần thi khác hoặc tín chỉ được công nhận để lấp kết quả còn thiếu.

Nếu biên bản ghi `7,0` và bảng nhập có giá trị số `7`, có thể xác nhận bằng nhau về giá trị nếu mẫu cho phép. Nếu nguồn ghi `7,25`, không được coi `7,3` là khớp chỉ vì màn hình đang hiển thị một chữ số thập phân. Phải kiểm tra độ chính xác được lưu, thời điểm làm tròn và quy tắc của phiên bản chính sách áp dụng.

### Bước 5: So điểm và trạng thái

Sau khi xác nhận khóa:

- Điểm có đúng thang và bước điểm được cho phép không?
- Giá trị lưu có khớp nguồn ở mức chính xác yêu cầu không?
- Trạng thái có khớp và được phép đi cùng giá trị đó không?
- Giá trị hiện hành có phản ánh hồ sơ điều chỉnh có hiệu lực không?
- Thành phần đang so có đúng là thành phần trong biên bản không?

Không dùng một sai số chung như “chênh dưới 0,1 thì bỏ qua”. Một chênh lệch nhỏ có thể nằm đúng ngưỡng đạt, xếp loại hoặc điều kiện học phần tiếp theo. Dung sai chỉ được dùng nếu chính sách thật sự quy định cách so đó, không phải để giảm số lỗi cần xử lý.

### Bước 6: Tính lại kết quả dẫn xuất

Khi sửa điểm thành phần, cần tính lại điểm tổng kết, điểm chữ hoặc trạng thái đạt theo đúng quy tắc được giao. Phải phân biệt:

- **Điểm gốc:** điểm hoặc trạng thái từ hồ sơ chấm thi.
- **Kết quả tính toán:** tổng có trọng số, điểm quy đổi, trạng thái đạt.
- **Kết quả được chọn cho bảng điểm tích lũy:** có thể liên quan nhiều lần học, lần thi hoặc tín chỉ được công nhận.

Đối chiếu đúng điểm cuối kỳ không tự chứng minh hai tầng sau đúng. Ngược lại, hai điểm cuối kỳ khác nhau nhưng cùng cho kết quả “đạt” vẫn là sai lệch cần xử lý.

### Bước 7: Xử lý, kiểm tra lại và duyệt

Mỗi sai lệch phải có người xử lý, căn cứ và kết quả. Sửa xong phải đối chiếu lại với đúng phiên bản nguồn, không chỉ đóng lỗi vì người nhập báo “đã sửa”. Nếu thay đổi nguồn hoặc chính sách ảnh hưởng nhiều dòng, mở rộng phạm vi kiểm tra tương ứng.

Luồng kiểm soát điển hình:

```mermaid
flowchart TD
    A["Chốt phạm vi, nguồn và phiên bản bảng nhập"] --> B["Kiểm tra khóa, số lượng, giá trị và trạng thái"]
    B --> C{"Có sai lệch hoặc thiếu căn cứ?"}
    C -->|Có| D["Mở sổ sai lệch và giao người xử lý"]
    D --> E{"Nguồn đã được xác minh và đủ thẩm quyền?"}
    E -->|Chưa| F["Giữ phần bị ảnh hưởng, chờ hồ sơ"]
    F --> E
    E -->|Rồi| G["Sửa có dấu vết trên phiên bản hợp lệ"]
    G --> H["Tính lại kết quả dẫn xuất"]
    H --> B
    C -->|Không| I["Xác nhận hoàn tất đối chiếu đúng phiên bản"]
    I --> J["Chuyển người có thẩm quyền duyệt"]
    J --> K{"Đủ điều kiện công bố?"}
    K -->|Có| L["Công bố theo chính sách của cơ sở đào tạo"]
    K -->|Chưa| M["Giữ trạng thái chưa công bố và nêu lý do"]
```

## 5. Không gộp trạng thái học vụ vào một cột số

Danh mục dưới đây là ví dụ để thiết kế kiểm soát; mỗi trường phải xác nhận lại ý nghĩa và cách xử lý:

| Giá trị hoặc trạng thái | Ý nghĩa | Điều cần tránh |
|---|---|---|
| Điểm số `0,0` | Đã có kết quả chấm bằng 0 | Hiểu nhầm thành chưa nhập |
| Chưa nhập | Chưa có dữ liệu trên bảng nhập | Tự suy ra sinh viên bị 0 |
| Vắng không phép | Có xác nhận vắng, cách tính theo quy chế | Xóa mất căn cứ vắng khi quy đổi điểm |
| Vắng có phép, chờ thi bổ sung | Chưa đủ kết quả theo quy trình được duyệt | Coi như điểm cuối cùng hoặc tự lấy điểm của đợt sau |
| Tạm giữ kết quả | Chưa được phép công bố vì một lý do có thẩm quyền | Công bố điểm vì đã đọc được điểm trên biên bản |
| Đang phúc khảo | Có quy trình xem xét đang mở | Coi điểm dự kiến là điểm đã duyệt |

“Đang phúc khảo” thường là trạng thái của hồ sơ xử lý, không nhất thiết là trạng thái thay thế cho giá trị điểm. Có thể đồng thời tồn tại điểm hiện hành 6,0 và hồ sơ phúc khảo đang mở. Mô hình và giao diện cần thể hiện được hai thông tin đó mà không làm mất điểm đang có hiệu lực.

Cũng cần tách **trạng thái đối chiếu** khỏi **trạng thái kết quả**. Một kết quả “vắng không phép” có thể được đối chiếu hoàn toàn chính xác. Một điểm số 8,0 có thể chưa được đối chiếu hoặc chưa được công bố.

## 6. Sản phẩm mẫu: số dòng bằng nhau nhưng dữ liệu vẫn sai

### 6.1. Dữ kiện và chính sách giả định

Học viện Minh Lâm cần đối chiếu điểm cuối kỳ của:

| Thông tin | Giá trị |
|---|---|
| Học phần | `CSDL201` – Cơ sở dữ liệu |
| Lớp học phần | `CSDL201-01` |
| Kỳ học | `HK1-2026` |
| Lần thi trong phạm vi | `THI1` |
| Thành phần | `CK` – Cuối kỳ |
| Khóa và chương trình | Khóa `K2025`, chương trình `CT-CNTT-K25`, phiên bản `1.0` |
| Chính sách áp dụng | `ML-HV-2025.2`, có hiệu lực cho lớp này |
| Biên bản gốc | `BB-CK-01`, bản đã ký, 2 trang |
| Hồ sơ điều chỉnh | `QD-PC-17`, đã duyệt và có hiệu lực trước mốc chốt |
| Mốc chốt đối chiếu | 16:00 ngày 20/12/2026 |

Quy tắc riêng cho tình huống:

- Điểm cuối kỳ được lưu theo thang 10, một chữ số thập phân; không dùng dung sai để bỏ qua chênh lệch.
- `V-KP` là trạng thái vắng không phép. Khi tính tổng kết, thành phần cuối kỳ được quy đổi ra 0, nhưng bản ghi gốc phải giữ trạng thái `V-KP`.
- Trọng số quá trình, giữa kỳ và cuối kỳ lần lượt là 20%, 30% và 50%. Chỉ làm tròn điểm tổng kết một lần đến một chữ số thập phân theo quy tắc của chính sách này.
- Mỗi khóa kết quả chỉ có một bản ghi hiện hành trong đợt đối chiếu.
- `THI2` là lần thi khác, có hồ sơ riêng. Việc chọn kết quả nào cho tổng kết phải theo chính sách, không thực hiện bằng cách đổi nhãn `THI2` thành `THI1`.
- `QD-PC-17` thay điểm cuối kỳ của `SV105`, lần đăng ký `DK105`, lần thi `THI1`, từ 6,0 thành 7,0. Biên bản gốc được giữ nguyên trong lịch sử.
- Danh sách `THI1` đã chốt có tám sinh viên từ `SV101` đến `SV108`; lần đăng ký hiện tại tương ứng từ `DK101` đến `DK108`.

Tất cả khóa kỳ vọng dưới đây đều thuộc lớp, kỳ và thành phần nêu trên. Dữ liệu nhập ngoài phạm vi được ghi rõ tại dòng tương ứng.

### 6.2. Tập nguồn kỳ vọng và bảng nhập tay

| Sinh viên | Khóa trong tập nguồn | Điểm/trạng thái có hiệu lực | Khóa và giá trị trên bảng nhập tay |
|---|---|---|---|
| `SV101` | `DK101 / THI1` | 7,0 | `DK101 / THI1`: 7,0 |
| `SV102` | `DK102 / THI1` | 8,0 | `DK102 / THI1`: 8,8 |
| `SV103` | `DK103 / THI1` | 5,0 | Không có dòng nhập |
| `SV104` | `DK104 / THI1` | `V-KP` | `DK104 / THI1`: điểm số 0,0, không có trạng thái vắng |
| `SV105` | `DK105 / THI1` | 7,0 theo `QD-PC-17` | `DK105 / THI1`: 6,0 |
| `SV106` | `DK106 / THI1` | 9,0 | Hai dòng cùng `DK106 / THI1`, đều 9,0 |
| `SV107` | `DK107 / THI1` | 4,0 | `DK107 / THI2`: 8,0 |
| `SV108` | `DK108 / THI1` | 6,0 | `DK008 / THI-OLD`: 7,0, thuộc lần đăng ký cũ ở lớp và kỳ khác |

Bảng nhập có **tám dòng vật lý**, bằng số kết quả kỳ vọng. Tuy nhiên, bảng chỉ có bảy khóa phân biệt do `SV106` xuất hiện hai lần. Đếm đủ tám dòng không chứng minh đã nhập đủ tám kết quả đúng phạm vi.

### 6.3. Yêu cầu nghiệm thu của đợt

Bộ phận khảo thí cần sản phẩm bàn giao gồm:

1. Phân loại từng dòng và chỉ rõ dòng phải xử lý nhận diện trước khi so giá trị.
2. Báo cáo riêng số khóa thiếu, khóa ngoài phạm vi và dòng trùng dư.
3. Phương án giữ đúng nghĩa `V-KP` của `SV104` và áp dụng đúng nguồn điều chỉnh cho `SV105`.
4. Cách tách kết quả `THI2` của `SV107`, không dùng để xác nhận kết quả `THI1` còn thiếu.
5. Kết quả tính lại cho `SV102`, với điểm quá trình 6,5, giữa kỳ 7,0, theo điểm cuối kỳ đúng và theo điểm đang nhập sai.
6. Kết luận đủ điều kiện chuyển duyệt hay phải giữ lại, kèm cách xử lý riêng nếu bảng điểm đã công bố.

### 6.4. Sổ sai lệch và kết quả đối chiếu hoàn chỉnh

| Sinh viên | Kết luận | Hành động cần có |
|---|---|---|
| `SV101` | Khớp khóa, giá trị và phiên bản nguồn | Ghi nhận đã đối chiếu, chưa đồng nghĩa đã công bố |
| `SV102` | Sai giá trị trên cùng khóa | Sửa 8,8 thành 8,0 theo biên bản; kiểm tra lại tổng kết |
| `SV103` | Thiếu bản ghi kỳ vọng | Bổ sung đúng khóa và điểm 5,0 từ nguồn hợp lệ |
| `SV104` | Sai nghĩa trạng thái | Khôi phục `V-KP`; giữ 0 quy đổi ở tầng tính toán, không thay bằng điểm gốc 0 |
| `SV105` | Chưa cập nhật quyết định đã có hiệu lực | Ghi nhận bản điều chỉnh 7,0 theo `QD-PC-17`, giữ lịch sử 6,0 |
| `SV106` | Trùng khóa dù hai điểm bằng nhau | Xác minh và loại hiệu lực dòng trùng theo quy trình, giữ dấu vết; chỉ còn một bản ghi hiện hành |
| `SV107` | Có dòng của lần thi khác, thiếu kết quả `THI1` | Tách dòng `THI2` khỏi đợt này; bổ sung `THI1` = 4,0; bảo toàn hồ sơ `THI2` ở đúng phạm vi |
| `SV108` | Có dòng của lần đăng ký cũ, thiếu lần đăng ký hiện tại | Đưa bản ghi cũ về đúng phạm vi, không xóa lịch sử học; nhập `DK108 / THI1` = 6,0 |

Các số kiểm soát trước xử lý:

```text
Khóa kỳ vọng:                                      8
Dòng vật lý trên bảng nhập:                        8
Khóa phân biệt trên bảng nhập:                     7
Khóa giao nhau giữa nguồn và bảng nhập:            5
Khóa kỳ vọng còn thiếu:                            3
  SV103 / DK103 / THI1
  SV107 / DK107 / THI1
  SV108 / DK108 / THI1
Khóa ngoài tập nguồn của đợt:                      2
  SV107 / DK107 / THI2
  SV108 / DK008 / THI-OLD
Dòng trùng dư:                                     1
Khóa giao nhau có sai giá trị số:                   2
Khóa giao nhau có sai trạng thái:                  1
```

Những nhóm trên đo các loại vấn đề khác nhau, không cộng tất cả thành “tổng số sinh viên sai”. Chẳng hạn dòng trùng của `SV106` vẫn thuộc một khóa giao nhau; vấn đề của `SV107` đồng thời tạo một khóa thiếu và một khóa ngoài phạm vi.

Với `SV102`:

```text
Tổng kết đúng = 6,5 × 20% + 7,0 × 30% + 8,0 × 50%
              = 1,3 + 2,1 + 4,0 = 7,4

Tổng kết từ điểm nhập sai
              = 6,5 × 20% + 7,0 × 30% + 8,8 × 50%
              = 1,3 + 2,1 + 4,4 = 7,8
```

Chênh lệch tổng kết là 0,4 điểm. Không được bỏ qua chỉ vì cả hai kết quả có thể cùng nằm trên ngưỡng đạt. Bài tập chưa cung cấp quy tắc quy đổi điểm chữ hay tính điểm tích lũy, nên không tự kết luận mức thay đổi GPA hoặc xếp loại.

Sau xử lý, đợt này phải có tám khóa hiện hành đúng phạm vi, không còn khóa thiếu, ngoài phạm vi hoặc trùng; có bảy điểm số và một trạng thái `V-KP` khớp nguồn. Tám dòng đó vẫn phải vượt qua bước kiểm tra lại và duyệt theo thẩm quyền trước khi công bố.

### 6.5. Bản bàn giao đề nghị duyệt

Bảng dưới là **mẫu đầu ra sau khi đã thực hiện và kiểm tra lại các cách sửa nêu trên**, không phải xác nhận một dữ liệu thật đã được sửa. Phần chung của mỗi khóa là `Minh Lâm / CSDL201 / CSDL201-01 / HK1-2026 / CK`; cặp sinh viên, lần đăng ký và lần thi trong bảng hoàn thiện khóa. Đợt `DC-CK-01` chốt nguồn theo `ML-HV-2025.2`, chương trình `CT-CNTT-K25 v1.0`; bản nhập sau xử lý được đặt tên `BD-CK-v2`.

| Sinh viên | Lần đăng ký / lần thi | Giá trị gốc đề nghị duyệt | Căn cứ kỳ vọng | Kết luận đối chiếu trên `BD-CK-v2` |
|---|---|---|---|---|
| `SV101` | `DK101 / THI1` | 7,0 | `BB-CK-01` | Khớp |
| `SV102` | `DK102 / THI1` | 8,0 | `BB-CK-01` | Khớp; tổng kết tính lại 7,4 |
| `SV103` | `DK103 / THI1` | 5,0 | `BB-CK-01` | Đã bổ sung đúng khóa, khớp |
| `SV104` | `DK104 / THI1` | `V-KP`, không thay bằng điểm gốc 0 | `BB-CK-01` | Khớp trạng thái; giá trị tính toán CK là 0 |
| `SV105` | `DK105 / THI1` | 7,0 | `BB-CK-01` và `QD-PC-17` | Khớp nguồn điều chỉnh, lưu lịch sử 6,0 |
| `SV106` | `DK106 / THI1` | 9,0 | `BB-CK-01` | Một dòng hiện hành; lưu dấu vết loại hiệu lực dòng dư |
| `SV107` | `DK107 / THI1` | 4,0 | `BB-CK-01` | Khớp; `THI2` giữ ở phạm vi riêng |
| `SV108` | `DK108 / THI1` | 6,0 | `BB-CK-01` | Khớp; `DK008 / THI-OLD` giữ trong lịch sử đúng phạm vi |

Kết luận đề nghị: tám khóa kỳ vọng đã được giải trình, thiếu = 0, ngoài phạm vi = 0, trùng dư = 0 trong `BD-CK-v2`; không cộng các dòng lịch sử vào báo cáo này. Chỉ khi người kiểm tra xác nhận lại đúng bản `BD-CK-v2`, sổ sai lệch có đủ căn cứ và người duyệt được phân quyền chấp thuận, đợt mới được chuyển sang bước công bố theo quy trình. Nếu kết quả cũ đã công bố, phải chuyển nhánh điều chỉnh sau công bố ở mục 8.1, không dùng bản bàn giao này để mở khóa trực tiếp.

Bốn quyết định thiết kế cần bảo vệ:

1. **Đối chiếu theo khóa rồi mới theo giá trị:** tách `THI2` và lần đăng ký cũ giúp không lấy một điểm có thật để che mất kết quả `THI1` đang thiếu.
2. **Tách giá trị gốc khỏi giá trị tính toán:** `V-KP` và số 0 có thể cùng đóng góp 0 vào tổng kết nhưng có căn cứ học vụ khác nhau; cần bảo toàn khả năng giải trình.
3. **Nguồn có hiệu lực thay vì tệp mới nhất:** `QD-PC-17` được áp dụng vì đã duyệt và có hiệu lực tại mốc chốt, không phải vì tên tệp có chữ “mới”.
4. **Xác nhận gắn với phiên bản và người duyệt:** nếu `BD-CK-v2` bị sửa thành bản khác, phần xác nhận bị ảnh hưởng phải kiểm tra lại; tránh ghi đè hoặc công bố kết quả chưa được kiểm tra.

**Nhánh ngoại lệ:** nếu `QD-PC-17` chỉ là bản nháp, không thay 6,0 của `SV105` bằng 7,0. Nếu hồ sơ mâu thuẫn hoặc thiếu căn cứ về hiệu lực, giữ phần đó ở trạng thái chờ xác minh; việc duyệt phần còn lại chỉ được làm khi chính sách của Minh Lâm cho phép duyệt từng phần và danh sách giữ lại đã được tách rõ.

## 7. Sổ sai lệch và quyền sửa điểm

### 7.1. Một sai lệch phải truy được về bằng chứng

Mỗi sai lệch nên lưu tối thiểu:

| Nhóm thông tin | Nội dung |
|---|---|
| Nhận diện | Mã đợt đối chiếu, khóa kết quả đầy đủ, phiên bản bảng nhập |
| Vấn đề | Loại sai lệch, giá trị/trạng thái đang có, giá trị/trạng thái kỳ vọng |
| Căn cứ | Biên bản, trang/dòng, phụ lục hoặc quyết định có hiệu lực |
| Trách nhiệm | Người phát hiện, người xác minh, người sửa và người duyệt theo phân quyền |
| Dấu vết | Thời điểm, lý do, giá trị trước/sau, phiên bản kết quả sau sửa |
| Kết luận | Đã sửa và kiểm tra lại, chờ hồ sơ, hoặc ngoại lệ được phê duyệt |

Ví dụ cho `SV105`:

```text
Loại sai lệch:       Chưa áp dụng quyết định phúc khảo có hiệu lực
Khóa kết quả:        SV105 / DK105 / CSDL201-01 / HK1-2026 / THI1 / CK
Giá trị đang nhập:   6,0
Giá trị kỳ vọng:     7,0
Căn cứ:              BB-CK-01 và QD-PC-17, mục điều chỉnh SV105
Cách xử lý:          Tạo phiên bản điều chỉnh; không sửa mất biên bản ban đầu
Điều kiện đóng:      Đọc lại kết quả 7,0, kiểm tra tổng kết và xác nhận người duyệt
```

Không ghi mật khẩu, bản sao toàn bộ bài thi hoặc thông tin cá nhân không cần thiết vào sổ sai lệch. Khi cần tham chiếu hồ sơ nhạy cảm, dùng mã hồ sơ và quyền truy cập phù hợp thay vì phát tán bản sao cho mọi người nhận báo cáo.

### 7.2. Phân quyền theo hành động

Một cách phân trách nhiệm thường dùng, phải được cơ sở đào tạo xác nhận:

- **Người nhập điểm:** nhập từ hồ sơ được giao, khai báo nguồn và sửa lỗi nhập trong phạm vi được phép.
- **Người đối chiếu:** xác nhận khớp, mở sai lệch và kiểm tra lại; không tự thay kết quả chấm khi nguồn mâu thuẫn.
- **Đơn vị chấm thi hoặc người có thẩm quyền chuyên môn:** xác minh nội dung biên bản và lập hồ sơ sửa sai.
- **Bộ phận quản lý đào tạo hoặc khảo thí:** kiểm tra hồ sơ, thẩm quyền và điều kiện công bố theo phân công thực tế.
- **Người duyệt:** chấp thuận kết quả hoặc thay đổi kết quả theo quy chế.

Nên tách người nhập và người kiểm tra độc lập ở các bước có rủi ro. Nếu quy mô đơn vị không cho phép tách hoàn toàn, phải có kiểm soát bù đã được chấp thuận, không âm thầm ghi cùng một người như hai lượt kiểm tra độc lập.

## 8. Những tình huống cần xử lý riêng

### 8.1. Bảng điểm đã khóa hoặc đã công bố

Đối chiếu phát hiện sai sau công bố không có nghĩa là được mở khóa và sửa trực tiếp. Cần xác định:

1. Người có quyền chấp thuận điều chỉnh sau công bố.
2. Hồ sơ điều chỉnh bắt buộc và lý do thay đổi.
3. Các bản trích xuất, bảng điểm tích lũy, quyết định học vụ đã dùng kết quả cũ.
4. Cách thông báo và phát hành bản điều chỉnh theo chính sách của trường.

Lưu được giá trị cũ, giá trị mới, người phê duyệt và thời điểm hiệu lực. “Đã sửa trong hệ thống” chưa đủ nếu bảng điểm hoặc quyết định liên quan vẫn dựa trên bản cũ.

### 8.2. Hai người cùng sửa trong lúc đối chiếu

Nếu người nhập sửa bản đang kiểm tra sau khi người đối chiếu xác nhận, phải phát hiện phiên bản đã thay đổi. Không áp dụng bản sửa dựa trên dữ liệu cũ rồi ghi đè một điều chỉnh mới hơn. Cần kiểm tra lại nguồn và phiên bản hiện hành, sau đó mới xác nhận phạm vi thay đổi.

Với nhập theo lô, từng dòng hoặc cả lô phải có kết quả xử lý rõ ràng. Không báo “nhập thành công” cho cả đợt khi một số dòng bị từ chối. Chính sách cho phép duyệt từng phần hay bắt buộc hoàn tất cả lớp phải được xác định trước; các dòng đang chờ xác minh không được trộn vào tập đã được duyệt.

### 8.3. Học lại, thi lại và công nhận tín chỉ

Một sinh viên có thể có nhiều kết quả hợp lệ của cùng học phần:

- Hai lần đăng ký ở hai kỳ khác nhau do học lại.
- Nhiều lần thi trong một lần đăng ký nếu quy chế cho phép.
- Kết quả được công nhận từ nơi khác theo quyết định riêng.

Đối chiếu phải xác nhận từng kết quả theo nguồn tương ứng. Không tự lấy điểm cao nhất, điểm mới nhất hoặc tín chỉ được công nhận để thay một dòng chấm thi còn thiếu. Việc chọn kết quả dùng cho bảng điểm tích lũy là bước áp dụng chính sách riêng, gắn với chương trình và phiên bản quy chế của sinh viên.

### 8.4. Điểm thay đổi ảnh hưởng học phần tiếp theo

Điểm được điều chỉnh có thể thay đổi việc thỏa điều kiện tiên quyết theo chương trình áp dụng cho khóa. Cần chuyển đúng sự kiện điều chỉnh sang quy trình kiểm tra điều kiện học vụ hoặc đăng ký học phần và lưu lại tác động.

Không suy ra rằng một điểm mới đạt sẽ tự mang lại chỗ trong lớp đã đủ suất. Suất học và danh sách chờ được giải quyết bằng chính sách đăng ký riêng; phải kiểm tra lại điều kiện và sức chứa tại thời điểm xử lý, tránh cho hai sinh viên cùng nhận suất cuối. Tương tự, việc mất điều kiện tiên quyết sau sửa điểm không tự cho phép xóa đăng ký đã được duyệt nếu chưa có căn cứ và thẩm quyền xử lý. Khi kết quả điều chỉnh dẫn tới yêu cầu đăng ký mới, quy trình đăng ký còn phải kiểm tra trùng lịch lớp học phần và lịch thi theo chính sách áp dụng; chức năng đối chiếu điểm chỉ chuyển căn cứ điều chỉnh, không bỏ qua các kiểm tra đó.

## 9. Tiêu chí nghiệm thu cho chức năng đối chiếu

Các tiêu chí dưới đây giúp kiểm tra đúng hành vi nghiệp vụ, không chỉ kiểm tra màn hình có báo lỗi:

| Tình huống | Kết quả mong đợi |
|---|---|
| Cùng khóa, nguồn `7,0`, bảng nhập giá trị số `7` | Khớp về giá trị nếu mẫu cho phép cách biểu diễn đó |
| Thiếu lần thi trong dòng nhập | Chặn kết luận khớp; không tự đoán từ mã sinh viên |
| Cùng sinh viên, học phần nhưng khác lần đăng ký | Không ghép thành một kết quả; chỉ ra thiếu/ngoài phạm vi tương ứng |
| Hai dòng cùng khóa, cùng 9,0 | Báo trùng; không chấp nhận chỉ vì giá trị giống nhau |
| Nguồn `V-KP`, bảng nhập số 0 không có trạng thái | Báo sai trạng thái; không coi tương đương ở tầng dữ liệu gốc |
| Có đơn phúc khảo nhưng chưa có quyết định có hiệu lực | Giữ nguồn hiện hành; thể hiện hồ sơ đang xử lý theo chính sách |
| Quyết định phúc khảo đã có hiệu lực trước mốc chốt | Dùng kết quả điều chỉnh làm kỳ vọng, giữ tham chiếu bản gốc |
| Biên bản không đọc rõ hoặc có hai nguồn mâu thuẫn | Chuyển chờ xác minh, không tự chọn giá trị |
| Sửa điểm thành phần | Kiểm tra lại kết quả dẫn xuất; không chỉ sửa ô điểm gốc |
| Bảng nhập đổi phiên bản sau khi đã đối chiếu | Hủy hiệu lực xác nhận cho phần bị thay đổi và yêu cầu kiểm tra lại |
| Một số dòng nhập lô bị từ chối | Báo rõ từng dòng và trạng thái lô; không báo toàn bộ thành công |
| Sửa điểm đã công bố | Yêu cầu quy trình điều chỉnh sau công bố, đủ thẩm quyền và lịch sử |

Một đợt có thể được coi là hoàn tất đối chiếu khi:

- Phạm vi, phiên bản nguồn và chính sách áp dụng đã xác định.
- Mọi khóa kỳ vọng được giải trình; không còn sai lệch chưa xử lý trong tập đề nghị duyệt.
- Điểm, trạng thái và kết quả tính toán trong phạm vi đã kiểm tra lại.
- Những dòng bị giữ lại được nhận diện rõ, có người chịu trách nhiệm và không bị công bố nhầm.
- Hồ sơ xác nhận gắn với đúng phiên bản kết quả; quyền duyệt và quyền công bố được kiểm tra riêng.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân / hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Chấp nhận vì số dòng bằng danh sách dự thi | Một dòng trùng hoặc ngoài phạm vi có thể bù số lượng cho dòng thiếu, như tám dòng của sản phẩm mẫu | Sai: chỉ đếm dòng. Đúng: đối chiếu tập khóa hai chiều và báo riêng khóa thiếu, ngoài phạm vi, trùng dư |
| Ghép bằng họ tên hoặc mã sinh viên + học phần | Không phân biệt người trùng tên, học lại và nhiều lần thi, dẫn đến điểm đúng nhưng sai kết quả | Bắt buộc xác minh lần đăng ký, lớp, kỳ, lần thi, thành phần; dòng thiếu khóa phải chờ xác minh, không ghép gần đúng |
| Chuyển ô trống hoặc `V-KP` thành điểm gốc 0 | Mất phân biệt chưa có kết quả, vắng thi và bài được chấm 0; có thể đóng nhầm hồ sơ chờ thi bổ sung | Dùng danh mục trạng thái đã duyệt, giữ giá trị gốc; chỉ quy đổi thành 0 ở tầng tính toán nếu chính sách yêu cầu |
| Lấy bản nháp phúc khảo hoặc tệp mới nhất làm nguồn | Trộn ý kiến đang xử lý với quyết định có hiệu lực, tạo điều chỉnh chưa được phép | Kiểm tra đúng người, lần thi, thẩm quyền và hiệu lực tại mốc chốt; giữ liên kết biên bản cũ và chờ kết luận khi mâu thuẫn |
| Bỏ chênh lệch nhỏ hoặc chỉ sửa điểm cuối kỳ | Làm tròn sớm và không tính lại tổng kết có thể để lại kết quả dẫn xuất sai dù ô điểm gốc đã đúng | So độ chính xác theo chính sách, không tự đặt dung sai; tính lại thành phần có trọng số, điểm quy đổi và tác động thuộc phạm vi |
| Đóng sai lệch vì người nhập báo đã sửa hoặc sửa thẳng bảng đã công bố | Xác nhận gắn bản cũ, mất lịch sử và có thể bỏ sót quyết định học vụ đang dùng điểm sai | Đọc lại đúng phiên bản sau sửa, lưu trước/sau và căn cứ; với bản công bố phải theo luồng điều chỉnh có thẩm quyền, rà soát đầu ra đã phát hành |

## Bài thực hành

Bốn bài dưới đây là **các ca độc lập**, không cộng dồn với nhau hoặc với tám sinh viên của sản phẩm mẫu. Đều dùng Học viện Minh Lâm, khóa `K2025`, chương trình `CT-CNTT-K25 v1.0`, chính sách giả định `ML-HV-2025.2`. Mỗi bài cung cấp thêm quy tắc cần thiết để tự giải; không suy chúng thành quy định cho cơ sở đào tạo khác.

### Bài 1. Ghép đúng người trước khi so điểm

- Đầu vào chung: học phần `CSDL201`, lớp `CSDL201-02`, kỳ `HK1-2026`, lần thi `THI1`, thành phần `CK`. Hai người cùng tên Nguyễn An nhưng có mã `SV201 / DK201` và `SV202 / DK202`; biên bản đã ký lần lượt ghi 6,0 và 8,0. Bảng nhập đúng các khóa này nhưng lần lượt ghi 8,0 và 6,0. Không có hồ sơ điều chỉnh, trùng hoặc ngoài phạm vi.
- Yêu cầu đầu ra: lập hai dòng sổ sai lệch gồm khóa, giá trị đang có, giá trị kỳ vọng, cách sửa và điều kiện đóng; báo số khóa thiếu, ngoài phạm vi và sai giá trị. Giải thích vì sao không sửa bằng cách đổi tên hai dòng.

### Bài 2. Phân biệt điểm 0, vắng thi và phúc khảo đang mở

- Đầu vào chung: lớp `CSDL201-03`, kỳ `HK1-2026`, `THI1 / CK`; ba khóa đúng gồm `SV301 / DK301`, `SV302 / DK302`, `SV303 / DK303`.
- Nguồn có hiệu lực: `SV301` có điểm chấm 0,0; `SV302` có trạng thái `V-KP`; `SV303` có điểm 6,0 và một bản nháp phúc khảo 7,0 chưa duyệt. Bảng nhập tương ứng: ô trống; điểm gốc 0,0 không trạng thái; điểm 7,0. Theo chính sách bài này, `V-KP` quy đổi 0 khi tính toán, bản nháp không làm thay đổi điểm hiện hành.
- Yêu cầu đầu ra: lập bảng ba dòng giá trị/trạng thái đúng cần lưu, giá trị CK dùng tính toán và cách xử lý hồ sơ; nêu dòng nào được coi là đã có điểm số và dòng nào là vắng thi.

### Bài 3. Phiên bản đã kiểm tra không bao phủ thay đổi mới

- Đầu vào: khóa `SV401 / DK401 / CSDL201-04 / HK1-2026 / THI1 / CK`. Bản `v12` có CK 7,0, đã đối chiếu với biên bản và đã công bố. Sau mốc chốt `v12`, quyết định phúc khảo hợp lệ thay CK thành 8,0; người nhập tạo `v13` với CK 8,0 nhưng chưa kiểm tra lại hoặc duyệt điều chỉnh sau công bố. QT = 7,0; GK = 6,0, trọng số QT/GK/CK = 20%/30%/50%, làm tròn tổng kết một lần đến một chữ số thập phân.
- Yêu cầu đầu ra: tính tổng kết cũ và mới, viết hai tiêu chí Given–When–Then cho xác nhận theo phiên bản và điều chỉnh sau công bố; xác định việc nào còn thiếu trước khi phát hành bảng điểm mới. Không cần tính GPA vì chưa có quy tắc quy đổi.

### Bài 4. Thiết kế bàn giao từng phần khi nguồn còn mâu thuẫn

- Đầu vào chung: học phần `CSDL201`, lớp `CSDL201-05`, kỳ `HK1-2026`, `THI1 / CK`. Danh sách kỳ vọng có bốn khóa `SV501 / DK501`, `SV502 / DK502`, `SV503 / DK503`, `SV504 / DK504`. Các nguồn hợp lệ lần lượt là 7,0; 4,0; `V-KP`; riêng `SV504` có hai hồ sơ cùng được trình là có hiệu lực nhưng ghi 6,0 và 8,0, chưa có kết luận ưu tiên.
- Bảng nhập có bốn dòng: `SV501 / DK501` = 7,0; `SV503 / DK503` = điểm gốc 0,0 không trạng thái; `SV504 / DK504` = 6,0; `SV505 / DK505` = 8,0 từ một quyết định công nhận tín chỉ khác, không thuộc danh sách thi này. Mỗi dòng xuất hiện một lần. Theo chính sách của ca này, có thể duyệt từng phần sau kiểm tra lại, nhưng các dòng chờ xác minh phải tách khỏi tập đề nghị duyệt; nguồn mâu thuẫn không được tự chọn.
- Yêu cầu đầu ra: báo các số kiểm soát trước xử lý; lập bảng quyết định cho bốn khóa kỳ vọng và dòng ngoài phạm vi; liệt kê tập có thể chuyển duyệt sau sửa, tập giữ lại cùng căn cứ và người cần xác minh. Nêu điều kiện tránh biến công nhận tín chỉ thành điểm của lần thi đang thiếu.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Bài 1:** Hai sai lệch có cùng phần khóa `CSDL201-02 / HK1-2026 / THI1 / CK`: `SV201 / DK201` đang 8,0 → kỳ vọng 6,0; `SV202 / DK202` đang 6,0 → kỳ vọng 8,0. Căn cứ là từng dòng biên bản đã ký; sửa đúng giá trị trên mỗi khóa, ghi trước/sau và người sửa. Đóng từng sai lệch khi người kiểm tra đọc lại đúng điểm trên bản sau sửa theo nguồn. Thiếu = 0, ngoài phạm vi = 0, sai giá trị = 2. Không đổi tên hay mã để hợp thức hóa vì hai khóa đã xác định đúng người, lỗi nằm ở điểm bị chép chéo.
2. **Bài 2:** `SV301` lưu điểm gốc 0,0, CK tính toán 0,0; đây là bài đã chấm 0 chứ không phải chưa nhập. `SV302` lưu `V-KP`, CK quy đổi 0 theo chính sách; không ghi 0 như điểm gốc vì sẽ mất căn cứ vắng. `SV303` giữ điểm hiện hành 6,0, CK tính toán 6,0; sửa 7,0 về nguồn hiện hành, liên kết hồ sơ phúc khảo đang mở và chờ quyết định hợp lệ. Chỉ `SV301`, `SV303` có điểm số hiện hành; `SV302` là trạng thái vắng đã được xác nhận. Cả ba dòng nhập ban đầu đều có sai lệch về giá trị hoặc trạng thái.
3. **Bài 3:** Tổng kết cũ = 7,0 × 20% + 6,0 × 30% + 7,0 × 50% = 6,7. Tổng kết mới = 1,4 + 1,8 + 4,0 = 7,2, chênh 0,5. Tiêu chí thứ nhất: **Given** xác nhận đối chiếu chỉ gắn `v12`, **When** `v13` xuất hiện, **Then** không kế thừa xác nhận cho phần thay đổi; đối chiếu `v13` với quyết định mới và tính lại tổng kết. Tiêu chí thứ hai: **Given** `v12` đã công bố, **When** đề nghị phát hành kết quả điều chỉnh, **Then** chỉ phát hành khi có phê duyệt sau công bố đúng thẩm quyền và lưu lịch sử hai phiên bản. Còn thiếu kiểm tra lại `v13`, hồ sơ duyệt, rà soát bảng điểm/đầu ra đã dùng 6,7 và phát hành/thông báo bản điều chỉnh theo chính sách. Nhập đúng 8,0 chưa hoàn tất các bước đó.
4. **Bài 4:** Trước xử lý: kỳ vọng = 4, dòng vật lý = 4, khóa phân biệt = 4, khóa giao nhau = 3; thiếu = 1 (`SV502 / DK502`), ngoài phạm vi = 1 (`SV505 / DK505`), trùng dư = 0. `SV501` khớp; `SV502` phải bổ sung 4,0; `SV503` phải khôi phục `V-KP`; `SV504` chờ xác minh nguồn, chưa được kết luận 6,0 hay 8,0 là đúng. Ghi sai trạng thái = 1 và nguồn mâu thuẫn = 1 riêng, không cộng chúng với thiếu/ngoài phạm vi thành số người sai. Sau sửa và kiểm tra lại đúng phiên bản, có thể đề nghị duyệt tập `SV501–SV503` theo chính sách duyệt từng phần; `SV504` giữ lại, giao đơn vị chấm thi và người có thẩm quyền kết luận hồ sơ ưu tiên. Dòng `SV505` tách khỏi đợt nhưng bảo toàn quyết định công nhận tín chỉ ở phạm vi riêng. Không đổi khóa hoặc gán kết quả công nhận đó cho `SV502`: công nhận tín chỉ không chứng minh điểm của `THI1`.

</details>

## Câu hỏi tự kiểm tra

1. Tại sao số dòng bằng số người dự thi vẫn có thể thiếu kết quả?
2. Vì sao điểm 0,0 không đủ để biểu diễn mọi trường hợp vắng hoặc chưa có điểm?
3. Khi nào một quyết định phúc khảo trở thành nguồn kỳ vọng thay cho điểm ban đầu?
4. Làm thế nào để phát hiện điểm đúng nhưng nhập nhầm lần học lại hoặc lần thi?
5. Nếu điểm cuối kỳ đã đúng biên bản nhưng điểm tổng kết sai, phần nào của quy trình còn thiếu?
6. Sau khi sửa điểm đã công bố, những kết quả hoặc quyết định nào cần được rà soát lại?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Dòng trùng và dòng ngoài phạm vi có thể bù số lượng cho khóa còn thiếu. Phải so tập khóa hai chiều và tính trùng dư riêng, vì tổng dòng chỉ kiểm tra số lượng vật lý.
2. Điểm chấm 0, vắng thi, chưa nhập và chờ thi bổ sung có căn cứ cùng cách xử lý khác nhau. Một phép quy đổi số không được xóa trạng thái gốc, nếu không có thể công bố hoặc đóng hồ sơ sai.
3. Khi quyết định đúng đối tượng, được duyệt đúng thẩm quyền, có hiệu lực tại mốc chốt và chính sách áp dụng cho phép thay kết quả. Đơn phúc khảo, bản nháp hay ngày sửa tệp không đáp ứng các điều kiện đó.
4. So đầy đủ khóa lần đăng ký, lớp, kỳ, lần thi và thành phần trước khi so điểm. Cùng một con số hoặc cùng học phần không đủ vì mỗi lần học/thi có nguồn và lịch sử riêng.
5. Thiếu kiểm tra kết quả dẫn xuất: trọng số, thành phần, độ chính xác, thời điểm làm tròn và chính sách áp dụng. Cần tính lại các tầng thuộc phạm vi; điểm gốc đúng không bảo đảm công thức hoặc kết quả được chọn cho bảng tích lũy đúng.
6. Rà soát bảng điểm học kỳ/tích lũy, đầu ra đã phát hành, quyết định cảnh báo, điều kiện tiên quyết, công nhận tín chỉ hoặc xét tốt nghiệp có sử dụng điểm đó, tùy phạm vi thực tế. Chuyển tác động sang đúng đơn vị xử lý và giữ lịch sử; không tự hủy đăng ký, chiếm suất cuối hay sửa quyết định liên quan ngoài thẩm quyền.

</details>

## Checklist nghiệm thu

- [ ] Chốt được cơ sở đào tạo, lớp học phần, kỳ, lần thi, thành phần và danh sách kết quả kỳ vọng; không nhập lẫn kỳ/lần học cũ.
- [ ] Gắn đúng chương trình áp dụng cho khóa, đề cương và phiên bản chính sách hiệu lực; không chọn bản mới nhất một cách mặc định.
- [ ] Mỗi kết quả truy được đến biên bản đủ trang và hồ sơ điều chỉnh hợp lệ; hồ sơ khó đọc hoặc mâu thuẫn có luồng giữ lại.
- [ ] Khóa kết quả đủ nhận diện, không ghép bằng họ tên; số khóa thiếu, ngoài phạm vi và trùng dư được báo tách biệt.
- [ ] Độ chính xác lưu, thang điểm và chuẩn hóa được kiểm tra; không tự đặt dung sai hoặc làm tròn để che sai lệch.
- [ ] Phân biệt điểm 0, ô trống, vắng thi và chờ xử lý; giá trị quy đổi không ghi đè trạng thái gốc.
- [ ] Quyết định phúc khảo chỉ được áp dụng khi đúng thẩm quyền và mốc hiệu lực; bản gốc cùng lịch sử vẫn truy xuất được.
- [ ] Tính lại kết quả dẫn xuất sau sửa, ghi rõ phạm vi đã kiểm tra và tác động học vụ cần chuyển tiếp.
- [ ] Người kiểm tra đọc lại đúng phiên bản sau sửa; thay đổi đồng thời làm mất hiệu lực xác nhận ở phần bị ảnh hưởng.
- [ ] Sổ sai lệch đủ trước/sau, căn cứ, người xử lý và người duyệt; tập giữ lại không nằm trong tập đề nghị công bố.
- [ ] Bản đã công bố chỉ điều chỉnh theo luồng được phép; các bản trích xuất và quyết định phụ thuộc được rà soát.
- [ ] Báo cáo bàn giao chỉ chứa thông tin cần thiết, có quyền truy cập phù hợp và không lộ bài thi hoặc dữ liệu cá nhân thừa.

## Ghi nhớ

Nguyên tắc chốt: **chỉ xác nhận khớp khi đúng khóa, đúng nguồn có hiệu lực, đúng giá trị hoặc trạng thái và đúng phiên bản đã kiểm tra.** Sửa một ô điểm chưa kết thúc công việc nếu căn cứ phê duyệt, lịch sử thay đổi hoặc kết quả học vụ liên quan còn chưa được xử lý.

## Tài liệu tham khảo

1. **Bộ Giáo dục và Đào tạo, Thông tư 08/2021/TT-BGDĐT ban hành Quy chế đào tạo trình độ đại học**. Tra cứu tại [cổng Bộ GDĐT](https://moet.gov.vn/).
   - Dùng để đối chiếu khung đánh giá kết quả học tập, xử lý học lại và công nhận kết quả; khi triển khai phải xác minh văn bản sửa đổi, phạm vi áp dụng cùng quy chế cụ thể của cơ sở, không suy các mã trạng thái giả định trong bài là quy định quốc gia.
2. **European Commission, ECTS Users’ Guide 2015**, các phần về đánh giá, phân bố điểm và Transcript of Records. Tra cứu tại [European Education Area](https://education.ec.europa.eu/).
   - Dùng để tham khảo cách mô tả minh bạch kết quả và hồ sơ học tập khi chuyển đổi/công nhận tín chỉ; không dùng làm công thức quy đổi bắt buộc cho Minh Lâm.
3. **1EdTech, OneRoster 1.2 Specification – Gradebook Service**. Tra cứu tại [OneRoster Standards](https://www.1edtech.org/standards/oneroster).
   - Dùng để phân biệt đối tượng đánh giá và kết quả gắn với người học khi trao đổi bảng điểm; chuẩn trao đổi không thay thế biên bản chấm thi, quyết định phúc khảo hoặc thẩm quyền duyệt tại cơ sở đào tạo.
