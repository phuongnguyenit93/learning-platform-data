# Quản lý phiên bản danh mục theo ngày hiệu lực

> **Trọng tâm:** Xác định duy nhất phiên bản danh mục theo phạm vi và thời điểm nghiệp vụ đã được cơ sở chọn, kể cả khi lịch hẹn, chỉ định và thu tiền nằm ở các ngày khác nhau. **Nguyên tắc cốt lõi:** Giao dịch đã chốt giữ căn cứ giá ban đầu; thay đổi danh mục, quyền lợi, kết quả và khoản thu phải được quản lý riêng, có quyền duyệt và lưu vết thay vì sửa đè lịch sử.

## Mục tiêu học tập

- Phân biệt mã dịch vụ ổn định, phiên bản danh mục, phiên bản kết quả và phiên bản quyền lợi trên cùng một chỉ định.
- Thiết kế khoảng hiệu lực không chồng lấn và chọn đúng phiên bản tại mốc chuyển ngày theo múi giờ đã quy định.
- Lập bộ tiêu chí nghiệm thu cho công bố danh mục, xác nhận chỉ định và xử lý màn hình đang dùng báo giá cũ.
- Tính phần phí mỗi bên chịu và số tiền thực hoàn khi hủy dịch vụ đã thu tiền mà không dùng giá hiện hành thay giá gốc.
- Kiểm chứng gộp hồ sơ trùng, đặt trùng lịch và điều chỉnh kết quả mà vẫn giữ được liên kết phiên bản và quyền truy cập phù hợp.

## 1. Bài toán nghiệp vụ

Danh mục dịch vụ của cơ sở y tế thay đổi theo thời gian: giá được điều chỉnh, dịch vụ tạm ngừng nhận chỉ định mới, địa điểm thực hiện thay đổi hoặc điều kiện áp dụng được cập nhật. Một lần thay đổi có thể tác động đồng thời đến đặt lịch, tiếp nhận, chỉ định, thu phí và đối chiếu quyền lợi bảo hiểm.

Nếu chỉ sửa trực tiếp dòng danh mục hiện tại, hệ thống có thể tính lại hóa đơn cũ bằng giá mới, từ chối trả kết quả cho dịch vụ đã ngừng nhận mới, hoặc không giải thích được vì sao hai người bệnh được báo hai mức giá khác nhau. Quản lý phiên bản giải quyết vấn đề này bằng cách trả lời tách biệt:

- Dịch vụ có danh tính gì và đang thuộc phạm vi áp dụng nào?
- Quy định nào có hiệu lực tại thời điểm nghiệp vụ cần xét?
- Giao dịch cụ thể đã sử dụng phiên bản nào, giá nào và cách phân chia viện phí nào?
- Khi quy định thay đổi, những giao dịch đang dở dang được xử lý ra sao?

Bài học tập trung vào phân tích nghiệp vụ danh mục dịch vụ, không hướng dẫn chẩn đoán, điều trị hoặc xây dựng chỉ định chuyên môn. Mọi cơ sở, mã dịch vụ, giá, ngày tháng và quy tắc bảo hiểm dưới đây đều **giả lập để học tập**, không phải biểu phí hay chính sách thực tế.

## 2. Phân biệt các đối tượng trước khi quản lý phiên bản

| Đối tượng | Vai trò trong quy trình | Quan hệ với phiên bản danh mục |
|---|---|---|
| Hồ sơ người bệnh | Nhận diện người bệnh, thông tin hành chính và liên kết hồ sơ | Không phải nơi lưu giá dịch vụ; gộp hồ sơ không làm đổi giá đã ghi nhận |
| Lịch hẹn | Giữ thời gian, địa điểm và nguồn lực dự kiến | Có thể lưu báo giá tham khảo, nhưng không mặc nhiên khóa giá |
| Lượt khám | Một lần tiếp nhận và xử lý dịch vụ tại cơ sở | Có thể chứa nhiều chỉ định phát sinh vào các thời điểm khác nhau |
| Chỉ định dịch vụ | Yêu cầu thực hiện một dịch vụ trong lượt khám | Gắn phiên bản danh mục và căn cứ tính phí theo quy tắc đã chốt |
| Kết quả | Đầu ra nghiệp vụ gắn với chỉ định đã thực hiện | Không chọn lại phiên bản danh mục khi trả hoặc điều chỉnh kết quả |
| Dòng viện phí | Khoản phải thu, đã thu, điều chỉnh hoặc hoàn trả | Lưu số tiền và phân bổ từng bên; không tính lại lịch sử bằng danh mục hiện tại |

Một lịch hẹn có thể bị hủy trước khi tạo lượt khám. Một lượt khám có thể có nhiều chỉ định, mỗi chỉ định dùng phiên bản hợp lệ tại thời điểm riêng. Một chỉ định cũng có thể có nhiều bản kết quả do điều chỉnh có lưu vết. Vì vậy, không được dùng chung một trường “phiên bản” để thay thế cả phiên bản danh mục, phiên bản kết quả và phiên bản quyết toán viện phí.

## 3. Chọn rõ chính sách thời điểm áp dụng

### 3.1. Chính sách của cơ sở giả lập Hòa An

Hòa An sử dụng những quy tắc sau trong toàn bộ bài học:

1. Danh mục được công bố theo từng cơ sở và phạm vi dịch vụ. Bài này chỉ xét cơ sở `HA-01`, phạm vi `NGOAI_TRU`, tiền tệ `VND`.
2. Ngày giờ nghiệp vụ hiển thị theo `Asia/Ho_Chi_Minh`. Một phiên bản có hiệu lực từ đầu ngày sẽ bắt đầu lúc `00:00:00` của ngày đó theo múi giờ này.
3. Giá và điều kiện nhận mới của **chỉ định đã xác nhận** được chốt theo thời điểm hệ thống xác nhận chỉ định. Bản nháp chưa xác nhận không khóa giá.
4. Lịch hẹn chỉ giữ chỗ. Giá tại lúc đặt lịch là dự kiến và phải ghi rõ căn cứ, thời hạn báo giá. Giá cuối cùng được xác định khi xác nhận chỉ định, trừ khi có một cam kết giá riêng đã được phê duyệt.
5. Chỉ định đã xác nhận giữ phiên bản cũ khi thực hiện hoặc thu tiền sau ngày chuyển phiên bản. Chỉ định bổ sung được xác định riêng theo thời điểm xác nhận bổ sung.
6. Ngừng nhận chỉ định mới không ngăn việc hoàn tất, trả kết quả hoặc hoàn trả tiền cho các chỉ định cũ hợp lệ.
7. Không hồi tố biểu giá đã công bố vào các giao dịch đã chốt. Sai sót phải đi qua hồ sơ điều chỉnh có liên kết, lý do và phê duyệt.

Đây là lựa chọn nghiệp vụ của tình huống, không phải quy tắc áp dụng chung cho mọi cơ sở y tế. Một cơ sở khác có thể chọn ngày thực hiện hoặc ngày tiếp nhận làm căn cứ. Khi phân tích, cần ghi rõ sự lựa chọn đó và các ngoại lệ; không để lập trình viên tự suy đoán từ một trường ngày có sẵn.

### 3.2. Các mốc thời gian không được đánh đồng

