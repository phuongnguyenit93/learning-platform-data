# Xác nhận đăng ký khi kiểm tra điều kiện hoàn tất

> **Trọng tâm bài học:** Xác định khi nào kết quả kiểm tra điều kiện được chuyển thành quyền học có hiệu lực của một lần đăng ký vào lớp học phần. **Nguyên tắc cốt lõi:** Chỉ xác nhận khi điều kiện theo đúng chương trình và phiên bản chính sách vẫn hợp lệ tại điểm chốt, đồng thời bản ghi đăng ký, suất lớp và kết quả yêu cầu được ghi nhận nhất quán.

## Mục tiêu học tập

- Xác định chính xác đối tượng được xác nhận và thời điểm quyết định có hiệu lực.
- Phân biệt kiểm tra thành công, đang chờ dữ liệu, hết suất và đăng ký đã được chốt.
- Mô tả điều kiện phải kiểm tra lại khi dữ liệu thay đổi hoặc nhiều sinh viên tranh suất.
- Thiết kế bằng chứng và thông tin phản hồi để giải thích quyết định học vụ và xử lý gửi lại.

## 1. Phạm vi

Trong giao dịch đăng ký học phần, kết quả kiểm tra điều kiện chỉ có giá trị khi hệ thống dùng kết quả đó để đưa ra một quyết định nhất quán. Một sinh viên có thể đủ điều kiện ở màn hình chọn lớp nhưng mất suất cuối trước lúc xác nhận. Điểm tiên quyết có thể vừa được sửa sau phúc khảo; lớp đang mở có thể vừa đổi lịch. Vì vậy, bước xác nhận phải trả lời được hai câu hỏi:

1. Tại thời điểm chốt, sinh viên có được phép đăng ký lớp học phần này theo đúng chương trình và chính sách áp dụng không?
2. Nếu được phép, hệ thống đã ghi nhận quyền học, suất lớp và kết quả giao dịch thành công hay mới chỉ tiếp nhận yêu cầu?

Bài học tập trung vào thời điểm chuyển từ **đã kiểm tra** sang **đã xác nhận đăng ký** trong nghiệp vụ quản lý đào tạo. Đầu vào liên quan đến hồ sơ nhập học, chương trình đào tạo, học vụ, điểm, công nhận tín chỉ, lịch và học phí. Đầu ra là bản ghi đăng ký có hiệu lực để các nghiệp vụ tổ chức lớp, thu học phí, xét điều kiện thi và theo dõi tích lũy tín chỉ tiếp tục sử dụng. Bài không trình bày lại kỹ thuật BA nền tảng.

> Các mã, ngưỡng và quy tắc bên dưới là dữ liệu giả định tại một cơ sở đào tạo hư cấu. Chúng không phải quy định chung cho mọi trường. Khi áp dụng thực tế, phải thay bằng chính sách được cơ sở đào tạo phê duyệt, kèm phạm vi và phiên bản cụ thể.

## 2. Đối tượng được xác nhận là lần đăng ký vào một lớp học phần

| Khái niệm | Ý nghĩa trong bước xác nhận | Không được nhầm với |
|---|---|---|
| Học phần | Đơn vị trong danh mục/chương trình, có mã, số tín chỉ, điều kiện học tập | Một lớp cụ thể có lịch và sĩ số |
| Lớp học phần | Đợt tổ chức giảng dạy một học phần trong kỳ, có lịch, địa điểm, sức chứa và phạm vi tuyển | Toàn bộ học phần trong mọi kỳ |
| Kỳ học | Khoảng học vụ và phạm vi tính khối lượng đăng ký theo chính sách của trường | Đợt mở cổng hoặc thời hạn xử lý một yêu cầu |
| Lần đăng ký | Một lần sinh viên đăng ký học, có định danh và vòng đời riêng | Một lần nhấn nút hoặc một lần gửi lại gói tin |
| Lần thi | Một lần dự thi/đánh giá được tổ chức theo quy định thi | Lần đăng ký học phần hoặc quyền học đã xác nhận |

Ví dụ, `HP-CS201` là học phần; `LHP-CS201-02` là lớp mở trong `NH2026-2027-HK2`. Sinh viên học lại `HP-CS201` ở kỳ sau tạo một lần đăng ký mới. Trong một lần đăng ký học, sinh viên có thể có nhiều lần thi nếu chính sách cho phép. Xác nhận đăng ký không đồng thời xác nhận đủ điều kiện dự thi, điểm đạt hay tín chỉ tốt nghiệp.

Nên phân biệt thêm:

- **Yêu cầu giao dịch:** một lần đề nghị thêm, đổi hoặc hủy đăng ký, mang mã dùng để truy vết và xử lý gửi lại.
- **Bản ghi đăng ký có hiệu lực:** quan hệ sinh viên với lớp học phần đã được chốt thành công.

Một yêu cầu bị từ chối do hết suất có thể được gửi lại bằng yêu cầu mới sau khi có chỗ. Điều đó không có nghĩa sinh viên đã có một lần học thất bại. Ngược lại, gửi lại cùng yêu cầu vì mất mạng phải dẫn về cùng kết quả cũ, không tạo thêm bản ghi học hay thêm nghĩa vụ học phí.

## 3. Chốt bộ quy tắc áp dụng trước khi chốt đăng ký

### 3.1. Không lấy chương trình mới nhất thay cho chương trình của sinh viên

Tại cơ sở đào tạo giả định `CS-MH`, sinh viên `SV001` thuộc khóa `K2026`, ngành Công nghệ thông tin, chương trình `CT-CNTT-K2026-v1`. Khi xác nhận lớp `LHP-CS201-02`, hệ thống phải dùng chương trình này để xác định:

- Học phần có nằm trong chương trình hoặc danh mục được phép chọn không.
- Điều kiện tiên quyết, học trước, song hành nào thực sự áp dụng.
- Học phần tương đương hoặc tín chỉ được công nhận có đáp ứng điều kiện không.
- Quy tắc học lại, học cải thiện và giới hạn tích lũy nào áp dụng cho sinh viên.

Một chương trình của `K2027` có thể thay tiên quyết của cùng mã học phần. Không được tự động dùng quy tắc của `K2027` cho `SV001`. Nếu sinh viên chuyển chương trình, phải có quyết định và thời điểm hiệu lực để biết chương trình nào chi phối giao dịch đang xét.

### 3.2. Hồ sơ ngữ cảnh quyết định

Một quyết định xác nhận cần liên kết tối thiểu với:

| Nhóm thông tin | Ví dụ giả định | Mục đích |
|---|---|---|
| Cơ sở đào tạo | `CS-MH` | Không áp nhầm quy định giữa các trường/cơ sở |
| Sinh viên và phạm vi học | `SV001`, khóa `K2026`, chương trình `CT-CNTT-K2026-v1` | Chọn chương trình áp dụng và tư cách học tập |
| Kỳ, đợt và thao tác | `NH2026-2027-HK2`, đợt chính, thêm lớp | Xác định thời hạn và quyền thao tác |
| Chính sách đăng ký | `HV-DK-2027.1` | Chốt tập quy tắc được phê duyệt |
| Lớp và cấu hình hiện hành | `LHP-CS201-02`, phiên bản lịch, sức chứa, chỉ tiêu nhóm | Phát hiện thay đổi sau lúc kiểm tra |
| Dữ kiện học tập | Điểm chính thức, quyết định công nhận tín chỉ, đăng ký đang có hiệu lực | Đánh giá điều kiện và khối lượng |
| Ngoại lệ được duyệt | Mã quyết định, người có thẩm quyền, phạm vi, thời hạn | Cho phép đúng ngoại lệ, không bỏ qua tùy ý |

