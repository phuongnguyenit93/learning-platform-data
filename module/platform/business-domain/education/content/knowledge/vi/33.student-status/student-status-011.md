# Nghiệm thu thay đổi trạng thái giữa kỳ có lớp đang học

> **Trọng tâm bài học:** kiểm chứng một quyết định học vụ giữa kỳ trên đúng hồ sơ chương trình, từng lần đăng ký, lần thi, sức chứa và sổ học phí. **Nguyên tắc cốt lõi:** chỉ nghiệm thu hoàn tất khi quyền và nghĩa vụ trong phạm vi quyết định đã khớp với mốc hiệu lực và phiên bản chính sách của cơ sở, đồng thời lịch sử học tập vẫn truy vết được.

## Mục tiêu học tập

- Phân biệt học phần, lớp học phần, kỳ học, lần đăng ký và lần thi khi xác định đối tượng chịu tác động của quyết định.
- Lập ma trận kết quả mong đợi theo hồ sơ chương trình/khóa, phiên bản chính sách và mốc hiệu lực, kể cả quyết định tương lai hoặc hồi tố.
- Kiểm chứng sức chứa, chỗ giữ và thứ tự danh sách chờ khi có hai yêu cầu tranh cùng suất cuối.
- Đối soát ghi giảm, công nợ và số dư có tới từng lần đăng ký; phát hiện xử lý lặp và việc gán sai điểm thi.
- Thiết kế bằng chứng nghiệm thu cho sự cố đồng bộ và lần trở lại học, có kiểm tra tiên quyết, trùng lịch và công nhận tín chỉ theo chương trình áp dụng.

## 1. Bài toán cần nghiệm thu

Một quyết định bảo lưu, tạm dừng học, thôi học hoặc trở lại học có thể có hiệu lực khi người học vẫn đang nằm trong danh sách lớp học phần. Thay đổi nhãn “đang học” thành “bảo lưu” trên hồ sơ không chứng minh rằng nghiệp vụ đã hoàn tất. Người học có thể vẫn dự thi, tiếp tục bị tính chuyên cần, chiếm chỗ của lớp hoặc bị thu học phí sai nếu các hệ thống liên quan chưa xử lý đúng.

Ngược lại, xóa toàn bộ đăng ký khi đổi trạng thái cũng sai: lần học trước, điểm đã được duyệt, nghĩa vụ học phí và căn cứ ra quyết định vẫn phải truy vết được. Nghiệm thu phải kiểm tra **hiệu lực của quyết định và kết quả trên từng đối tượng bị ảnh hưởng**, không chỉ kiểm tra một trường trạng thái.

Bài này tập trung vào nghiệm thu nghiệp vụ giáo dục và đào tạo: quyết định học vụ tác động thế nào đến lần đăng ký, lớp đang học, lần thi, điểm, học phí và quyền học tiếp. Các kỹ thuật BA cơ bản không được trình bày lại.

> Mọi mã cơ sở, quy định, ngày tháng và số tiền trong bài là dữ liệu giả lập để học tập, không phải quy định chung của các trường. Khi áp dụng thực tế, phải thay bằng quy chế của đúng cơ sở đào tạo, phạm vi chương trình và phiên bản chính sách đã được phê duyệt.

## 2. Khóa nghĩa của các đối tượng trước khi viết kết quả mong đợi

| Đối tượng | Ý nghĩa trong nghiệm thu | Điều không được đánh đồng |
|---|---|---|
| Trạng thái học tập | Tình trạng của người học trong một hồ sơ đào tạo/chương trình cụ thể, có khoảng hiệu lực | Không mặc nhiên là trạng thái của tài khoản, của mọi chương trình hay mọi đăng ký |
| Học phần | Đơn vị học thuật trong danh mục, có mã và số tín chỉ | Không phải một nhóm sinh viên học cùng giảng viên ở một giờ cụ thể |
| Lớp học phần | Một lần tổ chức giảng dạy học phần trong kỳ học, có lịch, sức chứa và danh sách người học | Một học phần có thể có nhiều lớp; rời một lớp không có nghĩa là xóa học phần khỏi chương trình |
| Kỳ học | Khoảng tổ chức đào tạo và xử lý học vụ | Không dùng riêng mã kỳ để suy ngày có hiệu lực của quyết định |
| Lần đăng ký | Quan hệ của người học với một lớp học phần, có mã riêng, trạng thái và lịch sử | Lần học lại không ghi đè lần đăng ký đã trượt hoặc đã rút trước đó |
| Lần thi | Một lần được xét dự thi hoặc tham dự một đợt thi cụ thể, gắn với căn cứ đủ điều kiện | Không tự động mất lịch sử vì lần đăng ký hiện tại chuyển trạng thái |
| Kết quả học tập | Điểm thành phần, điểm tổng kết, điểm đã khóa và quá trình điều chỉnh/phúc khảo | Điểm đã nhập không nhất thiết là tín chỉ đã được công nhận |
| Công nhận tín chỉ | Quyết định công nhận kết quả đáp ứng một phần của chương trình áp dụng | Không phải một lần đăng ký lớp tại cơ sở và không tự sinh lần thi nội bộ |

Phạm vi khóa nghiệm thu nên đủ để xác định người học, cơ sở, hồ sơ chương trình/khóa, quyết định và phiên bản quyết định. Chỉ khóa theo mã sinh viên là chưa đủ nếu sinh viên theo học đồng thời hai chương trình.

### Hai loại thời điểm phải phân biệt

- **Thời điểm ghi nhận:** khi cán bộ phê duyệt hoặc nhập quyết định vào hệ thống.
- **Thời điểm có hiệu lực:** mốc bắt đầu áp dụng trạng thái mới theo quyết định.

Ví dụ quyết định được duyệt ngày 12/03 nhưng có hiệu lực từ 15/03: người học vẫn giữ quyền phù hợp với trạng thái cũ trước mốc 15/03. Trường hợp quyết định được nhập ngày 18/03 nhưng có hiệu lực từ 15/03 phải được đánh dấu xử lý hồi tố, không được giả vờ các thao tác ngày 16/03 chưa từng xảy ra.

## 3. Bộ dữ kiện nghiệm thu dùng xuyên suốt

### 3.1. Cơ sở, chương trình và phiên bản chính sách

Bộ dữ kiện thuộc **Cơ sở đào tạo Minh Hòa**, hồ sơ chương trình `HS-CNTT-02601`, khóa tuyển sinh 2026, chương trình áp dụng `CT-CNTT-2026-v2`, kỳ `2027-1`. Kỳ học bắt đầu ngày 01/02/2027 và kết thúc ngày 30/06/2027. Mọi mốc trong bộ này sử dụng múi giờ `Asia/Ho_Chi_Minh` (`UTC+07:00`).

Phiên bản chính sách giả lập `MH-HV-2027.1` quy định riêng cho bộ dữ kiện:

1. Quyết định bảo lưu giữa kỳ phải được phê duyệt bởi người có thẩm quyền; yêu cầu đang chờ duyệt không làm thay đổi quyền học.
2. Từ mốc có hiệu lực, các lần đăng ký đang học thuộc hồ sơ trong phạm vi quyết định chuyển sang `DỪNG_DO_BẢO_LƯU`. Trạng thái này không được quy đổi thành “trượt”, “hoàn thành” hoặc “rút tự nguyện”.
3. Điểm thành phần và chuyên cần trước mốc hiệu lực được giữ làm lịch sử, nhưng không tự sinh điểm tổng kết hay tín chỉ đạt cho lần đăng ký đã dừng. Các thao tác có thời điểm nghiệp vụ từ mốc hiệu lực trở đi bị chặn theo quyền tương ứng.
4. Các lần thi chưa diễn ra của lần đăng ký bị dừng chuyển sang `KHÔNG_ĐỦ_ĐIỀU_KIỆN_DO_BẢO_LƯU`; không ghi nhận vắng thi hay điểm 0. Lần thi đã diễn ra trước mốc đó và điểm đã khóa được bảo toàn, trừ khi có quyết định điều chỉnh riêng.
5. Việc bảo lưu không xóa công nhận tín chỉ đã có, không đổi chương trình áp dụng và không áp dụng sang hồ sơ chương trình khác.
6. Với nhóm lớp trong bộ dữ kiện, lần đăng ký đã dừng không chiếm sức chứa. Nếu lớp còn trong cửa sổ nhận bổ sung thì xử lý danh sách chờ theo chính sách tuyển vào lớp; nếu đã đóng, chỗ trống không đồng nghĩa với việc tự mở lại đăng ký.
7. Trở lại học không tự khôi phục các lớp đã dừng. Người học phải được xét đăng ký theo chương trình áp dụng, điều kiện tiên quyết, trùng lịch và sức chứa tại thời điểm đăng ký mới.
8. Phúc khảo cho lần thi đã thi trước ngày bảo lưu vẫn được tiếp nhận trong thời hạn quy định. Quyền phúc khảo không đồng nghĩa với quyền tham gia một lần thi mới khi đang bảo lưu.

Chính sách học phí giả lập `MH-HP-2027.1` quy định: riêng các lớp đủ điều kiện trong bảng dưới, bảo lưu có hiệu lực ngày 15/03 được ghi giảm 50% học phí gốc; chưa có phí khác hay hoàn tiền đã thực hiện. Ghi giảm công nợ và hoàn tiền là hai nghiệp vụ khác nhau.

Không suy quy tắc của “thôi học”, “đình chỉ” hoặc “tạm dừng do nợ học phí” từ các quy tắc bảo lưu này. Nếu sản phẩm hỗ trợ các loại quyết định đó, cơ sở phải cung cấp ma trận chính sách riêng trước khi kết luận nghiệm thu đạt.

### 3.2. Hồ sơ ban đầu

Sinh viên `SV02601` đang học trong `HS-CNTT-02601`. Quyết định `QD-BL-017`, phiên bản 1, được duyệt ngày 12/03/2027 lúc 10:00, có hiệu lực **15/03/2027 lúc 00:00**. Phạm vi là hồ sơ chương trình này, không phải mọi chương trình của sinh viên.

| Mã | Dữ kiện trước khi thực hiện quyết định |
|---|---|
| `CT-CNTT-2026-v2` | Cấu trúc dữ liệu, mã học phần `CTDL`, 3 tín chỉ; tiên quyết là Lập trình cơ sở `LTCB` đã đạt hoặc được công nhận tương đương |
| `CN-014` | Công nhận 3 tín chỉ `LTCB` cho `SV02601`, đã được duyệt trước kỳ học; được ánh xạ đúng chương trình áp dụng |
| `DK-080` | Lần đăng ký `CTDL` ở kỳ `2026-2`, kết quả không đạt; lịch sử này phải giữ nguyên |
| `DK-101` | Lần học lại `CTDL`, lớp `CTDL-A`, kỳ `2027-1`, đang học; lớp học thứ Hai 08:00–10:00, đang đủ 40/40 chỗ |
| `DK-102` | Lần đăng ký Xác suất `XS`, 2 tín chỉ, lớp `XS-B`, kỳ `2027-1`, đang học; thứ Ba 08:00–10:00 |
| Điểm thành phần `DK-101` | Điểm bài tập 7,0 được duyệt ngày 10/03; chưa có điểm tổng kết |
| `THI-101` | Lần thi cuối kỳ của `DK-101`, tổ chức ngày 10/06; chưa diễn ra |
| `THI-080` | Lần thi của `DK-080`, đã thi và khóa điểm ở kỳ cũ; còn một yêu cầu phúc khảo hợp lệ đang xử lý theo dữ kiện của ca kiểm thử |
| Hồ sơ thứ hai | `HS-NN-02601` của cùng sinh viên, chương trình ngoại ngữ; nằm ngoài phạm vi quyết định |

Để kiểm thử tranh suất, dùng cấu hình ngoại lệ đã được duyệt trong bộ dữ kiện: `CTDL-A` nhận bổ sung đến 16/03/2027 lúc 17:00. Danh sách chờ có `SV02602` đứng đầu, đã đạt `LTCB`, không trùng lịch và đủ các điều kiện khác. `SV02603` đồng thời tìm cách đăng ký trực tiếp suất cuối.

Chính sách danh sách chờ giả lập ưu tiên người đầu hàng còn đủ điều kiện. Khi có chỗ, hệ thống tạo đề nghị giữ chỗ trong hai giờ; chỗ đang giữ được tính vào sức chứa. Chỉ khi người được đề nghị xác nhận đúng hạn mới có lần đăng ký chính thức. Người khác không được lấy chỗ đang giữ. Các quy tắc này là cấu hình kiểm thử được chỉ định, không phải mặc định của mọi cơ sở.

### 3.3. Đối soát học phí có số liệu

| Lần đăng ký | Học phí gốc | Phân bổ đã thu | Ghi giảm theo quyết định | Nghĩa vụ sau ghi giảm | Còn phải thu |
|---|---:|---:|---:|---:|---:|
| `DK-101` | 3.000.000 đ | 1.000.000 đ | 1.500.000 đ | 1.500.000 đ | 500.000 đ |
| `DK-102` | 2.000.000 đ | 1.000.000 đ | 1.000.000 đ | 1.000.000 đ | 0 đ |
| **Tổng trong phạm vi** | **5.000.000 đ** | **2.000.000 đ** | **2.500.000 đ** | **2.500.000 đ** | **500.000 đ** |

Công thức trong bộ dữ kiện là: nghĩa vụ sau điều chỉnh = học phí gốc − ghi giảm; còn phải thu = nghĩa vụ sau điều chỉnh − số đã thu được phân bổ. Không có số âm nên không phát sinh khoản phải hoàn. Việc `SV02601` đang bảo lưu không có nghĩa công nợ còn lại phải bằng 0.

## 4. Các bất biến dùng để quyết định đạt hay không đạt

### 4.1. Một quyết định, một phạm vi, một đường hiệu lực rõ ràng

Mỗi thay đổi phải truy được tới quyết định đã duyệt, phiên bản, người phê duyệt, lý do, thời điểm có hiệu lực và chính sách áp dụng. Không chấp nhận trường hợp giao diện hiển thị bảo lưu nhưng không xác định được quyết định nào gây ra thay đổi.