| Mốc | Ý nghĩa | Có quyết định giá trong tình huống này không? |
|---|---|---|
| `appointment_at` | Giờ hẹn dự kiến | Không |
| `encounter_opened_at` | Giờ mở lượt khám | Không |
| `order_confirmed_at` | Giờ xác nhận chỉ định do máy chủ ghi | Có |
| `performed_at` | Giờ thực hiện dịch vụ | Không chọn lại giá của chỉ định đã xác nhận |
| `paid_at` | Giờ ghi nhận thu tiền | Không |
| `result_released_at` | Giờ trả kết quả | Không |
| `catalog_published_at` | Giờ công bố phiên bản | Chứng minh phiên bản đã được công bố hợp lệ |
| `catalog_valid_from` | Thời điểm bắt đầu áp dụng | Là ranh giới chọn phiên bản |

Chênh lệch giữa thời điểm thực tế và thời điểm nhập liệu phải được quản lý riêng. Ví dụ, nhập một chỉ định hôm nay rồi sửa trường giờ thành hôm qua không được coi là căn cứ hợp lệ để hưởng giá cũ. Khi quy trình có tiếp nhận ngoại tuyến, phải xác định nguồn chứng cứ, người duyệt, thời điểm sự kiện gốc và cách đối soát; không mở quyền nhập lùi ngày cho mọi nhân viên.

## 4. Mô hình phiên bản và khoảng hiệu lực

### 4.1. Mã dịch vụ ổn định, nội dung thay đổi có phiên bản

Mã ổn định như `DV-K01` nhận diện cùng một dịch vụ nghiệp vụ xuyên suốt lịch sử. Đổi giá không tạo một mã dịch vụ hoàn toàn mới. Mỗi lần công bố tạo một phiên bản danh mục bất biến và các dòng tương ứng của phiên bản đó.

Nếu bản chất dịch vụ thay đổi đến mức các giao dịch cũ và mới không còn mang cùng ý nghĩa, cần quyết định tạo mã mới và quan hệ thay thế. Không tái dùng mã của dịch vụ đã ngừng cho một dịch vụ khác chỉ vì mã đó đang trống.

Trong bài này, Hòa An dùng **bản chụp đầy đủ của danh mục theo phạm vi**: mỗi phiên bản chứa toàn bộ các dịch vụ thuộc phạm vi, kể cả trạng thái ngừng nhận mới. Cách này giúp công bố một gói giá và điều kiện nhất quán. Nếu dùng mô hình mỗi dòng có khoảng hiệu lực riêng, phải bổ sung quy tắc chống chồng lấn và thiếu dòng ở cấp dịch vụ; không trộn hai mô hình mà không định nghĩa ưu tiên.

| Thành phần dữ liệu | Nội dung tối thiểu |
|---|---|
| Danh mục gốc | `service_id`, mã dịch vụ ổn định, danh tính nghiệp vụ |
| Đầu phiên bản | `catalog_version_id`, cơ sở, phạm vi, tiền tệ, thời điểm hiệu lực, trạng thái công bố |
| Dòng phiên bản | `service_item_version_id`, dịch vụ, tên hiển thị, đơn vị tính, giá, trạng thái nhận mới, điều kiện vận hành |
| Phê duyệt | Người lập, người duyệt, thời điểm duyệt, lý do thay đổi, chứng từ nội bộ liên quan |
| Liên kết giao dịch | Chỉ định, dòng phí và bản chụp dữ liệu thực tế đã sử dụng |

Giá trị tiền nên dùng số nguyên đơn vị đồng trong ví dụ này. Không dùng số thực xấp xỉ cho số tiền phải thu. Nếu một cơ sở có nhiều tiền tệ hoặc đơn vị làm tròn khác, phải định nghĩa riêng.

### 4.2. Quy ước khoảng nửa mở

Mỗi phiên bản sử dụng khoảng:

```text
[valid_from, valid_to)

Áp dụng khi: valid_from <= thời_điểm_căn_cứ < valid_to
Nếu valid_to rỗng: không có mốc kết thúc đã xác định.
```

Mốc đầu được tính, mốc cuối không được tính. Đây là quy ước nghiệp vụ nội bộ của bài, không phải khẳng định mọi kiểu dữ liệu khoảng thời gian trong chuẩn trao đổi đều có cùng ngữ nghĩa; khi tích hợp phải đặc tả phép chuyển đổi riêng. Với hai phiên bản liên tiếp:

```text
CAT-HA-01-V1: [2026-06-01 00:00:00+07:00, 2026-07-01 00:00:00+07:00)
CAT-HA-01-V2: [2026-07-01 00:00:00+07:00, không giới hạn)
```

Chỉ định xác nhận đúng `2026-07-01 00:00:00+07:00` thuộc V2. Không dùng cách kết thúc V1 bằng `23:59:59`, vì độ chính xác phần lẻ của giây có thể tạo ra một khoảng trống.

Trong cùng một phạm vi đang cung cấp dịch vụ, tại mỗi thời điểm phải có đúng một phiên bản được công bố hợp lệ. Không được có hai phiên bản chồng lấn. Nếu cơ sở chủ ý ngừng toàn bộ phạm vi trong một khoảng, phải biểu diễn trạng thái ngừng phục vụ rõ ràng thay vì để thiếu dữ liệu khiến hệ thống tự chọn giá gần nhất.

### 4.3. Ngày hiệu lực khác ngày ghi nhận

Phiên bản V2 có thể được lập ngày 20/06, duyệt ngày 25/06, công bố ngày 28/06 nhưng đến 01/07 mới áp dụng. Lịch sử phải giải thích được cả hai câu hỏi:

- Ngày 02/07, quy định nào áp dụng cho một chỉ định mới?
- Tại ngày 24/06, nhân viên đã biết và được phép sử dụng quy định nào?

Trong tình huống này, bản dự thảo ngày 24/06 chưa đủ điều kiện báo như giá chính thức. Nếu có nhu cầu truy vấn “hệ thống đã biết gì vào thời điểm đó”, cần lưu cả lịch sử công bố/thay thế, không chỉ khoảng hiệu lực nghiệp vụ. Bản ghi đã công bố không bị sửa đè để làm biến mất dấu vết sai sót.

## 5. Bảng thay đổi mẫu và tác động vận hành

Tất cả số tiền trong bảng là đồng Việt Nam, một đơn vị dịch vụ.

| Mã dịch vụ | Nội dung giả lập | V1, trước 01/07/2026 | V2, từ 01/07/2026 |
|---|---|---|---|
| `DV-K01` | Dịch vụ khám tiêu chuẩn | 200.000, nhận mới | 230.000, nhận mới |
| `DV-C01` | Dịch vụ cận lâm sàng A | 150.000, nhận mới | 180.000, nhận mới |
| `DV-H01` | Cấp bản sao hồ sơ theo yêu cầu | 40.000, nhận mới | 40.000, ngừng nhận mới |

“Ngừng nhận mới” ở đây là trạng thái vận hành của danh mục, không phải xóa dịch vụ hoặc kết luận chuyên môn. Chỉ định `DV-H01` đã xác nhận theo V1 vẫn được tìm thấy và xử lý theo quy trình cũ.

Một bản so sánh trước công bố không nên chỉ hiển thị các số tiền thay đổi. Cần nêu:

- Dịch vụ nào thêm, ngừng nhận mới hoặc đổi tên/đơn vị tính.
- Chỉ định đã chốt, bản nháp, lịch hẹn tương lai và báo giá còn hạn chịu tác động nào.
- Phân hệ đặt lịch, quầy tiếp nhận, nơi thực hiện và thu phí cần nhận cùng thông tin nào.
- Những quy tắc hợp đồng hoặc quyền lợi giả lập nào cần được kiểm tra lại độc lập.