Chính sách phải chỉ rõ cách chọn phiên bản: theo kỳ, theo ngày hiệu lực, theo khóa hay theo một quyết định chuyển tiếp. Không được để mỗi lần gửi lại tự chọn một phiên bản khác mà không giải thích. Bản ghi quyết định cần lưu phiên bản thực sự đã áp dụng, không chỉ một liên kết luôn trỏ tới nội dung mới nhất.

## 4. “Kiểm tra hoàn tất” có ba kết quả, không chỉ đạt hoặc không đạt

Với từng điều kiện bắt buộc, nên thể hiện ít nhất ba trạng thái nghiệp vụ:

- **Đạt:** đã có dữ kiện hợp lệ chứng minh điều kiện được đáp ứng.
- **Không đạt:** có dữ kiện hợp lệ cho thấy điều kiện bị vi phạm.
- **Chưa xác định:** chưa có dữ kiện, dữ liệu chưa chính thức, dữ liệu thay đổi hoặc chưa xác minh được nguồn.

Chỉ có thể xác nhận khi tất cả điều kiện bắt buộc đều đạt hoặc có ngoại lệ hợp lệ bao phủ đúng điều kiện. “Chưa nhận được phản hồi kiểm tra công nợ” không được đổi thành “không có công nợ”. “Đang chờ phúc khảo” không đồng nghĩa đã đạt tiên quyết.

### Bộ điều kiện tại điểm chốt

| Điều kiện | Cần biết tại lúc chốt | Ví dụ kết quả chưa đủ để xác nhận |
|---|---|---|
| Tư cách sinh viên | Hồ sơ nhập học có hiệu lực, trạng thái học tập được phép đăng ký | Hồ sơ mới tiếp nhận nhưng chưa hoàn tất nhập học |
| Quyền đăng ký | Đúng kỳ, đợt, nhóm sinh viên và thời hạn thao tác | Đã mở màn hình trước giờ đóng nhưng chưa chốt |
| Chương trình | Đúng phiên bản áp dụng cho sinh viên, học phần được phép học | Chỉ kiểm tra theo chương trình hiện hành chung |
| Tiên quyết/học trước/song hành | Đúng loại điều kiện và nguồn kết quả học tập được chấp nhận | Điểm dự kiến, đơn phúc khảo chưa có quyết định |
| Đăng ký trùng và học lại | Không có đăng ký có hiệu lực xung đột; đúng lý do học lại/cải thiện | Dựa vào tên học phần thay vì mã và quan hệ tương đương |
| Giới hạn tín chỉ | Khối lượng sau giao dịch nằm trong mức áp dụng cho sinh viên | Mỗi yêu cầu riêng đều đạt nhưng tổng hai yêu cầu vượt mức |
| Lịch | Lịch lớp mới không xung đột với các đăng ký liên quan theo quy tắc của trường | Chỉ so thứ/tiết, bỏ qua tuần học hoặc lịch thay thế |
| Khóa đăng ký | Các hạn chế học vụ/tài chính có hiệu lực và ngoại lệ đã duyệt | Cờ khóa cũ chưa được đối chiếu sau khi hoàn thành nghĩa vụ |
| Lớp và suất | Lớp còn nhận sinh viên; còn suất đúng nhóm/chỉ tiêu | Tổng lớp còn chỗ nhưng chỉ tiêu nhóm sinh viên đã hết |

Nếu chính sách kiểm tra cả lịch thi dự kiến khi đăng ký thì phải nêu rõ phiên bản lịch thi và cách xử lý khi lịch đổi. Không được mặc định mọi cơ sở đều dùng trùng lịch thi làm điều kiện từ chối đăng ký học.

## 5. Sản phẩm mẫu: xác nhận khi chỉ còn một suất

### 5.1. Dữ kiện giả định

Tại `CS-MH`, chính sách `HV-DK-2027.1` áp dụng cho đợt đăng ký chính của kỳ `NH2026-2027-HK2`, với các quy tắc sau:

- Cổng nhận yêu cầu từ 08:00 ngày 10/01/2027 đến trước 17:00 ngày 15/01/2027, múi giờ `Asia/Ho_Chi_Minh`. Thời điểm giao dịch chốt thành công phải nằm trong khoảng này; giữ màn hình mở không gia hạn quyền đăng ký.
- Mỗi sinh viên tối đa 20 tín chỉ có hiệu lực trong kỳ, trừ quyết định ngoại lệ còn hiệu lực.
- `HP-CS201` có 3 tín chỉ và yêu cầu đã đạt `HP-CS101`. Quyết định công nhận tín chỉ đã được phê duyệt, có hiệu lực và ghi rõ đáp ứng `HP-CS101` cũng được chấp nhận.
- Sinh viên có trạng thái khóa đăng ký tài chính còn hiệu lực không được thêm lớp. Với sinh viên không bị khóa, học phí của lớp mới phát sinh sau xác nhận; không phải thanh toán ngay để được xác nhận.
- Không cho đăng ký hai lớp của cùng học phần đồng thời. Học lại chỉ dành cho trường hợp chưa đạt; cải thiện điểm cần đúng diện cho phép của chính sách này.
- Danh sách chờ không chiếm suất và không bảo đảm đăng ký thành công. Khi có suất, người được xét từ danh sách chờ vẫn phải được kiểm tra lại đầy đủ.
- Trong ví dụ này không có giữ chỗ tạm và không có chỉ tiêu tách nhóm. Suất thuộc về giao dịch đủ điều kiện chốt thành công trước; thứ tự nhấn nút không quyết định thứ tự cấp suất.

`SV001` thuộc `CT-CNTT-K2026-v1`, đã có 15 tín chỉ có hiệu lực trong kỳ, đã đạt `HP-CS101`, không bị khóa và chưa học `HP-CS201`. Lớp `LHP-CS201-02` có sức chứa 40, đang có 39 đăng ký có hiệu lực. Lịch của lớp là thứ Ba, tiết 1–3, tuần 1–15 tại cơ sở A; tại thời điểm kiểm tra không trùng với lịch của `SV001`.

`SV002` cũng đáp ứng mọi điều kiện và đồng thời yêu cầu đăng ký suất còn lại.

### 5.2. Diễn tiến hợp lệ

| Mốc | `SV001` | `SV002` | Số suất đã dùng |
|---|---|---|---:|
| Trước xác nhận | Đã kiểm tra đạt | Đã kiểm tra đạt | 39/40 |
| Chốt yêu cầu `YC-A01` | Kiểm tra lại dữ liệu liên quan, cấp được suất | Đang xử lý yêu cầu `YC-B01` | 40/40 |
| Chốt yêu cầu `YC-B01` | Đã có đăng ký `DK-A01` | Không cấp được suất, trả kết quả hết chỗ | 40/40 |
| Sau thông báo | Thấy đăng ký xác nhận | Có thể chọn tham gia danh sách chờ | 40/40 |

Hai kết quả kiểm tra ban đầu đều đúng tại lúc chúng được thực hiện. Sai sót chỉ xảy ra nếu hệ thống xem hai kết quả đó như hai cam kết cấp suất và xác nhận thành 41/40.

Với `SV001`, khối lượng sau xác nhận là `15 + 3 = 18` tín chỉ. Nếu cùng lúc sinh viên gửi một yêu cầu khác thêm 3 tín chỉ, hệ thống không được tính cả hai yêu cầu trên số nền 15 rồi chốt thành 21 tín chỉ. Điểm chốt còn phải bảo vệ dữ liệu tổng theo sinh viên, không chỉ sức chứa theo lớp.