Hai quyết định chồng lấn phải được phát hiện và giải quyết theo thứ tự ưu tiên có căn cứ. Không dùng tùy ý “bản được nhập sau thắng” nếu cơ sở chưa quy định. Quyết định tương lai không được làm mất quyền hiện tại; quyết định bị hủy trước hiệu lực không được tiếp tục chạy vào ngày đã hẹn.

### 4.2. Không mất lịch sử, không kết luận sai kết quả học tập

- `DK-080` vẫn là lần học không đạt cũ; `DK-101` vẫn là một lần học lại riêng.
- Bài tập 7,0 của `DK-101` còn nguồn gốc, thời điểm và người duyệt; nó không biến thành kết quả đạt học phần.
- `CN-014` vẫn là quyết định công nhận tín chỉ hợp lệ; không bị xóa hoặc nhân đôi vì bảo lưu.
- Kết quả thuộc hồ sơ chương trình khác không bị thay đổi theo quyết định này.
- Hồ sơ bảo lưu không bị đưa nhầm vào danh sách “đang theo học” cho các nghiệp vụ phát sinh sau hiệu lực, nhưng lịch sử lớp vẫn có thể hiển thị người học với trạng thái đã dừng.

### 4.3. Quyền dự thi, điểm và phúc khảo được kiểm tra độc lập

Một tài khoản còn đăng nhập được không chứng minh sinh viên còn được dự thi. Một lần thi bị chặn cũng không cho phép xóa điểm của lần thi cũ. Nghiệm thu tách ít nhất ba câu hỏi:

1. Sinh viên có được tham gia **lần thi cụ thể** tại thời điểm diễn ra không?
2. Cán bộ có được ghi hoặc sửa **loại điểm cụ thể** sau hiệu lực không?
3. Sinh viên có còn quyền yêu cầu phúc khảo **kết quả đã thi trước đó** không?

Trong bộ dữ kiện, `THI-101` bị chặn; yêu cầu hợp lệ liên quan `THI-080` vẫn được xử lý. Nếu kết quả phúc khảo làm thay đổi kết quả đạt của `DK-080`, hệ thống phải xét lại theo quy tắc học vụ có liên quan, không tự động coi `DK-101` đã hoàn thành. Cách xử lý lần học lại khi lần trước được đổi thành đạt cần có chính sách riêng của cơ sở.

### 4.4. Không vượt sức chứa và không phát sinh điều chỉnh lặp

Sau khi `DK-101` dừng, lớp `CTDL-A` có 39 đăng ký chiếm chỗ. Khi đề nghị cho `SV02602` được tạo, lớp có 39 đăng ký cộng một chỗ giữ, vẫn đủ 40 chỗ. Khi xác nhận, chỗ giữ chuyển thành một đăng ký, không được cộng thành 41.

Thực hiện lại cùng quyết định, tải lại trang hoặc nhận lặp thông báo không được giải phóng thêm một chỗ, tạo thêm đề nghị hay ghi giảm học phí lần hai. Từng kết quả phải nhận diện được quyết định và phiên bản đã xử lý.

### Sơ đồ các điểm kiểm soát nghiệm thu

```mermaid
flowchart TD
    A["Nhận quyết định và phiên bản"] --> B{"Đúng thẩm quyền, phạm vi và chính sách?"}
    B -->|Không| C["Từ chối hoặc yêu cầu bổ sung căn cứ"]
    B -->|Có| D{"Đã đến mốc hiệu lực?"}
    D -->|Chưa| E["Giữ quyền hiện tại và theo dõi hủy quyết định"]
    E -->|Đến hạn và chưa bị hủy| D
    D -->|Đã đến| F["Đối soát lần đăng ký và chỗ giữ"]
    F --> G["Kiểm tra quyền học, lần thi và điểm lịch sử"]
    G --> H["Đối soát học phí theo từng lần đăng ký"]
    H --> I{"Các miền đã khớp và chạy lại không đổi kết quả?"}
    I -->|Chưa| J["Ghi nhận lỗi một phần và kiểm soát quyền tạm thời"]
    J -->|Khắc phục và đối soát lại| F
    I -->|Rồi| K["Chốt gói bằng chứng và bàn giao"]
```

Đây là luồng kiểm tra kết quả nghiệp vụ, không bắt buộc các hệ thống triển khai theo một chuỗi kỹ thuật duy nhất. Nhánh lỗi không cho phép bỏ qua mốc hiệu lực: đơn vị phụ trách phải có biện pháp kiểm soát quyền đã được duyệt trong khi chờ đối soát.

## 5. Ma trận ảnh hưởng cần chốt với đơn vị đào tạo

| Miền nghiệp vụ | Kết quả mong đợi tại mốc hiệu lực của `QD-BL-017` | Bằng chứng nghiệm thu |
|---|---|---|
| Hồ sơ đào tạo | `HS-CNTT-02601` chuyển sang bảo lưu; lưu trạng thái trước và khoảng hiệu lực | Lịch sử trạng thái, quyết định, phiên bản chính sách |
| Đăng ký học phần | `DK-101`, `DK-102` dừng đúng lý do; không xóa dòng đăng ký | Danh sách lần đăng ký trước/sau và mã lý do |
| Giảng dạy | Không phát sinh chuyên cần hoặc đánh giá thông thường cho buổi sau hiệu lực | Danh sách lớp theo ngày, thao tác thử của giảng viên |
| Sức chứa/danh sách chờ | Giải phóng đúng chỗ; áp dụng cửa sổ và thứ tự xét bổ sung | Số đăng ký chiếm chỗ, chỗ giữ, nhật ký đề nghị |
| Thi | `THI-101` không còn đủ điều kiện; không tự sinh vắng thi | Danh sách đủ điều kiện, danh sách phòng thi, trạng thái lần thi |
| Điểm/phúc khảo | Giữ điểm lịch sử, chặn nhập điểm mới không hợp lệ, cho xử lý phúc khảo được phép | Phiếu điểm và lịch sử điều chỉnh theo lần thi |
| Học phí | Một bộ ghi giảm 2.500.000 đ, công nợ còn 500.000 đ | Chứng từ ghi giảm, phân bổ thu, đối soát công nợ |
| Chương trình/tín chỉ | Giữ `CT-CNTT-2026-v2` và `CN-014` | Hồ sơ chương trình, bảng ánh xạ công nhận tín chỉ |
| Trở lại học | Không tự khôi phục lớp cũ; xét đăng ký mới theo điều kiện hiện hành phù hợp | Kết quả kiểm tra tiên quyết, lịch, sức chứa và mã lần đăng ký mới |
| Hệ thống liên quan | Cổng sinh viên, LMS, thi, tài chính nhận đúng phạm vi và hiệu lực | Trạng thái đồng bộ, xác nhận từ hệ thống đích, hàng chờ lỗi |

“Gửi thông báo thành công” không thay thế cho bằng chứng danh sách dự thi, sổ điểm hay sổ công nợ đã đúng. Nếu một hệ thống chưa hoàn tất, trạng thái xử lý phải thể hiện phần còn thiếu, không ghi toàn bộ hồ sơ là hoàn tất chỉ vì cập nhật được hồ sơ gốc.

## 6. Các ca nghiệm thu bắt buộc

### 6.1. Phê duyệt, ngày hiệu lực và ranh giới thời gian