Đổi tên dịch vụ có thể không làm đổi giá nhưng vẫn ảnh hưởng thông tin trên chứng từ, giao diện trả kết quả và đối chiếu lịch sử. Tên tại lúc giao dịch cần được giữ trong bản chụp, đồng thời người dùng được phép xem tên hiện hành khi có quyền phù hợp.

## 6. Vòng đời công bố và kiểm soát quyền

### 6.1. Từ dự thảo đến phiên bản có hiệu lực

```mermaid
flowchart LR
    A[Dự thảo] --> B[Đối chiếu thay đổi]
    B --> C[Phê duyệt]
    C --> D[Công bố cho ngày hiệu lực]
    D --> E[Được chọn khi tới mốc hiệu lực]
    E --> F[Hết hiệu lực cho giao dịch mới]
    D --> G[Thu hồi trước hiệu lực có lưu vết]
```

Trước công bố phải kiểm tra ít nhất: đúng phạm vi, giá và đơn vị tính, không chồng lấn, đủ dịch vụ cần có, trạng thái nhận mới, quyền duyệt và chính sách chuyển tiếp. Công bố V2 và kết thúc khoảng áp dụng của V1 phải là một thao tác nhất quán, không để có khoảng thời gian V1 đã đóng nhưng V2 chưa được công bố.

Trạng thái công bố và hiệu lực là hai khía cạnh khác nhau. Một phiên bản có thể đã công bố nhưng chưa tới ngày hiệu lực. Một phiên bản hết hiệu lực vẫn là dữ liệu lịch sử hợp lệ. Không để nhân viên tùy ý bật cờ `active=true` để vượt qua khoảng thời gian.

Nên lưu sự kiện công bố/chấm dứt hiệu lực kèm người thực hiện và phiên bản trước/sau. Nếu hệ thống lưu trường kết thúc hiệu lực trên đầu phiên bản, thay đổi trường đó chỉ được thực hiện bằng nghiệp vụ quản lý hiệu lực có lưu vết, không phải quyền sửa nội dung tùy ý.

### 6.2. Phân quyền theo vai trò

| Vai trò giả lập | Được phép | Không được phép |
|---|---|---|
| Quản trị danh mục | Lập dự thảo, so sánh, gửi duyệt | Tự duyệt thay đổi của chính mình |
| Người duyệt được phân công | Duyệt hoặc trả lại, xem căn cứ thay đổi | Sửa giá trực tiếp trên giao dịch đã thu tiền |
| Nhân viên tiếp nhận | Xem giá hiện hành và dự kiến đã công bố, tạo lịch hẹn/lượt khám trong phạm vi công việc | Công bố danh mục hoặc sửa thời điểm xác nhận để đổi giá |
| Nhân sự tạo chỉ định | Chọn dịch vụ được phép, xem căn cứ áp dụng | Bỏ qua trạng thái ngừng nhận mới mà không có luồng ngoại lệ được duyệt |
| Thu ngân | Xem dòng phí và phân chia các bên, thu/hoàn theo quyền | Thay biểu giá hoặc xóa giao dịch đã thu |
| Nhân sự xử lý kết quả | Xem chỉ định cần thực hiện, trả/điều chỉnh kết quả theo quyền | Thay phân bổ bảo hiểm hoặc sửa phiên bản giá |
| Kiểm soát/đối soát | Tra cứu lịch sử công bố và giao dịch liên quan | Xem nội dung hồ sơ người bệnh ngoài nhu cầu, sửa lịch sử |

Người xem danh mục không mặc nhiên có quyền xem hồ sơ người bệnh. Màn hình kiểm tra tác động có thể chỉ cần mã chỉ định và số lượng giao dịch, không cần hiển thị toàn bộ kết quả hoặc thông tin sức khỏe. Nhật ký nên ghi ai, khi nào, thay đổi gì, lý do và căn cứ; quyền đọc nhật ký cũng cần được kiểm soát.

## 7. Chọn phiên bản khi phát sinh giao dịch

### 7.1. Trình tự xử lý

Khi xác nhận một chỉ định mới:

1. Xác định cơ sở, phạm vi, dịch vụ và thời điểm xác nhận từ nguồn đáng tin cậy.
2. Tìm phiên bản đã công bố có khoảng hiệu lực bao chứa thời điểm đó.
3. Yêu cầu kết quả duy nhất. Nếu không có hoặc có nhiều hơn một phiên bản, chặn xác nhận có tính phí và báo lỗi cấu hình, không âm thầm dùng giá gần nhất.
4. Kiểm tra dịch vụ có trong phiên bản, còn nhận mới và đáp ứng điều kiện vận hành.
5. Lấy giá, đơn vị và các điều kiện liên quan từ cùng phiên bản.
6. Lưu chỉ định cùng bản chụp giá, căn cứ thời gian và liên kết phiên bản trong một giao dịch nhất quán.
7. Xác định quyền lợi và phân bổ viện phí bằng bộ quy tắc riêng, sau đó lưu căn cứ của phần tính toán này.

Mã giả mô tả nghiệp vụ, không thay thế thiết kế cơ sở dữ liệu:

```text
xac_nhan_chi_dinh(yeu_cau):
    thoi_diem = gio_may_chu()
    pham_vi = (yeu_cau.co_so, yeu_cau.pham_vi, "VND")
    phien_ban = tim_da_cong_bo(pham_vi, thoi_diem)

    neu so_luong(phien_ban) != 1:
        tu_choi("Không xác định duy nhất phiên bản áp dụng")

    dong = tim_dich_vu(phien_ban, yeu_cau.service_id)
    neu dong khong_ton_tai hoac dong.ngung_nhan_moi:
        tu_choi("Dịch vụ không nhận chỉ định mới tại thời điểm này")

    neu gia_nhan_vien_da_xem khac dong.gia:
        tra_ve_yeu_cau_xac_nhan_lai_bao_gia_va_dung_luot_nay()

    luu_nguyen_tu(
        chi_dinh,
        order_confirmed_at = thoi_diem,
        catalog_version_id = phien_ban.id,
        service_item_version_id = dong.id,
        ban_chup_ten_don_vi_gia_dieu_kien = dong
    )
```

Lời gọi lại do mất mạng không được tạo thêm chỉ định hoặc thu tiền hai lần. Cần mã yêu cầu chống lặp và đối chiếu lại kết quả xác nhận trước đó. Đây là vấn đề khác với trùng lịch hẹn hoặc trùng hồ sơ người bệnh; mỗi loại có tiêu chí phát hiện riêng.

### 7.2. Giao dịch ở đúng thời điểm chuyển phiên bản

Nhân viên mở màn hình lúc 23:59 ngày 30/06 có thể đang thấy V1, nhưng bấm xác nhận sau 00:00 ngày 01/07. Theo chính sách Hòa An, thời điểm xác nhận quyết định V2. Hệ thống phải báo thay đổi giá từ 200.000 lên 230.000 và yêu cầu xác nhận lại trước khi hoàn tất, không thu thêm ngầm sau đó.

Thời điểm xác nhận chỉ định là mốc chốt được ghi nhận trong giao dịch cuối cùng; việc xem lại báo giá chưa tạo chỉ định đã xác nhận. Nếu báo giá được xác nhận lại ở một thời điểm khác, kiểm tra phiên bản phải được thực hiện lại tại lần chốt cuối.