### 5.3. Bộ tiêu chí nghiệm thu đầu-cuối

Đầu vào dùng nguyên bộ dữ kiện ở mục 5.1. Bổ sung định danh kiểm chứng cho ví dụ: lịch dùng khi chốt là `LICH-CS201-02-v1`; cả hai yêu cầu có cùng ngữ cảnh `CS-MH`, `CT-CNTT-K2026-v1`, `HV-DK-2027.1`. Giả định `YC-A01` chốt lúc 09:00:01 ngày 12/01/2027, `YC-B01` được xét sau đó một giây, múi giờ `Asia/Ho_Chi_Minh`. Sản phẩm bàn giao là bộ tiêu chí sau cùng biên nhận hoàn chỉnh cho từng yêu cầu, không phải một ảnh màn hình báo thành công.

| Mã | Cho trước (Given) | Khi (When) | Thì (Then) |
|---|---|---|---|
| AC01 | `YC-A01` của `SV001` hợp lệ, lớp đang 39/40, mọi điều kiện vẫn đạt | Chốt yêu cầu lúc 09:00:01 | Tạo đúng một `DK-A01` còn hiệu lực, lớp thành 40/40, tổng của `SV001` thành 18 tín chỉ; lưu cùng kết quả yêu cầu |
| AC02 | `YC-B01` của `SV002` đủ điều kiện nhưng AC01 đã chốt | Xét cấp suất lúc 09:00:02 | Kết quả hết suất; không tạo đăng ký có hiệu lực, không thêm tín chỉ hay nghĩa vụ học phí cho yêu cầu này; lớp vẫn 40/40 |
| AC03 | `YC-A01` đã có kết quả, trình duyệt mất phản hồi | Gửi lại đúng mã và đúng nội dung | Trả lại `DK-A01` và thời điểm chốt cũ; không dùng thêm suất, không tạo thêm đăng ký hoặc khoản học phí |
| AC04 | `YC-B01` đã bị từ chối do hết suất, `SV002` đồng ý chờ | Tiếp nhận đề nghị tham gia danh sách chờ theo chính sách | Tạo quan hệ chờ riêng; thông báo chưa có suất và phải kiểm tra lại khi được xét; không đổi kết quả cũ thành đăng ký xác nhận |
| AC05 | `DK-A01` đã chốt, học phí đang chuyển tiếp | Đồng bộ học phí hoặc gửi thông báo lỗi | Giữ quyền học và suất; ghi nhận công việc cần xử lý lại, đối soát theo `DK-A01`; không yêu cầu sinh viên đăng ký lại |

**Biên nhận kết quả của ca mẫu:**

| Trường nghiệp vụ | Kết quả `YC-A01` | Kết quả `YC-B01` |
|---|---|---|
| Sinh viên, kỳ, thao tác | `SV001`, `NH2026-2027-HK2`, thêm lớp/học mới | `SV002`, `NH2026-2027-HK2`, thêm lớp/học mới |
| Học phần và lớp | `HP-CS201` / `LHP-CS201-02` | `HP-CS201` / `LHP-CS201-02` |
| Kết quả, mã đăng ký | Đã xác nhận, `DK-A01` | Không còn suất, không tạo mã đăng ký |
| Thời điểm ghi kết quả | 12/01/2027 09:00:01 `Asia/Ho_Chi_Minh` | 12/01/2027 09:00:02 `Asia/Ho_Chi_Minh` |
| Cơ sở, chương trình, chính sách | `CS-MH`, `CT-CNTT-K2026-v1`, `HV-DK-2027.1` | Cùng bộ ngữ cảnh đã xác định cho `SV002` trong ca mẫu |
| Bằng chứng lịch | `LICH-CS201-02-v1`, không xung đột khi chốt | `LICH-CS201-02-v1`, điều kiện lịch đạt nhưng không cấp được suất |
| Tín chỉ của yêu cầu / học phí | +3, tổng sau giao dịch 18; học phí đang cập nhật | +0, không thay tổng hiện có; không phát sinh học phí của lớp từ yêu cầu này |
| Bước tiếp theo | Tra cứu `DK-A01`, theo dõi học phí và lịch hiện hành | Chọn lớp khác hoặc tự chọn tham gia danh sách chờ |

Không đưa tên, điểm hay tình trạng công nợ của người giành được suất vào biên nhận của người hết suất. Chi tiết 40/40 dùng trong hồ sơ kiểm chứng nội bộ; phản hồi cho sinh viên chỉ cần giải thích lớp hết suất.

### 5.4. Vì sao thiết kế như vậy và nhánh thay đổi dữ liệu

1. **Chốt quyền học cùng suất:** AC01 bảo vệ cả hai mặt của một quyết định. Nếu chỉ ghi đăng ký trước rồi cấp suất sau, nhà trường có thể cam kết quyền học vượt sức chứa hoặc để sinh viên có mã đăng ký nhưng không có chỗ.
2. **Chọn chính sách trước khi kết luận:** Biên nhận lưu cơ sở, chương trình theo khóa và phiên bản chính sách để tái dựng quyết định; chương trình khóa mới bỏ tiên quyết không làm điều kiện của `K2026` tự biến mất.
3. **Tách mã yêu cầu khỏi lần đăng ký:** AC03 giúp khôi phục kết quả khi mất mạng; quy tắc chống trùng vẫn phải áp cho hai mã yêu cầu khác nhau của cùng sinh viên. Một lần gửi lại không phải lần học lại hay lần thi mới.
4. **Tách hậu xử lý khỏi quyền đã chốt:** AC05 và định danh `DK-A01` giúp đối soát học phí mà không hủy kết quả học vụ hợp lệ hoặc thu trùng khi gửi lại công việc.

**Nhánh biên thay thế, không cộng dồn với AC01:** Nếu trước 09:00:01 lịch lớp đổi sang `LICH-CS201-02-v2` và trùng với một đăng ký đang có hiệu lực của `SV001`, kết quả kiểm tra lịch cũ không còn đủ căn cứ. Đánh giá lại và từ chối do trùng lịch nếu chưa có ngoại lệ đúng phạm vi; `SV001` không có `DK-A01`, không chiếm suất. Khi đó `SV002` chỉ có thể được cấp suất nếu dữ kiện của chính mình còn hợp lệ tại điểm chốt, không vì ca mẫu trước đã chỉ định sẵn người thắng.

## 6. Luồng nghiệp vụ xác nhận

### Bước 1. Nhận đúng ý định của sinh viên

Yêu cầu phải nhận diện sinh viên, lớp, kỳ, loại thao tác và mã yêu cầu. Nếu giao dịch là đổi lớp, phải nhận diện cả đăng ký nguồn và lớp đích. Không biến yêu cầu “xem khả năng đăng ký” thành “đăng ký thật”.

Giao diện cần cho sinh viên biết mình đang xác nhận lớp nào, lịch nào, số tín chỉ nào và hậu quả tài chính chính yếu theo chính sách của trường. Việc hiển thị học phí ước tính phải được phân biệt với nghĩa vụ học phí đã được ghi nhận chính thức.

### Bước 2. Nhận diện gửi lại hoặc yêu cầu đã xử lý

Nếu cùng mã yêu cầu đã chốt, trả lại kết quả đã lưu. Không chạy lại như một lần đăng ký mới. Nếu mã đó xuất hiện với nội dung khác, từ chối xung đột thay vì âm thầm áp nội dung mới.