| Mã ca | Hành động/điều kiện | Kết quả phải quan sát |
|---|---|---|
| `TT-01` | Tạo yêu cầu bảo lưu nhưng chưa phê duyệt | Trạng thái học và quyền hiện tại chưa đổi; không ghi giảm học phí, không giải phóng chỗ |
| `TT-02` | Phê duyệt ngày 12/03 với hiệu lực 15/03 | Hiển thị quyết định đã duyệt và sắp có hiệu lực; trước mốc 15/03 vẫn xử lý quyền theo trạng thái cũ |
| `TT-03` | Thực hiện giao dịch ngay trước và đúng 00:00 ngày 15/03 | Quy tắc sau hiệu lực áp dụng từ đúng mốc; có bằng chứng thời gian đủ chính xác, không chỉ ngày hiển thị |
| `TT-04` | Hủy quyết định tương lai trước mốc hiệu lực | Không chuyển bảo lưu, không thực hiện tác động phụ sau đó; lưu lịch sử hủy |
| `TT-05` | Có quyết định khác chồng khoảng hiệu lực | Không âm thầm ghi đè; đưa về luồng xử lý xung đột theo thẩm quyền và chính sách đã chốt |
| `TT-06` | Nhập quyết định ngày 18/03 nhưng hiệu lực từ 15/03 | Liệt kê nghiệp vụ 15–18/03 bị ảnh hưởng để rà soát; không xóa dấu vết hoặc tự sửa điểm đã khóa |

Với ca hồi tố, cơ sở phải xác định cách xử lý buổi học đã điểm danh, lần thi đã tham dự và khoản thu đã phát sinh. Nếu chưa có chính sách cho các tình huống đó, ca phải được ghi là chưa đủ căn cứ nghiệm thu, không tự chọn một kết quả thuận tiện cho phần mềm.

### 6.2. Lớp đang học, sức chứa và tranh suất cuối

1. Lưu ảnh chụp số liệu `CTDL-A` trước hiệu lực: 40 đăng ký chiếm chỗ, trong đó có `DK-101`, không có chỗ giữ.
2. Áp dụng quyết định, xác minh `DK-101` dừng nhưng còn lịch sử; số đăng ký chiếm chỗ còn 39.
3. Cho tiến trình danh sách chờ và yêu cầu trực tiếp của `SV02603` cạnh tranh cùng thời điểm.
4. Xác minh `SV02602` được xét trước theo chính sách giả lập; khi đề nghị được tạo, tổng đăng ký chiếm chỗ cộng chỗ giữ bằng 40.
5. `SV02603` không nhận được đăng ký hoặc chỗ giữ cho cùng suất. Thông báo phải chỉ rõ hết chỗ/đang có chỗ giữ, không trả thành công rồi thu hồi âm thầm.
6. `SV02602` xác nhận đúng hạn thì tạo đúng một lần đăng ký; đề nghị hết hiệu lực thì giải phóng đúng một chỗ giữ và xét tiếp theo chính sách.
7. Chạy lại xử lý `QD-BL-017` và xác minh sức chứa không tiếp tục giảm, không tạo thêm đề nghị.

Chạy thêm biến thể lớp đã đóng cửa nhận bổ sung: lần đăng ký dừng vẫn giải phóng sức chứa theo chính sách, nhưng không tự nhận người từ danh sách chờ. Chỗ trống về sức chứa và quyền được đăng ký là hai điều kiện khác nhau.

### 6.3. Thi, điểm và quyền xem lịch sử

- Kiểm tra danh sách thi cuối kỳ không còn `SV02601` ở trạng thái được dự `THI-101`; danh sách phòng thi và danh sách in lại phải nhất quán.
- Thử ghi nhận dự thi hoặc nhập điểm mới cho `THI-101` sau hiệu lực: bị chặn với lý do học vụ và thông tin liên hệ xử lý, không tạo điểm 0.
- Xác minh điểm bài tập 7,0 vẫn tồn tại nhưng không được dùng để cộng tín chỉ đạt cho `DK-101`.
- Đăng nhập với vai trò sinh viên: được xem lịch sử phù hợp với quyền, không đăng ký thi mới trái trạng thái. Không dùng việc khóa toàn bộ tài khoản làm cách thay thế cho việc kiểm tra quyền nghiệp vụ.
- Xử lý yêu cầu phúc khảo hợp lệ của `THI-080`: giữ luồng phê duyệt và lịch sử điểm cũ/mới; không mở lại quyền dự `THI-101` chỉ vì phúc khảo được chấp nhận.
- Kiểm tra giảng viên, khảo thí và quản lý đào tạo có cùng cách hiểu về người học đã dừng: không tính người này thành đang học, bỏ thi hoặc trượt do bảo lưu.

### 6.4. Công nợ và xử lý lặp

Đối chiếu từng `DK-101`, `DK-102` với bảng học phí, không chỉ đối chiếu tổng. Tổng có thể đúng dù ghi giảm bị gắn nhầm lớp. Chứng từ phải tham chiếu `QD-BL-017` và chính sách học phí áp dụng.

Sau lần thực hiện đầu, chạy lại cùng yêu cầu hai lần hoặc nhận lại cùng thông báo. Kết quả vẫn chỉ có khoản ghi giảm hợp lệ 1.500.000 đ và 1.000.000 đ, tổng còn phải thu 500.000 đ. Không phát sinh hoàn tiền chỉ vì có lệnh bảo lưu.

Kiểm thử riêng biến thể người học đã nộp đủ 5.000.000 đ: theo cùng giả định về ghi giảm, số dư có của người học là 2.500.000 đ. Hệ thống ghi nhận số dư/đề nghị xử lý theo chính sách, không tự coi tiền đã được hoàn. Biến thể này độc lập, không cộng số đã thu của nó vào bộ dữ kiện gốc.

## 7. Nghiệm thu khi trở lại học

Khôi phục trạng thái hồ sơ không đồng nghĩa với phục hồi mọi đăng ký đã dừng. Để kiểm thử, dùng quyết định trở lại học ở kỳ sau, giữ nguyên chương trình áp dụng `CT-CNTT-2026-v2` nếu chưa có quyết định chuyển chương trình.

| Kiểm tra | Ca đủ điều kiện | Ca phải từ chối hoặc chuyển xử lý |
|---|---|---|
| Tiên quyết | `CN-014` còn hiệu lực và được ánh xạ đáp ứng `LTCB` theo chương trình áp dụng | Tín chỉ được công nhận cho học phần khác hoặc chưa được duyệt thì không mặc nhiên đáp ứng |
| Học lại | Tạo lần đăng ký mới cho `CTDL`, liên kết được lịch sử `DK-080`, `DK-101` | Không đổi `DK-101` thành đang học ở kỳ mới; không ghi đè kết quả cũ |
| Trùng lịch | Lớp mới không xung đột với lịch đang có theo chính sách của cơ sở | Hai lớp cùng khung giờ không được nhận chỉ vì sinh viên vừa trở lại học |
| Suất học | Còn chỗ sau khi tính cả chỗ đang giữ | Lớp cũ đã được người khác nhận chỗ thì không vượt sức chứa để “khôi phục” |
| Kỳ và cửa sổ | Kỳ mới mở đăng ký và quyết định trở lại học đã có hiệu lực | Có trạng thái đang học nhưng chưa đến cửa sổ đăng ký vẫn không được nhận lớp |
| Chương trình theo khóa | Đối chiếu đúng phiên bản áp dụng cho khóa 2026 | Không dùng tự động chương trình của khóa mới nhất để bỏ qua tiên quyết hoặc đổi yêu cầu tốt nghiệp |