Danh mục và các bộ nhớ đệm của phân hệ phải có nhận diện phiên bản. Không chấp nhận một gói dữ liệu mà phần giá thuộc V2 nhưng điều kiện nhận mới thuộc V1. Nếu chưa đồng bộ xong, phải báo tình trạng chưa sẵn sàng hoặc chuyển sang quy trình dự phòng được phép; không tự chọn dữ liệu cũ chỉ để tiếp tục thu phí.

## 8. Lưu bản chụp để không viết lại lịch sử

Một dòng chỉ định hoặc dòng phí cần giữ đủ bằng chứng áp dụng, chẳng hạn:

```text
order_id: ORD-0701-001
patient_id_at_creation: BN-010
encounter_id: ENC-0701-010
service_id: DV-K01
catalog_version_id: CAT-HA-01-V2
service_item_version_id: CAT-V2-DV-K01
order_confirmed_at: 2026-07-01T08:15:00+07:00
pricing_basis: ORDER_CONFIRMED_AT
service_name_snapshot: Dịch vụ khám tiêu chuẩn
unit_snapshot: lượt
quantity: 1
unit_price_vnd: 230000
charge_amount_vnd: 230000
```

Bản chụp không thay thế liên kết đến phiên bản gốc. Hai loại bằng chứng bổ sung cho nhau: bản chụp giúp đọc đúng giao dịch, liên kết giúp giải thích nguồn quy định. Không chỉ lưu `service_id` rồi mỗi lần mở hóa đơn lại tra giá hiện tại.

Các loại điều chỉnh phải tách bạch:

- **Sai dữ liệu danh mục tương lai:** sửa dự thảo hoặc thu hồi bản đã công bố nhưng chưa hiệu lực theo quy trình, rồi công bố bản thay thế có lưu vết.
- **Sai quy định đang có hiệu lực:** lập phiên bản sửa đổi có hiệu lực ở mốc tiếp theo đã duyệt; không sửa đè nội dung đã áp dụng. Có thể có quy trình đánh giá ảnh hưởng giao dịch cũ riêng.
- **Sai dòng phí của giao dịch cụ thể:** lập điều chỉnh gắn giao dịch gốc, giữ số tiền trước/sau và thẩm quyền duyệt.
- **Sai kết quả:** lập bản kết quả điều chỉnh với lý do, người duyệt và liên kết bản trước; không thay danh mục để che việc sửa kết quả.

“Quay lui” sau khi V2 đã được sử dụng không có nghĩa xóa V2 và đổi các chỉ định về V1. Có thể công bố V3 với giá trị giống V1 cho giao dịch mới từ mốc đã duyệt. Các giao dịch V2 vẫn cần được giữ và đánh giá riêng.

## 9. Giá danh mục không phải số tiền bảo hiểm chắc chắn thanh toán

Phiên bản danh mục xác định giá và điều kiện dịch vụ. Quyền lợi bảo hiểm còn phụ thuộc đối tượng, thời gian đủ điều kiện, phạm vi hợp đồng, hạn mức, chứng từ và kết quả đối chiếu. Không suy từ “có bảo hiểm” thành “bảo hiểm trả toàn bộ giá danh mục”.

Trong một tình huống **giả lập độc lập**, chỉ định `ORD-0701-001` có giá V2 là 230.000 đồng. Quy tắc quyền lợi `QL-HA-07` được bộ phận phụ trách xác nhận có các dữ kiện:

- Cơ sở tính phần bảo hiểm: 200.000 đồng, không phải toàn bộ giá 230.000 đồng.
- Bên bảo hiểm chịu 70% của 200.000 đồng: 140.000 đồng.
- Đơn vị tài trợ chịu cố định 30.000 đồng cho giao dịch này.
- Người bệnh chịu phần còn lại: 230.000 − 140.000 − 30.000 = 60.000 đồng.

| Bên chịu phí | Số tiền | Căn cứ phải giữ |
|---|---:|---|
| Bên bảo hiểm giả lập | 140.000 | Phiên bản quyền lợi, xác nhận đủ điều kiện, cơ sở tính 200.000 |
| Đơn vị tài trợ giả lập | 30.000 | Thỏa thuận và khoản hỗ trợ áp dụng cho giao dịch |
| Người bệnh | 60.000 | Phần chênh còn lại sau các khoản được xác nhận |
| Tổng | 230.000 | Bằng số tiền phải thu của dòng dịch vụ |

Quy tắc `QL-HA-07` là phiên bản quyền lợi, không phải phiên bản danh mục. Hai hệ phiên bản phải được liên kết nhưng không thay thế nhau. Phân bổ “dự kiến”, “đã xác nhận”, “đã gửi đối chiếu” và “đã thanh toán” cũng không phải một trạng thái duy nhất.

Nếu bên bảo hiểm chưa xác nhận, giao diện phải ghi khoản dự kiến, phần tạm thu và khả năng điều chỉnh theo chính sách được duyệt. Nếu sau đối chiếu có chênh lệch, tạo điều chỉnh công nợ/phân bổ có lưu vết; không sửa giá danh mục gốc chỉ để làm các số khớp nhau. Báo cáo cần phân biệt bên **chịu phí** với bên đã **thực trả tiền** tại một thời điểm.

## 10. Xử lý các tình huống chuyển tiếp

### 10.1. Lịch hẹn đi qua ngày đổi giá

Người bệnh đặt lịch ngày 28/06 cho ngày 02/07. Hệ thống có thể hiển thị giá V2 đã được công bố là 230.000 đồng cho thời điểm dự kiến, đồng thời ghi rõ đó chưa phải khóa giá. Nếu sau đó ngày khám đổi hoặc phát sinh phiên bản khác, cần thông báo và tính lại báo giá trước khi chốt chỉ định.

Nếu Hòa An muốn giữ giá tại lúc đặt cọc, phải bổ sung một cơ chế cam kết riêng: mã báo giá, dịch vụ/số lượng được bảo đảm, hạn dùng, điều kiện đổi lịch, số tiền đã đặt cọc và người phê duyệt ngoại lệ. Không dùng riêng trạng thái “đã đặt lịch” để suy ra cam kết này.

### 10.2. Chỉ định cũ, dịch vụ bổ sung mới

Một lượt khám mở ngày 30/06 có `DV-K01` được xác nhận cùng ngày với giá 200.000. Ngày 01/07, phát sinh `DV-C01` và xác nhận bổ sung với giá 180.000. Tổng hai dịch vụ là 380.000 đồng trước các phân bổ hoặc điều chỉnh khác.

Hai phiên bản khác nhau trong cùng lượt khám là hợp lệ theo chính sách đã chọn. Thu ngân phải thấy căn cứ trên từng dòng, không ép cả lượt khám về một phiên bản chỉ để màn hình có vẻ đồng nhất.

### 10.3. Hủy dịch vụ đã thu tiền

Quy tắc giả lập: dịch vụ chưa thực hiện, đủ điều kiện hủy và được người có quyền duyệt thì được đảo toàn bộ khoản phí tương ứng. Chỉ định gốc được giữ ở trạng thái đã hủy; tạo bút toán đảo và chứng từ hoàn/giảm công nợ liên kết, không xóa dòng.

Nếu `DV-K01` giá V1 200.000 đã được người bệnh trả đủ, hủy ngày 02/07 vẫn đảo 200.000 đồng, không dùng giá V2 là 230.000 đồng. Nếu có chỉ định mới thay thế sau hủy, chỉ định mới chọn phiên bản theo thời điểm xác nhận mới và phải liên kết lý do thay thế.