Hai mã yêu cầu khác nhau nhưng cùng đề nghị đăng ký một sinh viên vào cùng lớp vẫn phải chịu quy tắc chống đăng ký trùng. Cơ chế nhận diện gửi lại không thay thế quy tắc nghiệp vụ này.

### Bước 3. Chọn ngữ cảnh chính sách và tập dữ kiện có thẩm quyền

Xác định chương trình theo khóa/quyết định chuyển đổi, phiên bản chính sách, kỳ và đợt. Lấy trạng thái học tập, điểm được công bố chính thức, công nhận tín chỉ có hiệu lực, lịch và đăng ký đang có hiệu lực. Phân biệt dữ kiện gốc với dữ liệu hiển thị được đồng bộ chậm.

Nếu nguồn bắt buộc chưa sẵn sàng, giữ yêu cầu ở trạng thái chờ kiểm tra hoặc kết thúc với lỗi có thể thử lại. Phản hồi phải nói rõ chưa có đăng ký được xác nhận và chưa có suất, trừ khi trường thực sự có cơ chế giữ chỗ được mô tả riêng.

### Bước 4. Đánh giá điều kiện và xử lý ngoại lệ hợp lệ

Áp từng quy tắc với dữ kiện tương ứng. Ngoại lệ cần có người phê duyệt đúng thẩm quyền, phạm vi cụ thể và thời hạn. Cho phép vượt giới hạn tín chỉ không tự động miễn tiên quyết, bỏ trùng lịch hoặc tăng sức chứa.

Nếu một quy tắc không đạt, ghi lý do và hướng xử lý phù hợp: chọn lớp khác, chờ điểm chính thức, hoàn tất thủ tục hoặc gửi hồ sơ xin ngoại lệ. Không báo “đăng ký thành công, chờ duyệt” nếu người học chưa có quyền học theo định nghĩa trạng thái của trường.

### Bước 5. Kiểm tra tính còn hiệu lực và chốt một lần

Ngay trước điểm chốt, xác nhận các dữ kiện quyết định chưa bị thay đổi theo cách làm kết quả kiểm tra mất hiệu lực. Cần bảo vệ ít nhất:

- Suất và trạng thái nhận đăng ký của lớp.
- Tổng tín chỉ, đăng ký trùng và lịch của sinh viên.
- Trạng thái khóa, điều kiện học tập và các quyết định ngoại lệ liên quan.
- Chương trình, chính sách và phiên bản lịch được dùng để kiểm tra.
- Thời hạn thao tác tại thời điểm chốt.

Hệ thống có thể kiểm tra lại hoặc phát hiện thay đổi phiên bản rồi đánh giá lại. Yêu cầu nghiệp vụ là không được xác nhận trên dữ kiện đã lỗi thời mà chưa có quy tắc chấp nhận rõ ràng. Chỉ một trường `checked = true` là không đủ.

Tại điểm chốt, việc tạo bản ghi đăng ký có hiệu lực, ghi nhận sử dụng suất và lưu kết quả yêu cầu phải thành công như một thay đổi nhất quán. Nếu không thể chốt đầy đủ, không để lại đăng ký thành công mà chưa có suất, hoặc trừ suất nhưng không có đăng ký.

### Bước 6. Trả kết quả và phát sinh công việc sau xác nhận

Khi dữ liệu đã chốt bền vững, trả mã đăng ký, thời điểm xác nhận và tình trạng hiện tại. Sau đó mới thông báo cho các nghiệp vụ tiếp nhận như danh sách lớp, học phí và nền tảng học tập.

Theo chính sách giả định, cập nhật hệ thống học phí có thể đang chờ trong khi đăng ký học đã xác nhận. Phải ghi nhận công việc chuyển tiếp để có thể gửi lại và đối soát. Nếu cơ sở yêu cầu bảo đảm tài chính trước khi cấp suất, đó là mô hình chính sách khác, cần có trạng thái và điều kiện chốt riêng, không gắn thêm một ghi chú tùy ý vào luồng này.

## 7. Trạng thái và ý nghĩa người học nhìn thấy

```mermaid
flowchart TD
    A["Đã tiếp nhận yêu cầu"] --> B{"Cùng yêu cầu đã có kết quả?"}
    B -->|Có, nội dung khớp| C["Trả kết quả đã lưu"]
    B -->|Chưa có| D["Đang kiểm tra theo chương trình và chính sách"]
    D --> E{"Kết quả điều kiện"}
    E -->|Chưa xác định| F["Chờ dữ liệu hoặc chờ phê duyệt, chưa có suất"]
    F -->|Có dữ kiện hợp lệ, còn hạn| D
    E -->|Không đạt, không có ngoại lệ hợp lệ| G["Từ chối và ghi lý do"]
    E -->|Đạt hoặc có ngoại lệ hợp lệ| H{"Dữ kiện còn hiệu lực tại điểm chốt?"}
    H -->|Đã thay đổi| D
    H -->|Còn hiệu lực| I{"Cấp được suất đúng chính sách?"}
    I -->|Không| J["Không còn suất, chưa có đăng ký có hiệu lực"]
    J -->|Sinh viên chọn chờ| K["Ghi danh sách chờ riêng, chưa có suất"]
    I -->|Có| L["Chốt cùng đăng ký, suất và kết quả yêu cầu"]
    L --> M["Đã xác nhận, trả biên nhận"]
    M --> N["Chuyển tiếp học phí, danh sách lớp và thông báo"]
```

Sơ đồ tóm tắt yêu cầu có nội dung hợp lệ. Nếu mã yêu cầu cũ bị dùng cho lớp khác thì báo xung đột, không theo nhánh trả kết quả cũ; mỗi vòng kiểm tra lại vẫn phải xét hạn đăng ký, nên trạng thái chờ không gia hạn cổng.

Đây là trạng thái của yêu cầu xác nhận. Bản ghi đăng ký đã xác nhận có vòng đời riêng, chẳng hạn còn hiệu lực, đã hủy hoặc đã rút theo chính sách. Danh sách chờ cũng là một đối tượng riêng, có ngày tham gia, thứ tự, trạng thái và lịch sử xử lý.

| Thông báo | Ý nghĩa chính xác | Sinh viên có suất chưa? |
|---|---|---|
| Đã tiếp nhận yêu cầu | Hệ thống nhận được ý định đăng ký | Chưa |
| Kiểm tra điều kiện đạt | Các kiểm tra được thực hiện đã đạt tại thời điểm ghi nhận | Chưa, nếu chưa chốt |
| Chờ phê duyệt ngoại lệ | Cần quyết định có thẩm quyền | Chưa, trừ giữ chỗ riêng đã quy định |
| Đã vào danh sách chờ | Đã ghi nhận nhu cầu chờ suất | Chưa |
| Đã xác nhận đăng ký | Đã có bản ghi có hiệu lực và được cấp suất | Có |
| Đã xác nhận, đang đồng bộ học phí | Quyền học đã chốt; công việc học phí đang chuyển tiếp | Có theo mô hình giả định |

Không dùng thông báo xanh “Thành công” cho mọi bước. Với đăng ký nhiều học phần, phản hồi phải thể hiện trạng thái từng lớp hoặc nêu rõ toàn bộ gói được chốt theo nguyên tắc cùng thành công/cùng thất bại. Không để sinh viên hiểu một lớp thành công là cả danh sách đã thành công.

## 8. Các bất biến phải giữ khi xác nhận

### 8.1. Không vượt sức chứa và không dùng một suất hai lần

Trong ví dụ không giữ chỗ:

`Số đăng ký đang chiếm suất ≤ sức chứa được phê duyệt của lớp`.