Nếu có quyết định chuyển chương trình, phải kiểm thử ánh xạ học phần, tín chỉ đã công nhận và học phần còn thiếu theo phiên bản đích. Thay đổi trạng thái học tập đơn thuần không đủ làm căn cứ chuyển chương trình.

## 8. Sự cố một phần, đồng thời và sửa quyết định

### 8.1. Hồ sơ gốc đã đổi nhưng hệ thống thi chưa cập nhật

Tình huống này không được nghiệm thu đạt chỉ vì cổng sinh viên hiển thị “bảo lưu”. Cần quan sát được:

- Quyết định và tác động đã hoàn tất ở đâu, còn chờ ở đâu, lỗi gì và ai chịu trách nhiệm xử lý.
- Quyền dự thi được kiểm soát theo nguồn học vụ có thẩm quyền hoặc có biện pháp chặn tạm đã được đơn vị khảo thí phê duyệt. Không để danh sách cũ trở thành giấy phép dự thi mặc nhiên.
- Khi gửi lại, hệ thống đích nhận đúng phiên bản, không tạo thao tác lặp và không để bản tin cũ đảo ngược bản mới.
- Có đối soát sau khôi phục để chứng minh từng lần đăng ký, lần thi và chứng từ đã nhất quán.

Thời gian đồng bộ chấp nhận được phải được cơ sở và các bên liên quan thống nhất trước. Không bịa một cam kết “tức thời” hoặc một số phút mặc định rồi dùng làm tiêu chí đạt. Với bộ kiểm thử, cần chứng minh tác động học vụ ở mốc hiệu lực và hoàn tất đối soát trước khi kết luận ca thành công.

### 8.2. Đăng ký hoặc nhập điểm đúng lúc quyết định có hiệu lực

Cho một yêu cầu đăng ký lớp mới bắt đầu trước mốc hiệu lực và hoàn tất sau mốc đó. Kết quả phải tuân thủ quy tắc thời điểm xác định điều kiện đã được chốt. Trong bộ dữ kiện, kiểm tra quyền tại thời điểm chốt đăng ký: nếu sinh viên đã bảo lưu thì không tạo đăng ký đang học mới. Không chấp nhận việc màn hình cũ đã mở trước đó làm căn cứ bỏ qua kiểm tra.

Tương tự, điểm được nhập sau hiệu lực nhưng khai ngày nghiệp vụ trước hiệu lực cần một luồng chỉnh sửa lịch sử có thẩm quyền và dấu vết. Không cho mọi giảng viên tự lùi ngày để vượt chặn; cũng không chặn tuyệt đối mọi điều chỉnh hợp lệ của dữ liệu cũ.

### 8.3. Thu hồi hoặc sửa quyết định sau khi đã có tác động

Không “hoàn tác” bằng cách trả về toàn bộ dữ liệu trước thay đổi. Trong thời gian bảo lưu, suất lớp có thể đã được sinh viên khác nhận, khoản ghi giảm có thể đã được hạch toán hoặc phát sinh lần điều chỉnh điểm hợp lệ.

Nghiệm thu luồng sửa/thu hồi cần quyết định mới hoặc phiên bản có căn cứ, liên kết với bản trước, cùng danh sách tác động bù trừ được duyệt:

- Học phí được điều chỉnh bằng chứng từ đối ứng, không xóa chứng từ đã ghi sổ.
- Chỗ của người học khác không bị thu hồi âm thầm; việc trở lại lớp phải kiểm tra sức chứa và thẩm quyền xử lý ngoại lệ.
- Điểm và phúc khảo hợp lệ không bị xóa; nếu cần sửa phải có luồng chuyên biệt.
- Phiên bản cũ không được tiếp tục chạy sau khi phiên bản mới đã thay thế.

Nếu cơ sở chưa quy định cách khôi phục quyền hoặc xử lý tài chính khi thu hồi quyết định, ghi rõ phần chưa đủ căn cứ. Không dùng một nút “khôi phục” để che các quyết định nghiệp vụ còn thiếu.

## 9. Hồ sơ bằng chứng và điều kiện bàn giao

Mỗi ca nên lưu tối thiểu: mã ca, dữ liệu đầu vào, hồ sơ chương trình/khóa, phiên bản chính sách, quyết định, mốc thời gian, vai trò thao tác, kết quả mong đợi, kết quả thực tế và mã chứng từ/bản ghi liên quan. Dữ liệu kiểm thử dùng mã giả lập; bằng chứng có thông tin cá nhân thực phải giới hạn người xem theo quyền.

Một gói nghiệm thu cho thay đổi trạng thái giữa kỳ cần chứng minh được:

1. Đúng thẩm quyền, đúng hồ sơ, đúng phiên bản và đúng mốc hiệu lực; ca tương lai, hồi tố, hủy và xung đột đã được xử lý theo chính sách.
2. Từng lần đăng ký đang học được xử lý đúng; học lại, kết quả cũ và công nhận tín chỉ không bị trộn lẫn.
3. Danh sách học, quyền đánh giá, quyền thi và phúc khảo khớp nhau theo phạm vi thời gian.
4. Sức chứa, chỗ giữ và danh sách chờ đúng kể cả tranh suất; chạy lại không tạo tác động kép.
5. Học phí đối soát được tới từng lần đăng ký; phân biệt ghi giảm, số dư có, công nợ và hoàn tiền.
6. Khi trở lại học, tiên quyết theo chương trình áp dụng, trùng lịch và sức chứa được kiểm tra lại; không phục hồi mù quáng lớp cũ.
7. Lỗi đồng bộ và sửa quyết định có người xử lý, có bằng chứng khép kín, không còn sai lệch nghiêm trọng bị che dưới trạng thái “thành công”.

Đơn vị đào tạo xác nhận diễn giải học vụ; đơn vị khảo thí xác nhận điều kiện thi và điểm; tài chính xác nhận sổ phí; các bên vận hành hệ thống xác nhận dữ liệu và lỗi đồng bộ. Chữ ký một bên không thay thế cho đối soát của miền nghiệp vụ khác.

## Sản phẩm mẫu: gói nghiệm thu một quyết định bảo lưu

**Đầu vào:** bộ dữ kiện gốc mục 3, `QD-BL-017` phiên bản 1, `MH-HV-2027.1`, `MH-HP-2027.1`, `CT-CNTT-2026-v2`. Gói nghiệm thu theo dõi từ lúc duyệt 12/03/2027 lúc 10:00 đến khi đối soát xong sau mốc 15/03/2027 lúc 00:00. Các kết quả dưới đây là **đầu ra mong đợi của mẫu**, không phải bằng chứng một hệ thống thật đã chạy đạt.

**Trình tự thực hiện:** lưu ảnh chụp dữ liệu ban đầu; xác minh quyết định đã duyệt nhưng chưa áp dụng sớm; thực hiện tại mốc hiệu lực; chạy ca tranh suất và quyền thi; gửi lại quyết định; cuối cùng thu bằng chứng đối soát của đào tạo, khảo thí và tài chính.