Với ví dụ phân bổ 230.000 ở mục 9, khi đủ điều kiện đảo toàn bộ, phần nghĩa vụ được đảo là 140.000 cho bảo hiểm, 30.000 cho tài trợ và 60.000 cho người bệnh. Nếu mới chỉ thu 60.000 của người bệnh, số hoàn tiền cho họ là 60.000; hai phần còn lại là giảm công nợ hoặc rút yêu cầu thanh toán, **không phải hoàn cho người bệnh thêm 170.000**. Nếu các bên đã trả tiền, xử lý hoàn cho từng bên theo giao dịch thanh toán gốc.

Dịch vụ đã thực hiện không được coi như một dịch vụ chưa thực hiện chỉ bằng thao tác “hủy”. Phải sử dụng quy trình điều chỉnh phù hợp được duyệt, phân biệt lý do, số lượng, phần phí và phần tiền đã chuyển. Chính sách hoàn trả thực tế cần được cơ sở xác nhận; các quy tắc trong bài chỉ dùng kiểm chứng luồng nghiệp vụ.

### 10.4. Điều chỉnh kết quả sau ngày đổi danh mục

Chỉ định `DV-C01` được xác nhận ngày 30/06 theo V1 với giá 150.000 đồng, thực hiện và trả kết quả ngày 01/07. Ngày 03/07 phát hiện lỗi nhập liệu trong kết quả.

Nhân sự có quyền lập bản kết quả điều chỉnh, ghi lý do, người duyệt, thời điểm và liên kết bản trước; giữ khả năng truy vết bản đã trả. Chỉ định vẫn liên kết V1 và giá 150.000. Việc điều chỉnh kết quả không tự tạo dịch vụ mới hoặc tự chuyển sang giá 180.000. Nếu có nghiệp vụ tài chính phát sinh riêng, phải được ghi nhận và phê duyệt riêng, không lẫn vào thao tác sửa kết quả.

### 10.5. Gộp hồ sơ và xử lý đặt trùng lịch

Hai hồ sơ `BN-010` và `BN-011` được xác minh thuộc cùng một người bằng quy trình có quyền duyệt. Khi gộp về `BN-010`, phải giữ ánh xạ mã cũ, người duyệt và lịch sử liên kết giao dịch. Chỉ định từng tạo cho `BN-011` vẫn giữ phiên bản giá, số tiền và thời điểm ban đầu; gộp hồ sơ không phải lý do tính lại giá.

Nếu hai lịch hẹn của người đó trùng thời gian và nguồn lực, kiểm tra trùng lịch cần chạy trên danh tính đã được hợp nhất hoặc ánh xạ. Không xóa một lịch hay một dòng thu chỉ vì hai hồ sơ được gộp. Cần quyết định lịch nào giữ, lịch nào hủy và xử lý khoản đặt cọc tương ứng. Đồng thời, thay phiên bản danh mục không tự giải quyết xung đột lịch hẹn.

## Sản phẩm mẫu: đặc tả một chỉ định qua ngày đổi danh mục và hủy sau thu

**Đầu vào giả lập:** Cơ sở `HA-01`, phạm vi `NGOAI_TRU`, `VND`, múi giờ `Asia/Ho_Chi_Minh`; dùng lịch V1/V2 và bảng giá ở mục 4–5. V2 đã được duyệt, công bố hợp lệ ngày 28/06/2026. Hồ sơ `BN-010` có lịch `LH-HA-01` ngày 01/07/2026 lúc 08:00, không có cam kết khóa giá. Nhân viên tiếp nhận tạo lượt `ENC-0701-010`; chỉ định `ORD-0701-001` cho một đơn vị `DV-K01` được xác nhận lúc 08:15 cùng ngày. Quyền lợi `QL-HA-07` đã được bộ phận phụ trách xác nhận với các số tiền ở mục 9. Dịch vụ chưa thực hiện; người bệnh đã nộp 60.000 đồng, hai bên còn lại chưa trả tiền. Ngày 02/07, yêu cầu hủy đủ điều kiện được người có thẩm quyền phê duyệt. Đây là một nhánh đầu-cuối riêng, không cộng dồn với các ví dụ khác.

**Sản phẩm đầu ra:** Bộ tiêu chí nghiệm thu sau là đặc tả hoàn chỉnh cho nhánh này; các mã chứng từ là mã giả lập, không phải chứng từ thực tế.

| Mã | Cho trước (Given) | Khi (When) | Kết quả phải đạt (Then) |
|---|---|---|---|
| AC-01 | Lịch giữ chỗ, không có cam kết giá | Tiếp nhận người bệnh | Tạo `ENC-0701-010` liên kết `BN-010` và `LH-HA-01`; không dùng ngày tạo lịch làm mốc giá |
| AC-02 | V2 là phiên bản duy nhất đã công bố bao chứa 01/07 08:15; `DV-K01` còn nhận mới | Xác nhận `ORD-0701-001` | Lưu `CAT-HA-01-V2`, `CAT-V2-DV-K01`, mốc xác nhận có độ lệch múi giờ, số lượng 1 và bản chụp đơn giá/thành tiền 230.000; không tạo chỉ định thứ hai khi gửi lặp cùng mã yêu cầu |
| AC-03 | Giá chốt 230.000; `QL-HA-07` được xác nhận | Phân bổ nghĩa vụ | Lưu bảo hiểm 140.000, tài trợ 30.000, người bệnh 60.000; tổng bằng 230.000; lưu căn cứ tính và trạng thái xác nhận tách khỏi thanh toán |
| AC-04 | Chỉ có người bệnh nộp tiền | Thu 60.000 | Lập `PAY-0701-001` liên kết chỉ định và bên nộp; phần người bệnh còn phải trả bằng 0; công nợ bảo hiểm 140.000, tài trợ 30.000; không đánh dấu toàn dòng đã thu đủ |
| AC-05 | Chưa thực hiện, chưa có kết quả; có phê duyệt hủy `APR-HUY-001` | Chấp nhận yêu cầu hủy ngày 02/07 | Giữ chỉ định gốc và bản chụp V2, chuyển trạng thái đã hủy; lập `REV-0702-001` đảo nghĩa vụ tổng 230.000, gồm bảo hiểm 140.000, tài trợ 30.000, người bệnh 60.000 |
| AC-06 | Đã đảo nghĩa vụ; xác minh lại chỉ thu `PAY-0701-001` và chưa hoàn trước đó | Hoàn và giảm công nợ | Lập `REF-0702-001` hoàn người bệnh 60.000 gắn thanh toán gốc; giảm/rút 140.000 bảo hiểm và 30.000 tài trợ; không hoàn 230.000 tiền mặt cho người bệnh |
| AC-07 | Hủy và hoàn/giảm đã hoàn tất | Đối soát, mở lịch sử | Nghĩa vụ ròng từng bên bằng 0; người bệnh đã nộp ròng 0; không còn khoản phải thu trong nhánh này; tra được người lập/duyệt, lý do, thời điểm và chuỗi chỉ định–thu–đảo–hoàn. Chỉ người có quyền mới thấy dữ liệu tương ứng |

Ba điểm quyết định thiết kế:

1. **Khóa theo dòng chỉ định:** Mốc 08:15 và bản chụp V2 giải thích được giá dù thu hoặc hủy vào ngày khác; không dùng một phiên bản chung của lượt khám để ghi đè các dòng bổ sung.
2. **Tách nghĩa vụ khỏi tiền đã nhận:** Đảo 230.000 là đảo phần phí các bên chịu, còn hoàn 60.000 là trả tiền thực nhận của người bệnh. Tách hai luồng giúp tránh hoàn cả khoản bảo hiểm/tài trợ chưa thanh toán.
3. **Giữ chuỗi bằng chứng và phân quyền:** Người quản trị danh mục không được dùng sửa giá để xử lý hoàn; thu ngân chỉ hoàn trong phạm vi được duyệt, người kiểm soát truy dấu được chứng từ mà không mặc nhiên xem toàn bộ kết quả sức khỏe.