Nếu có giữ chỗ hợp lệ thì phải tính cả suất đang được giữ vào giới hạn. Khi người có giữ chỗ xác nhận, chuyển suất giữ thành suất đăng ký, không cộng thêm một suất nữa. Người trong danh sách chờ không được tính là người đã chiếm suất.

Nếu có chỉ tiêu theo chương trình, khóa hoặc nhóm ưu tiên, cần giữ cả giới hạn tổng và giới hạn nhóm. Cách chuyển suất thừa giữa các nhóm phải có chính sách; không suy ra từ tổng sĩ số còn trống.

### 8.2. Không tạo đăng ký trùng hoặc vượt khối lượng do yêu cầu đồng thời

Khóa chống trùng phải dựa trên phạm vi nghiệp vụ, chẳng hạn sinh viên, học phần hoặc nhóm tương đương, kỳ và đăng ký đang có hiệu lực. Phạm vi này do chính sách xác định. Không dùng đơn thuần mã yêu cầu để kết luận không trùng.

Tổng tín chỉ phải được tính theo trạng thái thực sự được trường quy định là có hiệu lực. Danh sách chờ hay yêu cầu bị từ chối không tự động được tính vào khối lượng đã đăng ký.

### 8.3. Quyết định và bằng chứng phải giải thích được

Một đăng ký đã xác nhận phải chỉ ra được phiên bản chính sách, chương trình và dữ kiện quyết định. Điểm hiển thị hiện tại có thể khác điểm tại thời điểm xác nhận sau phúc khảo. Cần giữ dấu vết quyết định hoặc liên kết tới phiên bản lịch sử để giải thích tại sao lúc đó được xác nhận.

### 8.4. Thông báo thất bại không xóa thành công nghiệp vụ

Email bị lỗi, ứng dụng đóng hoặc trang phản hồi hết thời gian chờ không làm mất đăng ký đã chốt. Khi sinh viên tra cứu lại, hệ thống phải trả kết quả thực tế. Muốn hủy sau xác nhận phải thực hiện giao dịch hủy/rút có thẩm quyền, theo thời hạn và hậu quả học phí tương ứng.

## 9. Những thay đổi cần xử lý tại ranh giới xác nhận

### 9.1. Điểm, phúc khảo và công nhận tín chỉ

- **Đang phúc khảo nhưng điểm chính thức hiện tại chưa đạt:** theo chính sách giả định, chưa đủ tiên quyết. Không dự đoán điểm tương lai để cấp suất.
- **Phúc khảo đã có quyết định có hiệu lực trước điểm chốt:** đánh giá theo kết quả chính thức mới, nếu kết quả đó đáp ứng điều kiện.
- **Hồ sơ công nhận tín chỉ đang nộp:** chưa dùng như bằng chứng đạt. Phải có quyết định phê duyệt còn hiệu lực, xác định rõ học phần/điều kiện được đáp ứng.
- **Quyết định thay đổi sau khi đăng ký đã chốt:** đưa vào luồng rà soát tác động học vụ. Không tự sửa lịch sử thành “lúc đó không hề đăng ký” và không tự xóa đăng ký chỉ vì dữ kiện hiện tại khác.

Công nhận một học phần tương đương còn cần xác định phạm vi: chỉ đáp ứng tiên quyết, được miễn học, hay được tích lũy tín chỉ tốt nghiệp. Không được suy ra tất cả quyền lợi từ một cờ “tương đương”. Nếu sinh viên đã được miễn học `HP-CS201`, việc đăng ký lại phải theo đúng chính sách học cải thiện hoặc học bổ sung, không áp luồng học mới một cách máy móc.

### 9.2. Trùng lịch mới phát sinh

Một lớp không trùng lịch lúc xem danh sách vẫn có thể trùng nếu:

- Sinh viên vừa xác nhận lớp khác trong một cửa sổ khác.
- Phòng đào tạo thay lịch, tuần học hoặc buổi học thay thế trước lúc chốt.
- Một ngoại lệ lịch chỉ áp dụng cho một số buổi nhưng bị hiểu là miễn toàn bộ xung đột.

So sánh phải dựa trên những buổi học thực sự giao nhau theo cấu trúc lịch của trường. Nếu có điều kiện di chuyển giữa cơ sở, thời gian đệm cũng là quy tắc riêng cần được xác định. Nếu lịch đổi sau xác nhận, xử lý xung đột sau thay đổi, không giả vờ kiểm tra trước đó đã bảo đảm cho mọi lịch tương lai.

### 9.3. Danh sách chờ và học lại

Được xếp đầu danh sách chờ không bảo đảm đủ điều kiện ở lần xét sau. Sinh viên có thể đã chạm giới hạn tín chỉ, có lịch trùng mới hoặc bị khóa học vụ. Việc cấp suất từ danh sách chờ phải kiểm tra lại điều kiện và áp đúng thứ tự, nhóm ưu tiên, hạn phản hồi của phiên bản chính sách.

Học lại cần liên kết với lần đăng ký/kết quả trước để xác định diện học lại. Không sửa bản ghi cũ thành lớp mới. Việc tính điểm thay thế hay giữ cả hai kết quả là nghiệp vụ về điểm và tích lũy sau này, không phải kết quả tự động của thao tác xác nhận lớp học lại.

### 9.4. Đổi lớp và thời hạn đóng cổng

Nếu trường cho phép đổi lớp với cam kết không mất lớp cũ khi lớp mới hết suất, thao tác đổi phải chốt được cả việc nhận suất lớp mới và rời lớp cũ như một kết quả nhất quán. Không hủy lớp cũ trước rồi mới thử đăng ký lớp mới mà vẫn gọi đó là đổi an toàn.

Theo chính sách thời hạn của ví dụ, yêu cầu đang kiểm tra nhưng chưa chốt khi đến 17:00 ngày 15/01/2027 không được xác nhận trong đợt chính. Ngược lại, nếu đã chốt trước hạn nhưng phản hồi đến sau hạn, kết quả vẫn là đã xác nhận. Thời điểm quyết định phải lấy từ hệ thống có thẩm quyền, không từ đồng hồ trên trình duyệt sinh viên.

## 10. Bằng chứng xác nhận và khả năng tra cứu

Biên nhận nghiệp vụ nên có:

- Mã yêu cầu và mã đăng ký đã tạo hoặc bị tác động.
- Sinh viên, học phần, lớp học phần, kỳ và loại đăng ký, gồm học mới/học lại/cải thiện nếu áp dụng.
- Trạng thái kết quả, thời điểm chốt và múi giờ hiển thị.
- Chương trình và chính sách được áp dụng.
- Lịch lớp tại phiên bản dùng để xác nhận hoặc cách xem lịch hiện tại và lịch sử thay đổi.
- Tổng tín chỉ sau giao dịch; tình trạng học phí và bước tiếp theo nếu có.
- Với kết quả chưa thành công: lý do, điều kiện còn thiếu và hành động tiếp theo có thể thực hiện.

Thông tin nội bộ bổ sung gồm phiên bản dữ liệu đã kiểm tra, kết quả từng quy tắc, quyết định ngoại lệ, người thực hiện thay mặt nếu có và lịch sử xử lý gửi lại. Chỉ lưu và hiển thị dữ liệu cần thiết theo quyền truy cập; không đưa chi tiết công nợ hoặc hồ sơ điểm của sinh viên khác vào thông báo hết suất.

Ví dụ phản hồi cho `SV001`:

> Đã xác nhận đăng ký `DK-A01` vào `LHP-CS201-02`, học phần `HP-CS201`, kỳ `NH2026-2027-HK2`. Khối lượng đăng ký hiện tại: 18 tín chỉ. Áp dụng `CT-CNTT-K2026-v1` và `HV-DK-2027.1`. Học phí đang được cập nhật theo đăng ký đã xác nhận.

Ví dụ phản hồi cho `SV002`:

> Chưa đăng ký được `LHP-CS201-02` vì lớp đã hết suất tại thời điểm chốt. Yêu cầu `YC-B01` chưa tạo đăng ký có hiệu lực. Bạn có thể chọn lớp khác hoặc tham gia danh sách chờ theo đợt này.

Nếu phản hồi bị gián đoạn, sinh viên cần tra cứu được bằng mã yêu cầu. Màn hình tra cứu và màn hình gửi lại phải dùng cùng kết quả đã chốt, tránh một bên báo thất bại trong khi danh sách lớp đã ghi nhận thành công.

## 11. Các tình huống dùng để kiểm chứng yêu cầu

| Tình huống | Kết quả mong đợi | Điều cần bảo vệ |
|---|---|---|
| Đủ điều kiện, còn suất, không thay đổi dữ liệu | Tạo một đăng ký xác nhận, dùng một suất | Kết quả và suất nhất quán |
| Hai sinh viên tranh suất cuối | Tối đa một người xác nhận; người còn lại nhận hết suất | Không vượt sức chứa |
| Hai yêu cầu khác nhau của cùng sinh viên cùng thêm lớp | Chỉ một đăng ký có hiệu lực | Chống trùng ở phạm vi nghiệp vụ |
| Gửi lại cùng mã sau khi mất mạng | Trả lại mã và trạng thái đã chốt | Không nhân đôi đăng ký/học phí |
| Gửi lại mã cũ nhưng đổi lớp đích | Báo xung đột nội dung yêu cầu | Không dùng kết quả của giao dịch khác |
| Kiểm tra đạt rồi lớp đổi lịch gây trùng | Đánh giá lại; không xác nhận nếu chưa có ngoại lệ hợp lệ | Không dùng lịch cũ để chốt |
| Có 15 tín chỉ, đồng thời thêm hai lớp 3 tín chỉ | Theo giới hạn 20, không chốt cả hai thành 21 | Tính tổng trên dữ liệu đã chốt |
| Điểm tiên quyết đang chờ phúc khảo | Chưa dùng điểm kỳ vọng để xác nhận | Đúng nguồn kết quả chính thức |
| Công nhận tín chỉ đã được duyệt đáp ứng tiên quyết | Chấp nhận theo phạm vi quyết định | Không ép học lại tiên quyết đã được công nhận |
| Có ngoại lệ vượt tín chỉ nhưng vẫn trùng lịch | Vẫn từ chối do trùng lịch nếu chưa được miễn riêng | Ngoại lệ không vượt quá phạm vi |
| Dịch vụ kiểm tra khóa không phản hồi | Chưa xác nhận, nêu trạng thái có thể thử lại | Không đánh đồng chưa biết với đạt |
| Chốt xong nhưng gửi thông báo lỗi | Đăng ký vẫn xác nhận, thông báo được xử lý lại | Tách kết quả học vụ khỏi kênh thông báo |
| Có suất trống cho người đầu danh sách chờ nhưng người đó bị khóa | Không cấp suất khi chưa đủ điều kiện; xử lý thứ tự theo chính sách | Không tự động bỏ qua kiểm tra |
| Chương trình khóa mới bỏ tiên quyết nhưng khóa cũ vẫn yêu cầu | Dùng chương trình áp dụng cho sinh viên khóa cũ | Không áp nhầm chương trình |
| Yêu cầu đến trước hạn nhưng chưa chốt khi đóng cổng | Không xác nhận theo chính sách giả định | Phân biệt tiếp nhận và thời điểm có hiệu lực |

Các kết quả trên gắn với chính sách minh họa đã nêu. Nếu cơ sở cho phép tiếp tục xử lý yêu cầu đã tiếp nhận trước hạn, hoặc cho giữ chỗ chờ duyệt, cần thay cả quy tắc, trạng thái, thời hạn và cách tính suất; không chỉ sửa lời nhắn cho sinh viên.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Màn hình kiểm tra đạt lập tức báo “Đã có suất” | Đồng nhất kết quả kiểm tra với quyết định chốt; hai người có thể cùng được hứa suất cuối | Sai: dựa vào `checked = true`. Đúng: đánh giá tính còn hiệu lực và chỉ báo xác nhận sau khi đăng ký, suất, kết quả cùng chốt; hết suất phải là kết quả riêng |
| Lấy chương trình mới nhất cho mọi sinh viên | Làm mất tiên quyết của khóa cũ hoặc áp giới hạn sai cơ sở | Tra cơ sở, khóa, quyết định chuyển chương trình và phiên bản chính sách; ghi đúng `CT-CNTT-K2026-v1` vào bằng chứng thay vì liên kết “bản mới nhất” |
| Không đọc được điểm/khóa thì coi là đạt; hồ sơ công nhận đang nộp cũng được dùng | Nhầm thiếu dữ kiện với bằng chứng đáp ứng; cấp quyền học sai điều kiện | Đưa điều kiện về “chưa xác định”, nêu chưa có suất; chỉ đánh giá đạt khi có kết quả chính thức hoặc quyết định công nhận đúng phạm vi và đã có hiệu lực |
| Chỉ bảo vệ sĩ số từng lớp, bỏ qua hai yêu cầu đồng thời của cùng sinh viên | Cả hai yêu cầu cùng tính trên nền 15 tín chỉ rồi chốt thành 21, vượt mức 20 | Kiểm soát tổng tín chỉ và đăng ký đang hiệu lực tại điểm chốt theo sinh viên, cùng với suất theo lớp; yêu cầu chốt sau phải xét phần tăng đã chốt trước |
| Có phép học 22 tín chỉ nên bỏ qua trùng lịch | Mở rộng ngoại lệ ngoài phạm vi được duyệt; sinh viên được xếp hai buổi học không thể cùng tham dự | Lưu mã, thẩm quyền, kỳ và điều kiện được miễn; chỉ miễn giới hạn tín chỉ. Nếu trùng lịch chưa có ngoại lệ riêng hợp lệ thì chưa xác nhận |
| Gửi lại sau mất mạng tạo đăng ký mới, hoặc coi hai mã khác nhau luôn là hai lần học hợp lệ | Nhầm nhận diện yêu cầu với quy tắc chống trùng; nhân đôi suất và học phí | Cùng mã + cùng nội dung trả kết quả cũ; cùng mã + đổi nội dung báo xung đột. Hai mã khác nhau vẫn kiểm tra trùng theo sinh viên, học phần/nhóm tương đương, kỳ và trạng thái |
| Học phí/email lỗi thì tự hủy đăng ký đã chốt | Trộn hậu xử lý với quyền học; suất có thể bị cấp cho người khác dù sinh viên đã nhận xác nhận | Giữ `DK-A01` có hiệu lực theo mô hình giả định; xử lý lại và đối soát công việc theo mã đăng ký. Hủy/rút chỉ bằng nghiệp vụ được phép, không bằng lỗi thông báo |

## Bài thực hành

### Đề bài

Tiếp tục dùng `CS-MH`, `CT-CNTT-K2026-v1` và `HV-DK-2027.1`. Mỗi tình huống sau độc lập, không cộng dồn sĩ số hay số tín chỉ giữa các câu.