| Mã tiêu chí | Given: điều kiện | When: thao tác | Then: đầu ra phải bàn giao |
|---|---|---|---|
| `NT-01` | Đã duyệt đúng hồ sơ, chưa đến 15/03 lúc 00:00 | Kiểm tra quyền và nghĩa vụ trước hiệu lực | Chỉ ghi quyết định sắp có hiệu lực; chưa dừng `DK-101`, `DK-102`, chưa ghi giảm hoặc giải phóng chỗ |
| `NT-02` | Đến hiệu lực, quyết định chưa bị hủy | Áp dụng phiên bản 1 | `HS-CNTT-02601` bảo lưu; hai lần đăng ký dừng đúng lý do; `HS-NN-02601`, `DK-080`, `CN-014` và chương trình áp dụng giữ nguyên |
| `NT-03` | `CTDL-A` còn 39 đăng ký, cửa sổ bổ sung mở; `SV02602` đủ điều kiện | Xét danh sách chờ đồng thời với yêu cầu trực tiếp của `SV02603` | Một chỗ giữ cho `SV02602`, tổng sử dụng 40/40; không nhận `SV02603`; xác nhận đúng hạn đổi chỗ giữ thành đúng một lần đăng ký |
| `NT-04` | `THI-101` chưa diễn ra, `THI-080` có yêu cầu phúc khảo hợp lệ | Thử dự thi mới và tiếp tục phúc khảo cũ | Chặn `THI-101`, không sinh điểm 0; giữ điểm bài tập 7,0 ở `DK-101`; phúc khảo `THI-080` có lịch sử riêng, không tự hoàn thành `DK-101` |
| `NT-05` | Phân bổ đã thu lần lượt 1.000.000 đ và 1.000.000 đ | Ghi giảm và gửi lại cùng quyết định hai lần | Chỉ ghi giảm 1.500.000 đ cho `DK-101`, 1.000.000 đ cho `DK-102`; còn phải thu 500.000 đ; không tạo thêm chứng từ, chỗ giữ hoặc giải phóng chỗ lần nữa |
| `NT-06` | Các miền đã có đầu ra | Đối soát và xin xác nhận theo trách nhiệm | Bảng kết quả từng tiêu chí kèm thời gian, người thao tác, mã bản ghi/chứng từ thực tế, trạng thái các hệ thống và xác nhận của từng đơn vị phụ trách |

**Nhánh ngoại lệ:** hồ sơ đã bảo lưu nhưng khảo thí vẫn cho dự `THI-101` thì `NT-04` không đạt, cả gói chưa hoàn tất. Ghi rõ sai lệch, đơn vị xử lý và biện pháp chặn quyền được phê duyệt; sau khắc phục phải kiểm tra lại danh sách dự thi, phòng thi và bản ghi điểm. Không đổi kết luận thành đạt chỉ vì đã gửi lại thông báo.

Ba lựa chọn thiết kế cần bảo vệ khi bàn giao:

1. **Khóa theo hồ sơ và phiên bản quyết định:** tránh áp dụng sang chương trình ngoại ngữ và tránh bản tin cũ thay thế quyết định mới; bằng chứng phải chứa cả hai thông tin, không chỉ mã sinh viên.
2. **Tách chỗ giữ khỏi lần đăng ký:** phản ánh đúng khoảng đang chờ xác nhận, vẫn bảo vệ sức chứa 40; nếu chỉ đếm đăng ký thì yêu cầu trực tiếp có thể lấy nhầm chỗ đã được đề nghị.
3. **Chốt theo từng miền, không theo một nhãn chung:** học phí có thể đã đúng trong khi quyền thi còn sai. Mỗi sai lệch phải có kết quả sửa và bằng chứng tái kiểm trước khi chốt toàn bộ gói.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Duyệt ngày 12/03 là lập tức dừng học | Nhầm thời điểm ghi nhận với hiệu lực; sinh viên mất quyền sớm ba ngày | Sai: dừng ngay khi duyệt → Đúng: giữ quyền trước 15/03 lúc 00:00, kiểm thử cả hai phía của mốc hiệu lực |
| Đổi trạng thái theo mã sinh viên cho mọi chương trình | Bỏ khóa hồ sơ; `HS-NN-02601` bị dừng dù ngoài quyết định | Gắn phạm vi `HS-CNTT-02601` vào đối soát và có ca chứng minh hồ sơ ngoại ngữ không thay đổi |
| Xóa `DK-101` hoặc gộp điểm 7,0 vào `DK-080` | Nhầm học phần với lần đăng ký; mất lịch sử học lại và sai nguồn điểm | Giữ từng mã đăng ký, trạng thái dừng và nguồn điểm; trở lại học phải tạo lần đăng ký mới |
| Thấy 39 đăng ký thì nhận thêm người dù đang giữ một chỗ | Không tính chỗ giữ; tranh suất có thể làm vượt 40 hoặc phá thứ tự chờ | Kiểm tra đăng ký chiếm chỗ cộng chỗ giữ tại thời điểm chốt, xét đúng hàng chờ và lưu kết quả của cả hai yêu cầu cạnh tranh |
| Gán điểm 0 vì người bảo lưu không dự thi cuối kỳ | Dùng quy tắc vắng thi thay cho mất điều kiện dự thi | Chuyển `THI-101` sang không đủ điều kiện đúng lý do; kiểm tra không sinh điểm 0, đồng thời không chặn phúc khảo hợp lệ của `THI-080` |
| Tổng ghi giảm đúng nhưng nhận lại quyết định lại ghi thêm chứng từ | Chỉ đối soát tổng lần đầu, thiếu nhận diện lần xử lý theo quyết định/phiên bản | Đối chiếu từng `DK-101`, `DK-102`, gửi lại cùng yêu cầu và xác minh không có tác động học vụ, chỗ giữ hay ghi giảm trùng |

## Bài thực hành

Mỗi bài là một ca độc lập. Không cộng số thu, sức chứa hoặc tác động của các biến thể vào bộ dữ kiện gốc.

### Bài 1. Quyết định tương lai đã bị hủy

Tại Minh Hòa, dùng chương trình và chính sách mục 3. `QD-BL-017` được duyệt ngày 12/03 lúc 10:00, hiệu lực 15/03 lúc 00:00 nhưng người có thẩm quyền hủy ngày 14/03 lúc 18:00. Không có quyết định thay thế. Hai lần đăng ký vẫn đang học, học phí và phân bổ thu đúng bộ gốc. Một tác vụ đã lên lịch vẫn chạy lúc 15/03 lúc 00:01.

**Đầu ra:** viết bốn kết quả mong đợi cho hồ sơ, lần đăng ký, chỗ học và học phí; nêu hai bằng chứng phải lấy để phát hiện việc tác vụ dùng phiên bản quyết định không còn hiệu lực.

### Bài 2. Xác nhận ở ranh giới hết chỗ giữ