**Nhánh ngoại lệ:** Nếu trước khi duyệt hủy, dịch vụ đã chuyển sang đã thực hiện, AC-05 không còn đủ điều kiện: chặn luồng hủy chưa thực hiện và chuyển hồ sơ sang quy trình điều chỉnh được duyệt, không tự sinh hoàn. Nếu phát hiện có thêm khoản thanh toán từ bảo hiểm trong lúc xử lý, phải đối soát lại và hoàn/giảm cho đúng bên theo giao dịch gốc, không tiếp tục dùng giả định “chỉ thu 60.000”. Khi hai yêu cầu hủy/hoàn được gửi lặp, chỉ trả lại kết quả đã xử lý của cùng yêu cầu, không tạo bút toán đảo hoặc hoàn thứ hai.

## Lỗi thường gặp và cách sửa

| Biểu hiện sai | Nguyên nhân / hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chỉ có một cờ “đang dùng” | Không giải thích được giá lịch sử hoặc ngày tương lai | Sai: chỉ bật cờ V2 → Đúng: ghi đã công bố, phạm vi và khoảng hiệu lực V2 bắt đầu 01/07; giữ V1 để tra lịch sử |
| Chọn giá theo ngày mở hóa đơn | Chỉ định cũ có thể bị đổi giá khi thu muộn | Sai: thu ngày 01/07 thì lấy 230.000 → Đúng: chỉ định DV-K01 chốt 30/06 giữ V1 và 200.000, lưu mốc chốt trên dòng |
| Xóa dịch vụ ngừng nhận mới | Mất liên kết chỉ định, kết quả, thu/hoàn cũ | Sai: xóa DV-H01 khỏi hệ thống → Đúng: V2 đánh dấu ngừng nhận mới nhưng vẫn truy cập được chỉ định V1 và chứng từ cũ |
| Sửa lùi ngày không kiểm soát | Lách phiên bản giá hoặc quyền lợi | Sai: mọi nhân viên đổi giờ chốt về 30/06 → Đúng: giữ giờ máy chủ; nếu ngoại tuyến, lưu riêng thời điểm sự kiện có chứng cứ và người duyệt |
| Gắn một phiên bản cho cả lượt khám | Sai khi có chỉ định bổ sung sau mốc đổi giá | Sai: ép toàn lượt về V1 → Đúng: dòng DV-K01 ngày 30/06 dùng 200.000, dòng DV-C01 ngày 01/07 dùng 180.000, tổng 380.000 |
| Giá bảo hiểm lấy bằng giá danh mục | Sai số tiền mỗi bên chịu | Sai: bảo hiểm chịu 230.000 → Đúng: theo QL-HA-07 giả lập, bảo hiểm 140.000, tài trợ 30.000, người bệnh 60.000; lưu căn cứ riêng |
| Chỉ lưu bản ghi mới nhất | Không giải thích được điều chỉnh kết quả hoặc viện phí | Sai: ghi đè kết quả đã trả → Đúng: giữ bản cũ, tạo bản điều chỉnh liên kết trước/sau kèm lý do và phê duyệt; phí vẫn theo chỉ định gốc |
| Mở màn hình bằng giá cũ rồi thu theo giá mới | Người bệnh và nhân viên không được biết thay đổi | Sai: đang thấy 200.000 nhưng hoàn tất 230.000 im lặng → Đúng: dừng lượt xác nhận, báo giá đổi, kiểm tra lại phiên bản ở lần chốt được đồng ý |

Điểm hoàn thành của phân tích không phải chỉ có màn hình “thêm phiên bản”. Quy trình phải chứng minh được rằng một chỉ định mới chọn đúng quy định, một giao dịch cũ giữ được căn cứ ban đầu, và mọi thay đổi về quyền lợi, kết quả hay tiền đều được điều chỉnh bằng nghiệp vụ có thẩm quyền và có thể truy vết.

## Bài thực hành

Dùng đúng bảng giá V1/V2 ở mục 5 và chính sách Hòa An ở mục 3. V2 đã được công bố hợp lệ ngày 28/06/2026. Mọi ngày giờ trong bảng thuộc năm 2026 và múi giờ `Asia/Ho_Chi_Minh`. Mỗi ca A–J là một nhánh **độc lập**, không cộng dồn tiền giữa các ca, kể cả khi cùng nằm trong một bài thực hành. Mọi dịch vụ có số lượng 1, không có thuế/phí bổ sung hay chiết khấu ngoài dữ kiện.

| Ca | Dữ liệu đầu vào | Yêu cầu tự xác định |
|---|---|---|
| A | Xác nhận `DV-K01` lúc 30/06 23:59:59, thu ngày 01/07 | Phiên bản và giá phải thu |
| B | Xác nhận `DV-K01` đúng 01/07 00:00:00 | Phiên bản và giá phải thu |
| C | Hẹn tạo 28/06, giờ hẹn 02/07 09:00; chỉ định `DV-K01` xác nhận 02/07 09:05; không có cam kết giá riêng | Mốc quyết định giá; có được dùng giá ngày đặt lịch không? |
| D | `DV-H01` xác nhận 30/06 và chưa thực hiện; ngày 02/07 có yêu cầu hoàn tất chỉ định cũ và một yêu cầu tạo chỉ định mới khác | Xử lý riêng hai yêu cầu |
| E | `DV-K01` V1 đã thu 200.000 từ người bệnh, chưa thực hiện; hủy được duyệt ngày 02/07 | Số tiền đảo, số tiền hoàn, bằng chứng phải giữ |
| F | `DV-C01` xác nhận 30/06; kết quả đã trả và cần điều chỉnh ngày 03/07 | Phiên bản giá và phiên bản kết quả có thay đổi thế nào? |
| G | Cùng nguồn lực `R-01`, lịch `LH-01` của `BN-010` và `LH-02` của `BN-011` đều từ 02/07 09:00 đến 09:20; đã xác minh hai hồ sơ là cùng người, chưa gộp và chưa có chỉ định | Phát hiện trùng, cách gộp và tác động đến danh mục |
| H | `ORD-0701-001`, giá 230.000, phân bổ như mục 9; chỉ mới thu người bệnh 60.000; chưa thực hiện, hủy đủ điều kiện | Số tiền hoàn thực tế, phần giảm công nợ từng bên |
| I | Một dự thảo V3 cùng phạm vi đề nghị khoảng hiệu lực từ 30/06 đến 05/07, trong khi V1/V2 đã có lịch ở mục 4 | Có được công bố trực tiếp không? |
| J | Nhân viên xem `DV-K01` V1 trước nửa đêm rồi xác nhận lúc 01/07 00:00:02 | Phản hồi giao diện và số tiền khi xác nhận lại |

### Bài 1. Chọn phiên bản ở ranh giới hiệu lực

Dùng hai ca A và B độc lập. Lập bảng cho từng ca gồm thời điểm căn cứ, khoảng hiệu lực thỏa điều kiện, phiên bản, đơn giá và lý do ngày thu có hoặc không làm đổi giá. Viết một tiêu chí kiểm tra đúng thời điểm đầu V2; không dùng cách đặt mốc cuối V1 là 23:59:59.