1. **Tra cứu kết quả đã chốt:** `YC-A01` đã tạo `DK-A01` cho `SV001`, dùng một suất, tổng tín chỉ từ 15 thành 18. Trình duyệt mất phản hồi rồi gửi lại đúng mã, lớp và nội dung. Viết phản hồi tối thiểu gồm trạng thái, mã đăng ký, số tín chỉ và hành động tiếp theo; xác định có cấp lại suất hay phát sinh thêm học phí không.
2. **Nguồn bằng chứng tiên quyết:** `SV003` có 15 tín chỉ, muốn thêm `HP-CS201` 3 tín chỉ, không trùng lịch, không bị khóa, lớp còn suất. Sinh viên chưa đạt `HP-CS101` tại cơ sở, đã nộp hồ sơ xin công nhận từ trường khác. Xét riêng hai ảnh chụp: (a) hồ sơ chưa duyệt; (b) quyết định được phê duyệt và có hiệu lực trước điểm chốt, ghi rõ đáp ứng tiên quyết `HP-CS101` nhưng không nói miễn `HP-CS201`. Lập hai dòng kết quả kiểm tra, quyết định đăng ký và lý do; nêu bằng chứng phải lưu.
3. **Ngoại lệ có giới hạn:** `SV001` đang có 18 tín chỉ, thêm `HP-CS201` 3 tín chỉ. Có quyết định đúng thẩm quyền cho phép tối đa 22 tín chỉ, còn hiệu lực cho kỳ này, nhưng lịch lớp mới trùng với một lớp đang có hiệu lực và không có phép miễn trùng lịch. Các điều kiện khác đạt. Tính tổng mới, kết luận có xác nhận ngay không và liệt kê ít nhất ba thông tin cần lưu để giải thích.
4. **Tranh suất cuối:** `LHP-CS201-02` đang 39/40, `SV001` và `SV002` đều có 15 tín chỉ, đủ tiên quyết, không trùng lịch và không bị khóa. Cả hai thấy “Kiểm tra đạt”; yêu cầu `YC-A01` chốt hợp lệ trước `YC-B01`. Lập bảng kết quả từng yêu cầu với mã đăng ký nếu có, sĩ số cuối, tín chỉ tăng thêm và hai thông báo không gây hiểu nhầm. Thêm một tiêu chí nghiệm thu cho trường hợp `SV002` chọn danh sách chờ.
5. **Thiết kế phục hồi sau xác nhận:** `YC-A01` đã tạo `DK-A01` lúc 16:59:59 ngày 15/01/2027, trước hạn 17:00 cùng ngày, múi giờ `Asia/Ho_Chi_Minh`; quyền học và suất đã chốt. Đến 17:00:10, đồng bộ học phí và gửi email cùng lỗi, sinh viên gửi lại đúng yêu cầu cũ. Viết bảng gồm trạng thái quyền học, cách trả kết quả sau đóng cổng, công việc cần xử lý lại/đối soát và hành động cấm. Bổ sung ba tiêu chí nghiệm thu để không mất đăng ký, thu trùng hoặc gửi sai kết quả.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. **Tra cứu:** “Yêu cầu `YC-A01` đã xác nhận đăng ký `DK-A01` vào `LHP-CS201-02`, kỳ `NH2026-2027-HK2`; tổng khối lượng hiện tại 18 tín chỉ. Bạn có thể tra cứu đăng ký và tình trạng học phí theo mã này.” Trả thời điểm chốt gốc nếu có trên biên nhận. Không cấp thêm suất hoặc tạo nghĩa vụ học phí mới, vì đây là lấy lại kết quả của cùng ý định đã xử lý, không khởi tạo lần học khác.
2. **Công nhận tín chỉ:** (a) Chưa có bằng chứng được chấp nhận đáp ứng tiên quyết, không xác nhận, tín chỉ vẫn 15; hồ sơ đang nộp không phải quyết định. (b) Điều kiện tiên quyết đạt theo quyết định, tổng dự kiến `15 + 3 = 18 ≤ 20`; có thể chốt nếu các điều kiện đã nêu vẫn hợp lệ và còn cấp được suất. Lưu mã quyết định, ngày hiệu lực, phạm vi đáp ứng `HP-CS101`, cơ sở/chương trình/chính sách áp dụng và kết quả kiểm tra tại điểm chốt. Không suy ra miễn `HP-CS201` hoặc đã có tín chỉ tốt nghiệp của học phần đó, vì quyết định không cấp quyền ấy.
3. **Phạm vi ngoại lệ:** Tổng dự kiến `18 + 3 = 21 ≤ 22`, nên điều kiện khối lượng được bao phủ nhưng chưa thể xác nhận do còn trùng lịch. Lưu ít nhất mã quyết định ngoại lệ, người/thẩm quyền duyệt, kỳ và thời hạn, phạm vi chỉ miễn giới hạn tín chỉ, phiên bản chính sách và bằng chứng hai lịch xung đột. Quyết định vượt tín chỉ không tự miễn các điều kiện khác.
4. **Suất cuối:**

   | Yêu cầu | Kết quả | Tín chỉ tăng thêm | Sĩ số sau xử lý |
   |---|---|---:|---:|
   | `YC-A01` | Tạo `DK-A01` có hiệu lực | +3, tổng 18 | 40/40 |
   | `YC-B01` | Hết suất, không tạo đăng ký | +0, vẫn 15 | 40/40 |

   Thông báo A: “Đã xác nhận `DK-A01`, bạn đã có suất.” Thông báo B: “Chưa đăng ký được vì lớp hết suất tại lúc chốt; bạn có thể chọn lớp khác hoặc tham gia danh sách chờ.” Trước khi chốt, cả hai chỉ được thông báo “Kiểm tra điều kiện đạt, chưa bảo đảm suất”. Tiêu chí chờ: cho trước `YC-B01` hết suất, khi `SV002` đồng ý chờ thì tạo mục chờ riêng, không tăng 40/40 và không tăng 15 tín chỉ; lúc có suất phải xét lại. Chỉ một giao dịch được sử dụng suất cuối nên không thể thành 41/40.
5. **Phục hồi:**

   | Nội dung | Kết quả cần giữ / xử lý |
   |---|---|
   | Quyền học | `DK-A01` vẫn đã xác nhận, suất vẫn thuộc sinh viên |
   | Gửi lại sau 17:00 | Trả mã và thời điểm chốt 16:59:59 cũ; không coi đây là yêu cầu đăng ký mới sau hạn |
   | Học phí | Xử lý lại công việc chuyển tiếp gắn `DK-A01`, đối soát để không bỏ sót và không ghi hai nghĩa vụ cho cùng đăng ký |
   | Thông báo | Gửi lại đúng kết quả đã chốt; màn hình tra cứu và thông báo cùng phản ánh đăng ký xác nhận |
   | Không được làm | Không tự hủy, giải phóng suất hoặc yêu cầu sinh viên đăng ký lại vì lỗi hai bước sau chốt |

   Ba tiêu chí nghiệm thu: (i) khi công việc chuyển tiếp lỗi, tra cứu vẫn thấy `DK-A01` có hiệu lực và sĩ số không giảm; (ii) khi cùng công việc học phí được xử lý lại hai lần, kết quả đối soát chỉ có một nghĩa vụ tương ứng; (iii) khi gửi lại yêu cầu sau hạn hoặc gửi lại email, kết quả vẫn dùng mã và thời điểm chốt gốc, không báo đăng ký thất bại. Lý do là quyền học đã được quyết định hợp lệ trước hạn; lỗi kênh chuyển tiếp không đảo ngược quyết định ấy.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một sinh viên có hai lần thi không nhất thiết có hai lần đăng ký học?