Biến thể riêng của `CTDL-A`: sau khi dừng `DK-101` có 39 đăng ký chiếm chỗ; tạo đề nghị cho `SV02602` lúc 15/03 lúc 09:00, hết hạn lúc 11:00. Cửa sổ bổ sung vẫn mở. Quy tắc của ca: quyền xác nhận có hiệu lực trước 11:00, không gồm đúng mốc 11:00; hết hạn thì xét người tiếp theo còn đủ điều kiện. `SV02604` đứng ngay sau và đủ điều kiện. `SV02603` xin trực tiếp cùng lúc.

**Đầu ra:** lập hai dòng kết quả độc lập cho `SV02602` xác nhận lúc 10:59:59 và lúc 11:00:00. Mỗi dòng ghi số đăng ký/chỗ giữ sau xử lý, người có quyền nhận suất, cách trả lời `SV02603` và bất biến khi tác vụ hết hạn nhận thông báo lặp. Giả định các thao tác được chốt đúng thứ tự thời điểm nêu trong từng biến thể.

### Bài 3. Số dư có không phải hoàn tiền

Biến thể riêng theo `MH-HP-2027.1`: đã thu đủ 3.000.000 đ cho `DK-101` và 2.000.000 đ cho `DK-102`; vẫn ghi giảm 50% mỗi khoản theo quyết định. Chưa có nghiệp vụ hoàn tiền được phê duyệt hay thanh toán. Sau lần áp dụng đầu tiên, cùng quyết định phiên bản 1 được gửi lại hai lần.

**Đầu ra:** lập bảng nghĩa vụ sau ghi giảm và số dư có theo từng lần đăng ký; tính tổng còn phải thu, tổng số dư có, số tiền thực tế đã hoàn. Nêu điều kiện kết luận xử lý lặp đạt và một bằng chứng tài chính ngoài số tổng.

### Bài 4. Tổng hợp sai lệch giữa các miền

Dùng bộ dữ kiện gốc ở mục 3, không dùng biến thể đã nộp đủ học phí. Ngày 15/03, `QD-BL-017` đã áp dụng trên hồ sơ và `DK-101`, `DK-102`. Có bốn kết quả quan sát:

1. Hệ thống xóa `DK-101` khỏi dữ liệu đăng ký và chuyển điểm bài tập 7,0 sang `DK-080`.
2. `CTDL-A` có 39 đăng ký chiếm chỗ, một chỗ giữ cho `SV02602`, nhưng vẫn trả thành công cho `SV02603` khi đăng ký trực tiếp.
3. Cổng sinh viên báo bảo lưu; danh sách thi vẫn cho phép dự `THI-101` và hệ thống đã ghi điểm vắng thi 0.
4. Tài chính ghi giảm tổng cộng 2.500.000 đ, giữ phân bổ đã thu 2.000.000 đ và hiển thị còn phải thu 500.000 đ. Lần gửi lại quyết định không tạo chứng từ mới.

Hãy xác định kết quả nào đạt, kết quả nào không đạt, đối tượng bị sai và bằng chứng bổ sung cần lấy. Sau đó nêu ba điều kiện phải kiểm tra khi sinh viên trở lại học và muốn đăng ký lại `CTDL`.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4</summary>

**Bài 1.** Hồ sơ không chuyển bảo lưu; `DK-101`, `DK-102` không dừng; không giải phóng chỗ hoặc tạo đề nghị từ quyết định bị hủy; không ghi giảm học phí. Đây là hủy trước hiệu lực nên chưa có tác động hợp lệ để bù trừ. Hai bằng chứng là lịch sử duyệt/hủy có thẩm quyền và nhật ký tác vụ lúc 00:01 thể hiện đã kiểm tra trạng thái/phiên bản hiện hành. Đối chiếu thêm ảnh dữ liệu sau chạy để loại trừ trường hợp nhật ký báo bỏ qua nhưng thực tế vẫn có tác động.

**Bài 2.** Các dòng là hai lần chạy độc lập trên cùng ảnh chụp ban đầu:

| Mốc xác nhận | Đăng ký/chỗ giữ sau xử lý | Quyền nhận suất và phản hồi cạnh tranh |
|---|---|---|
| 10:59:59 | 40 đăng ký, 0 chỗ giữ sau xác nhận hợp lệ | `SV02602` có đúng một lần đăng ký; `SV02603` bị từ chối do hết chỗ; tác vụ hết hạn không được thu hồi đăng ký đã xác nhận |
| 11:00:00 | 39 đăng ký, 1 chỗ giữ mới sau khi xét `SV02604` | `SV02602` không còn quyền xác nhận đề nghị cũ; `SV02604` được đề nghị theo hàng chờ; `SV02603` không lấy suất đang giữ |

Trong dòng thứ hai có thể quan sát thời điểm chuyển tiếp 39 đăng ký, 0 chỗ giữ trước khi tạo đề nghị mới; đó không phải quyền bỏ qua ưu tiên hàng chờ. Lặp thông báo hết hạn không được giải phóng chỗ giữ mới của `SV02604` hoặc tạo thêm đề nghị, vì thông báo chỉ thuộc đề nghị cũ.

**Bài 3.**

| Lần đăng ký | Nghĩa vụ sau ghi giảm | Đã thu | Số dư có |
|---|---:|---:|---:|
| `DK-101` | 1.500.000 đ | 3.000.000 đ | 1.500.000 đ |
| `DK-102` | 1.000.000 đ | 2.000.000 đ | 1.000.000 đ |
| Tổng | 2.500.000 đ | 5.000.000 đ | 2.500.000 đ |

Còn phải thu là 0 đ, số dư có 2.500.000 đ, thực tế đã hoàn 0 đ. Số dư có là khoản cần xử lý theo chính sách, không chứng minh đã chi tiền. Gửi lại hai lần vẫn chỉ có một bộ ghi giảm tổng 2.500.000 đ, phân bổ đúng từng lần đăng ký và không tạo thanh toán hoàn. Lấy danh sách chứng từ có tham chiếu quyết định/phiên bản và sổ phân bổ thu để chứng minh, không chỉ ảnh số dư tổng.

**Bài 4.**

- **Kết quả 1 không đạt:** mất dấu lần đăng ký và trộn điểm giữa hai lần học. Phải giữ `DK-101` với lý do dừng, giữ điểm 7,0 đúng nguồn; `DK-080` không bị đổi vì bảo lưu.
- **Kết quả 2 không đạt:** 39 đăng ký cộng một chỗ giữ đã dùng đủ 40 chỗ. Đăng ký trực tiếp thành công cho người khác phá sức chứa và ưu tiên danh sách chờ. Cần lấy mã đăng ký/chỗ giữ và thứ tự chốt giao dịch, không chỉ ảnh màn hình số 40.
- **Kết quả 3 không đạt:** quyền thi chưa theo quyết định, đồng thời gán sai kết quả vắng thi. Cần đối soát `THI-101`, danh sách phòng thi và bản ghi điểm; xử lý sai lệch có lịch sử thay vì xóa âm thầm.
- **Kết quả 4 đạt theo số liệu quan sát**, nhưng vẫn cần xác nhận ghi giảm đúng 1.500.000 đ cho `DK-101`, 1.000.000 đ cho `DK-102` và tham chiếu đúng quyết định. Đúng tổng chưa đủ kết luận đúng phân bổ.
- Khi trở lại học, tối thiểu kiểm tra tiên quyết `LTCB` được đáp ứng qua `CN-014` theo `CT-CNTT-2026-v2`, không trùng lịch và còn sức chứa sau tính chỗ giữ. Đồng thời phải có quyết định trở lại học đã có hiệu lực, còn cửa sổ đăng ký và tạo lần đăng ký mới thay vì sửa lần đã dừng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao trạng thái tài khoản đăng nhập không thể thay thế trạng thái học tập của từng hồ sơ chương trình?
2. Khi bảo lưu, có được dùng trạng thái của học phần `CTDL` để xóa mọi lần đăng ký và lần thi liên quan không?
3. Quyết định nhập ngày 18/03 nhưng hiệu lực 15/03 khác quyết định tương lai như thế nào trong nghiệm thu?
4. Vì sao lớp có chỗ trống sau khi dừng đăng ký chưa chắc được nhận thêm người từ danh sách chờ?
5. Phúc khảo làm `DK-080` từ không đạt thành đạt thì có thể kết luận `DK-101` tự động hoàn thành không?
6. Khi trở lại học, vì sao phải kiểm tra `CN-014` theo `CT-CNTT-2026-v2` thay vì lấy chương trình của khóa mới nhất?