### Bài 2. Báo giá và màn hình dùng dữ liệu cũ

Dùng hai ca C và J độc lập. Với C, xác định giá chốt và thông báo cần có trên báo giá lúc đặt lịch. Với J, viết phản hồi trước khi hoàn tất chỉ định và ba dữ kiện phải được lưu sau khi nhân viên xác nhận lại. Giả định lần chốt cuối vẫn nằm trong khoảng V2; không có cam kết giá riêng.

### Bài 3. Ngừng nhận mới và kiểm soát công bố

Dùng hai ca D và I độc lập. Lập bảng quyết định cho ba yêu cầu: hoàn tất chỉ định cũ, tạo chỉ định mới và công bố V3 chồng lấn. Mỗi dòng phải có cho phép/chặn, căn cứ và bước xử lý tiếp theo. Nêu kết quả mong đợi nếu hai người cùng công bố hai bản tương lai trùng phạm vi/thời gian, không chỉ kiểm tra riêng từng bản trên màn hình.

### Bài 4. Đảo phí không đồng nghĩa hoàn toàn bộ bằng tiền

Dùng hai ca E và H độc lập. Tính riêng khoản phí bị đảo, số thực hoàn cho người bệnh và phần giảm công nợ của bên khác. Lập danh sách bằng chứng tối thiểu phải lưu; bổ sung một điều kiện cần đọc lại trước khi hoàn và một kiểm tra chống hoàn lặp. Không dùng giá hiện hành để tính lại giao dịch gốc.

### Bài 5. Thiết kế truy vết khi gộp hồ sơ và điều chỉnh kết quả

Dùng hai ca F và G độc lập. Với F, vẽ hoặc liệt kê liên kết chỉ định–phiên bản danh mục–kết quả cũ–kết quả điều chỉnh, nêu giá giữ lại và dữ liệu phê duyệt. Với G, lập quy trình 4–6 bước từ xác minh cùng người đến xử lý hai lịch trùng, chỉ rõ ai có quyền gộp, ánh xạ mã cũ được giữ thế nào và tác động đến việc chốt giá về sau. Viết một tiêu chí nghiệm thu chứng minh gộp hồ sơ không âm thầm xóa lịch hoặc thay giá.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

**Bài 1.**

- **A:** V1, 200.000 đồng. Ngày thu tiền không làm đổi căn cứ của chỉ định đã chốt.
- **B:** V2, 230.000 đồng. Mốc cuối V1 không bao gồm chính thời điểm bắt đầu V2.

Tiêu chí biên: cho trước V1 kết thúc đúng 01/07 00:00:00 và V2 bắt đầu tại đó, khi xác nhận ở chính mốc này thì chỉ chọn V2. Khoảng nửa mở không tạo khoảng trống do phần lẻ giây.

**Bài 2.**

- **C:** Dùng thời điểm xác nhận chỉ định 02/07 09:05, chọn V2, 230.000 đồng. Lịch hẹn không tự khóa giá.
- **J:** Báo giá đã thay đổi và yêu cầu xác nhận lại. Nếu chốt thành công trong khoảng V2, giá là 230.000 đồng; không giữ giá V1 vì màn hình mở trước nửa đêm.

Báo giá lịch hẹn cần ghi “dự kiến”, dịch vụ, thời điểm dự kiến và điều kiện chốt lại. Sau lần xác nhận lại của J, lưu tối thiểu thời điểm chốt cuối, mã phiên bản V2/dòng phiên bản và bản chụp giá 230.000 cùng căn cứ người dùng đã xác nhận giá đổi. Màn hình cũ không phải cam kết giá nên không thể giữ V1 chỉ vì đã mở trước đó.

**Bài 3.**

- **D:** Cho phép xử lý chỉ định cũ theo V1 và quy trình hoàn tất; chặn chỉ định mới vì V2 đã ngừng nhận mới `DV-H01`. Không xóa dịch vụ khỏi lịch sử.
- **I:** Không được công bố trực tiếp vì chồng lấn phạm vi thời gian đang có. Cần trả lại để thiết kế lại lịch hiệu lực và chính sách chuyển tiếp; không xóa V1/V2 đã được sử dụng.

Hai lượt công bố đồng thời không được cùng thành công nếu tạo chồng lấn: phải kiểm tra lại tính duy nhất tại bước chốt công bố. Một yêu cầu được trả về để xử lý xung đột hoặc cả hai bị giữ chờ theo chính sách, nhưng không được để danh mục có hai bản cùng áp dụng. Bản dự thảo phải được sửa lịch chuyển tiếp và phê duyệt lại trước khi công bố.

**Bài 4.**

- **E:** Đảo khoản phí 200.000 và hoàn 200.000 cho người bệnh theo thanh toán gốc. Giữ chỉ định hủy, phê duyệt, bút toán đảo và chứng từ hoàn; không hoàn 230.000.
- **H:** Đảo tổng nghĩa vụ 230.000; hoàn người bệnh 60.000, giảm/rút phần bảo hiểm 140.000 và tài trợ 30.000. Không hoàn các khoản chưa nhận. Các bước phải kiểm tra lại trạng thái thanh toán hiện thời trước khi thực hiện.

Bằng chứng tối thiểu gồm phiên bản/bản chụp dòng gốc, trạng thái chưa thực hiện, lý do và phê duyệt hủy, thanh toán gốc theo bên nộp, bút toán đảo và chứng từ hoàn/giảm liên kết. Đọc lại số thực nhận, số đã hoàn và trạng thái dịch vụ ngay trước khi chốt; cùng mã yêu cầu hoàn phải trả kết quả cũ thay vì tạo chứng từ mới. Nhờ đó đảo nghĩa vụ và trả tiền không bị nhầm hoặc thực hiện hai lần.

**Bài 5.**

- **F:** Giữ V1, 150.000 đồng. Tạo bản kết quả điều chỉnh có liên kết bản trước và lưu vết; không ghi đè bản đã trả hoặc đổi giá tự động.
- **G:** Hai lịch trùng cùng người và nguồn lực. Sau xác minh, gộp hồ sơ có lưu ánh xạ, đưa hai lịch vào luồng xử lý xung đột và chọn lịch giữ/hủy theo quyền. Chưa có chỉ định nên chưa có giá chốt; các chỉ định sau này vẫn phải chọn danh mục theo thời điểm xác nhận riêng.

Chuỗi F là chỉ định → V1/bản chụp 150.000 và chỉ định → bản kết quả cũ → bản điều chỉnh có lý do, người lập/duyệt, thời điểm; bản đã trả vẫn truy vết được theo quyền. Quy trình G có thể gồm: (1) đưa hai hồ sơ vào hàng chờ xác minh, (2) người có quyền duyệt gộp sau khi xác minh, (3) giữ mã chính BN-010 và ánh xạ BN-011, (4) chạy kiểm tra trùng trên danh tính đã hợp nhất, (5) người có quyền giữ/hủy từng lịch và xử lý đặt cọc nếu có, (6) ghi nhật ký và kiểm tra lại liên kết. Tiêu chí nghiệm thu: sau gộp, tra mã cũ vẫn tìm được lịch gốc/trạng thái xử lý; không tự tạo giá chốt khi chưa có chỉ định. Việc nhận diện một người không thay thế quyết định vận hành cho từng lịch.

</details>