2. “Kiểm tra đã chạy xong” khác “mọi điều kiện đủ để xác nhận” như thế nào?
3. Vì sao phải lưu phiên bản lịch dùng khi chốt nếu màn hình đã luôn hiển thị lịch mới nhất?
4. Một chương trình mới bỏ tiên quyết có tự làm thay đổi đăng ký đang xét của sinh viên khóa cũ không?
5. Người đầu danh sách chờ có được xem là người giữ suất không? Điều gì phải được xét khi có suất trống?
6. Nếu điểm thay đổi sau phúc khảo có hiệu lực sau khi đã xác nhận, có được viết lại lịch sử thành chưa từng đăng ký không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Không nhất thiết.** Lần đăng ký là quan hệ học có vòng đời riêng; lần thi là một lần đánh giá. Chính sách có thể cho nhiều lần thi trong cùng một lần đăng ký; học lại ở kỳ sau mới là một lần đăng ký mới, có liên kết với kết quả trước.
2. **Chạy xong chưa chắc đã đủ căn cứ.** Mỗi điều kiện có thể đạt, không đạt hoặc chưa xác định. Chỉ xác nhận khi điều kiện bắt buộc đều đạt hoặc được ngoại lệ hợp lệ bao phủ, còn hiệu lực tại điểm chốt và cấp được suất; nguồn kiểm tra không phản hồi không được coi là đạt.
3. **Để giải thích quyết định theo thời điểm.** Lịch hiện tại có thể đã đổi sau xác nhận. Giữ phiên bản lịch và bằng chứng dùng lúc chốt cho phép phân biệt lỗi kiểm tra cũ với xung đột mới phát sinh, rồi xử lý tác động mà không sửa lịch sử tùy ý.
4. **Không tự động.** Chương trình áp dụng được xác định theo cơ sở, khóa, quyết định chuyển đổi và hiệu lực chính sách. Sinh viên khóa cũ vẫn theo chương trình đã xác định cho mình, trừ có quyết định chuyển tiếp hợp lệ bao phủ trường hợp đó.
5. **Không trong mô hình của bài.** Danh sách chờ là nhu cầu chờ, không chiếm suất. Khi có suất, xét lại tư cách, tiên quyết, lịch, khối lượng, khóa và thời hạn; đồng thời áp thứ tự, nhóm ưu tiên và hạn phản hồi đã được chính sách quy định.
6. **Không.** Giữ quyết định và dữ kiện hợp lệ đã dùng tại điểm chốt; đưa thay đổi điểm vào luồng rà soát tác động học vụ. Nếu cần hủy/rút hoặc thay đổi quyền học, phải có nghiệp vụ và thẩm quyền tương ứng, không biến dữ kiện mới thành một lịch sử chưa từng xảy ra.

</details>

## Checklist nghiệm thu

- [ ] Yêu cầu xác định sinh viên, học phần, lớp học phần, kỳ và loại thao tác; không dùng lần thi thay cho lần đăng ký.
- [ ] Hồ sơ quyết định chỉ ra cơ sở, chương trình theo khóa, quyết định chuyển đổi nếu có và phiên bản chính sách thực sự áp dụng.
- [ ] Mỗi điều kiện có kết quả đạt/không đạt/chưa xác định; không xác nhận khi nguồn bắt buộc chưa có dữ kiện hợp lệ.
- [ ] Tiên quyết dùng điểm chính thức hoặc công nhận tín chỉ đã duyệt, đúng phạm vi và hiệu lực; hồ sơ chờ phúc khảo/công nhận không bị xem là đã đạt.
- [ ] Kiểm tra lịch theo buổi/tuần, phiên bản và đăng ký đang hiệu lực; phát hiện thay đổi trước chốt thì đánh giá lại.
- [ ] Ca tranh suất cuối chỉ tạo tối đa một đăng ký; tổng sĩ số và chỉ tiêu nhóm nếu có không vượt giới hạn được phê duyệt.
- [ ] Ca hai yêu cầu đồng thời của cùng sinh viên không tạo đăng ký trùng hoặc làm tổng tín chỉ vượt giới hạn/ngoại lệ áp dụng.
- [ ] Cùng mã và cùng nội dung trả kết quả gốc; cùng mã đổi nội dung bị báo xung đột; hai mã khác nhau vẫn chịu quy tắc chống trùng.
- [ ] Ngoại lệ lưu đủ thẩm quyền, phạm vi và thời hạn; người chờ suất/học lại được kiểm tra đúng chính sách chứ không tự động xác nhận.
- [ ] Biên nhận chỉ báo đã xác nhận khi đăng ký, suất và kết quả đã chốt; ghi thời điểm/múi giờ, không để lộ hồ sơ của sinh viên khác.
- [ ] Yêu cầu chốt trước hạn nhưng phản hồi sau hạn vẫn tra cứu được kết quả gốc; yêu cầu chưa chốt tại hạn không được xác nhận theo chính sách mẫu.
- [ ] Lỗi học phí/thông báo có công việc xử lý lại và đối soát; không tự hủy quyền học, giải phóng suất hoặc phát sinh thu trùng.

## 13. Chốt kiến thức

Một đăng ký chỉ được gọi là đã xác nhận khi có quyết định hợp lệ theo đúng cơ sở đào tạo, chương trình của sinh viên và phiên bản chính sách; có suất được cấp; và có bản ghi có hiệu lực được chốt nhất quán. Kết quả kiểm tra trước đó là đầu vào của quyết định, không phải bản thân quyết định.

Ranh giới cần làm rõ nhất là giữa **đã kiểm tra**, **đang chờ** và **đã được cấp quyền học**. Làm rõ ranh giới này giúp xử lý được suất cuối, yêu cầu đồng thời, gửi lại, học lại, phúc khảo và công nhận tín chỉ mà vẫn giải thích được vì sao một sinh viên được hoặc chưa được đăng ký.

## Tài liệu tham khảo

1. **Bộ Giáo dục và Đào tạo, Thông tư 08/2021/TT-BGDĐT ban hành Quy chế đào tạo trình độ đại học**: Tra cứu quy định về tổ chức đào tạo, đăng ký học tập, đánh giá kết quả và công nhận kết quả học tập; khi triển khai phải đối chiếu tình trạng hiệu lực, quy định chuyển tiếp và quy chế cụ thể của cơ sở. [Bản công bố trên Cổng Thông tin điện tử Chính phủ](https://vanban.chinhphu.vn/default.aspx?docid=203159&pageid=27160).
2. **European Commission, ECTS Users' Guide 2015**: Tra cứu nguyên tắc minh bạch chương trình, khối lượng học tập, công nhận và chuyển tín chỉ; hữu ích để xác định bằng chứng công nhận chứ không đồng nhất đăng ký lớp với tín chỉ đã tích lũy. [Tài liệu chính thức của European Education Area](https://education.ec.europa.eu/document/ects-users-guide-2015).
3. **1EdTech, Edu-API**: Tra cứu phạm vi trao đổi dữ liệu học vụ giữa hệ thống quản lý sinh viên và hệ thống dạy học, gồm danh mục học phần và đăng ký; dùng để làm rõ dữ liệu chuyển tiếp sau quyết định xác nhận. [Trang chuẩn chính thức](https://www.1edtech.org/standards/edu-api).

Các nguồn trên hỗ trợ khung học vụ, công nhận kết quả và trao đổi dữ liệu; không phải nguồn quy định ngưỡng 20/22 tín chỉ, thứ tự cấp suất hay thời điểm đóng cổng của `CS-MH`. Những chi tiết đó là chính sách minh họa trong bài, phải được cơ sở phê duyệt riêng khi áp dụng.