<details>
<summary>Mở đáp án câu hỏi tự kiểm tra 1–6</summary>

1. Tài khoản phục vụ truy cập, còn quyền học gắn hồ sơ và thời điểm. Một người có thể bảo lưu chương trình CNTT nhưng vẫn học ngoại ngữ và vẫn được xem lịch sử phù hợp quyền.
2. Không. Học phần là đơn vị học thuật; từng lần đăng ký/lần thi có lịch sử và điều kiện riêng. Quyết định chỉ dừng các lần trong phạm vi, không xóa kết quả cũ hoặc công nhận tín chỉ.
3. Đó là hồi tố: phải kiểm kê các nghiệp vụ đã xảy ra trong 15–18/03 và xử lý có căn cứ. Quyết định tương lai cần giữ quyền cũ trước hiệu lực và kiểm tra hủy trước hạn, chưa có cùng khoảng nghiệp vụ quá khứ cần rà soát.
4. Sức chứa và cửa sổ nhận bổ sung là hai điều kiện khác nhau. Nếu cửa sổ đã đóng thì chỗ trống không tự mở lại đăng ký; nếu còn mở vẫn phải xét thứ tự chờ, điều kiện học và chỗ giữ.
5. Không. Hai lần đăng ký độc lập; cần chính sách của cơ sở về kết quả học lại khi lần trước đổi thành đạt. Phúc khảo không tạo căn cứ cho điểm tổng kết của một lần đã dừng.
6. Công nhận tín chỉ chỉ đáp ứng tiên quyết khi được ánh xạ hợp lệ vào chương trình áp dụng cho hồ sơ/khóa. Chương trình mới nhất có thể đổi học phần hoặc yêu cầu, nên thay tự động sẽ làm sai quyền đăng ký và yêu cầu hoàn thành chương trình.

</details>

## Checklist nghiệm thu

- [ ] Đối chiếu được cơ sở, hồ sơ chương trình, khóa tuyển sinh, chương trình áp dụng và phiên bản chính sách trên từng ca.
- [ ] Chứng minh quyết định đúng thẩm quyền/phạm vi; hồ sơ ngoài phạm vi không bị đổi trạng thái hoặc quyền.
- [ ] Có kết quả tại trước và đúng mốc hiệu lực với múi giờ; quyết định bị hủy trước hạn không tạo tác động.
- [ ] Giữ mã và lịch sử các lần đăng ký, lần thi, điểm thành phần; không gán bảo lưu thành trượt hoặc vắng thi 0.
- [ ] Đếm đăng ký chiếm chỗ cộng chỗ giữ không vượt sức chứa; hai yêu cầu tranh suất cuối không cùng thành công.
- [ ] Kiểm chứng cửa sổ bổ sung, thứ tự chờ, xác nhận và hết hạn đề nghị; chạy lặp không giải phóng nhầm chỗ.
- [ ] Đối soát ghi giảm và phân bổ đã thu tới từng lần đăng ký; công nợ, số dư có và tiền hoàn được phân biệt.
- [ ] Phúc khảo hợp lệ của lần thi cũ vẫn xử lý được nhưng không mở quyền thi mới hoặc tự hoàn thành lần học đã dừng.
- [ ] Lần trở lại học kiểm tra lại tiên quyết theo chương trình của khóa, công nhận tín chỉ, trùng lịch, cửa sổ và sức chứa; tạo lần đăng ký mới.
- [ ] Lỗi đồng bộ, hồi tố và sửa quyết định có kết quả xử lý được duyệt, bằng chứng tái kiểm và người phụ trách; không chốt đạt khi còn sai lệch quyền thi/học phí.
- [ ] Gói bằng chứng có mã ca, thời gian, người thao tác, mã bản ghi/chứng từ và xác nhận theo từng miền; dữ liệu cá nhân chỉ được chia sẻ đúng quyền.

## Ghi nhớ

Điểm cốt lõi của nghiệm thu là: **một thay đổi trạng thái chỉ hoàn tất khi mọi quyền và nghĩa vụ thuộc phạm vi quyết định đã nhất quán, còn lịch sử và căn cứ học vụ vẫn truy vết được**.

## Tài liệu tham khảo

1. **Bộ Giáo dục và Đào tạo, Thông tư 08/2021/TT-BGDĐT: Quy chế đào tạo trình độ đại học.** Tra cứu khung đào tạo, kết quả học tập và các quy định liên quan người học để xác định nội dung cần cụ thể hóa tại cơ sở. [Bản ghi chính thức trên Cổng văn bản Chính phủ](https://vanban.chinhphu.vn/?docid=203159&pageid=27160).
2. **Bộ Giáo dục và Đào tạo, Thông tư 10/2016/TT-BGDĐT: Quy chế công tác sinh viên đối với chương trình đào tạo đại học hệ chính quy.** Tra cứu quyền, nhiệm vụ sinh viên và trách nhiệm tổ chức công tác sinh viên khi phân định đơn vị xác nhận hồ sơ/quyền lợi. [Bản ghi chính thức trên Cổng văn bản Chính phủ](https://vanban.chinhphu.vn/?docid=184784&pageid=27160).
3. **European Commission, ECTS Users’ Guide 2015.** Tra cứu tích lũy, chuyển đổi và công nhận tín chỉ để phân biệt kết quả được công nhận với lần đăng ký lớp; đây là tài liệu đối chiếu học thuật, không thay quy chế Việt Nam hoặc quy chế cơ sở. [European Education Area](https://education.ec.europa.eu/document/ects-users-guide-2015).

Khi dùng cho một đợt nghiệm thu thật, cần kiểm tra hiệu lực, văn bản sửa đổi/thay thế và phạm vi áp dụng của các nguồn pháp lý tại thời điểm đó, đồng thời lấy đúng quy chế do cơ sở ban hành cho chương trình/khóa. Các mức ghi giảm, quyền phúc khảo, thời hạn giữ chỗ và cách xử lý bảo lưu trong bài chỉ thuộc chính sách giả lập đã nêu, không phải quy tắc rút trực tiếp từ ba nguồn trên.