Ngoài các ca chức năng, cần thử hai yêu cầu công bố cùng phạm vi chạy đồng thời và một yêu cầu xác nhận được gửi lặp sau mất mạng. Kết quả mong đợi là không tạo khoảng chồng lấn, không tạo chỉ định trùng và truy ra đúng phiên bản giao dịch đã chốt. Đây là kiểm chứng quy trình phần mềm, không phải kiểm chứng chuyên môn y khoa.

## Câu hỏi tự kiểm tra

1. Vì sao phiên bản đã công bố nhưng chưa tới ngày hiệu lực không thể thay thế ngay phiên bản hiện hành?
2. Mã dịch vụ ổn định, phiên bản nghiệp vụ của danh mục và phiên bản kỹ thuật của bản ghi khác nhau ở điểm nào?
3. Vì sao phải lưu cả bản chụp giá lẫn liên kết phiên bản, thay vì chỉ giữ một trong hai?
4. Có được chọn phiên bản có số V lớn nhất khi không tìm thấy bản hợp lệ theo thời điểm không? Điều gì có thể sai?
5. Vì sao gộp hồ sơ hoặc điều chỉnh kết quả không tự tạo quyền sửa giá của chỉ định cũ?
6. Khi tổng phần các bên chịu bằng giá dịch vụ, có thể kết luận dòng phí đã thu đủ chưa?

<details>
<summary>Đáp án gợi ý cho 6 câu tự kiểm tra</summary>

1. Công bố cho biết nội dung đã được ban hành; hiệu lực cho biết lúc nào được áp dụng theo mốc nghiệp vụ đã chọn. V2 công bố 28/06 vẫn không thay V1 cho chỉ định ngày 30/06 vì chưa đến đầu khoảng V2.
2. Mã dịch vụ giữ danh tính nghiệp vụ; phiên bản danh mục chứa bộ giá/điều kiện áp dụng đã được quản lý; phiên bản kỹ thuật ghi một lần thay đổi bản ghi trên hệ thống. Một lần sửa metadata kỹ thuật không mặc nhiên là lần đổi biểu giá, và thứ tự mã không thay điều kiện hiệu lực. Khi dùng FHIR cần phân biệt `version` nghiệp vụ với `meta.versionId` kỹ thuật theo tài liệu HL7 nêu ở cuối bài.
3. Bản chụp cho biết tên, đơn vị, giá thực đã dùng; liên kết phiên bản cho biết nguồn của các giá trị và điều kiện đó. Chỉ giữ giá thì khó giải thích căn cứ; chỉ giữ liên kết nhưng truy vấn nhầm bản hiện hành thì có thể trình bày sai lịch sử.
4. Không. Mã V lớn nhất có thể là bản chưa công bố, tương lai hoặc khác phạm vi. Phải báo lỗi cấu hình khi không có đúng một bản hợp lệ, vì tự chọn “gần nhất” sẽ che khoảng trống/chồng lấn và có thể thu sai.
5. Ba loại thay đổi có đối tượng và thẩm quyền khác nhau: gộp đổi liên kết nhận diện, điều chỉnh kết quả đổi nội dung đầu ra có lưu vết, còn sửa phí cần nghiệp vụ điều chỉnh tài chính được duyệt riêng. Cho phép chúng tự đổi giá sẽ phá bằng chứng của giao dịch ban đầu.
6. Chưa. Tổng phân bổ chỉ chứng minh cân đối nghĩa vụ; muốn biết đã thu đủ phải đối chiếu thanh toán thực của từng bên, hoàn trả và công nợ còn lại. Trong ca H, phân bổ đủ 230.000 nhưng mới thu 60.000.

</details>

## Checklist nghiệm thu

- [ ] Mỗi phiên bản xác định rõ cơ sở, phạm vi, tiền tệ và múi giờ; không chọn nhầm bản của phạm vi khác.
- [ ] Đặc tả ghi rõ mốc chốt giá, nguồn thời gian và quy trình ngoại tuyến; lịch hẹn không tự được coi là cam kết khóa giá.
- [ ] Kiểm tra được chính thời điểm đầu V2, phần lẻ giây trước đó, khoảng trống và khoảng chồng lấn.
- [ ] Công bố đồng thời cùng phạm vi không tạo hai phiên bản cùng áp dụng; đóng V1/mở V2 nhất quán và có nhật ký.
- [ ] Chỉ định giữ mã phiên bản, dòng phiên bản, mốc chốt và bản chụp tên/đơn vị/giá; mở lại sau đổi danh mục không tính lại giá.
- [ ] Màn hình mở trước mốc đổi giá buộc kiểm tra lại và xác nhận giá đổi tại lần chốt cuối; không thu thêm ngầm.
- [ ] Ngừng nhận mới chặn chỉ định mới nhưng vẫn cho xử lý chỉ định cũ hợp lệ; không xóa mã dịch vụ đang được tham chiếu.
- [ ] Tổng phần các bên chịu khớp tổng phí; phiên bản quyền lợi và trạng thái thanh toán được kiểm chứng riêng với phiên bản danh mục.
- [ ] Hủy ca E/H đảo theo giao dịch gốc, hoàn đúng tiền thực nhận cho đúng bên, giảm công nợ riêng và không hoàn lặp.
- [ ] Gộp BN-010/BN-011 giữ ánh xạ mã cũ và đưa LH-01/LH-02 vào luồng xử lý xung đột; không tự xóa lịch hoặc đổi giá.
- [ ] Điều chỉnh kết quả giữ bản trước, lý do, người duyệt và liên kết chỉ định; quyền sửa kết quả không bao gồm quyền sửa danh mục/phân bổ.
- [ ] Ma trận quyền đã được thử bằng ca bị từ chối: người lập không tự duyệt, người xem danh mục không mặc nhiên xem hồ sơ; nhật ký chỉ hiển thị dữ liệu cần thiết.

## Ghi nhớ

Cần chứng minh ba việc: chỉ định mới chọn đúng phiên bản; giao dịch cũ giữ đúng căn cứ; mọi ngoại lệ tài chính, hồ sơ hoặc kết quả có quyết định riêng và lưu vết. Giá, mốc chốt, phân bổ và hoàn trả trong bài chỉ là quy tắc giả lập để phân tích vận hành, không phải quy định giá hay bảo hiểm áp dụng ngoài thực tế.

## Tài liệu tham khảo

Các nguồn HL7 dưới đây là tài liệu chính thức **FHIR R4, phiên bản 4.0.1**, dùng để tham chiếu mô hình thông tin, không bắt buộc cơ sở phải triển khai FHIR. Quy ước khoảng nửa mở, thời điểm chốt giá và các số tiền Hòa An là thiết kế giả lập của bài, không phải quy định được suy ra từ các nguồn này.

1. [HL7 FHIR R4 — ChargeItemDefinition, Detailed Descriptions](https://hl7.org/fhir/R4/chargeitemdefinition-definitions.html): Tra `version`, `status`, `date`, `approvalDate` và `effectivePeriod` để phân biệt phiên bản nghiệp vụ, công bố/phê duyệt và thời gian áp dụng của định nghĩa tính phí.
2. [HL7 FHIR R4 — Resource, Record Versions vs Business Versions vs FHIR Versions](https://hl7.org/fhir/R4/resource.html): Tra mục 2.26.3.7.1 để tránh đồng nhất lần thay đổi bản ghi kỹ thuật với lần thay đổi phiên bản nghiệp vụ của danh mục.
3. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): Tra nguồn gốc tạo/sửa dữ liệu, tác nhân, thời điểm và liên kết tới bản ghi hoặc phiên bản liên quan để thiết kế truy vết công bố và điều chỉnh.
