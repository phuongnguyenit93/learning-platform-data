# Phân biệt địa điểm đăng ký, thực hiện và hạch toán dịch vụ

> **Trọng tâm bài học:** Theo dấu một dòng dịch vụ qua nơi đăng ký, nơi thực hiện và đơn vị hạch toán mà không làm mất nguồn phát sinh hay đếm trùng dịch vụ. **Nguyên tắc cốt lõi:** Mỗi chiều địa điểm phải gắn đúng đối tượng và sự kiện; thay đổi nơi phục vụ không được tự động sửa lịch sử đăng ký, khoản thu hoặc trách nhiệm tài chính.

## Mục tiêu học tập

- Phân biệt địa điểm của từng đối tượng: hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định, lần thực hiện, kết quả và khoản thu.
- Theo dõi một dòng dịch vụ xuyên suốt ba chiều địa điểm mà không đếm thành ba dịch vụ.
- Thiết kế quyền xem và quyền thay đổi từng chiều, đặc biệt sau khi đã thực hiện, thu tiền hoặc phát hành kết quả.
- Tính toán phần viện phí từng bên chịu, khoản đã thu và công nợ còn lại mà không quy toàn bộ công nợ cho người bệnh.
- Kiểm chứng bằng dữ liệu giả lập các tình huống đặt trùng lịch, gộp hồ sơ trùng, hủy dịch vụ đã thu tiền và điều chỉnh kết quả có lưu vết.

## 1. Một dịch vụ đi qua nhiều nơi nhưng vẫn là một dịch vụ

Trong vận hành cơ sở y tế, nơi người bệnh đăng ký không nhất thiết là nơi thực hiện dịch vụ, và cả hai có thể khác đơn vị được phân bổ doanh thu hoặc chi phí. Một lượt khám tại cơ sở A có thể phát sinh chỉ định được thực hiện tại cơ sở B; người bệnh thanh toán tại A nhưng dịch vụ được theo dõi tài chính cho B. Nếu hệ thống chỉ có một trường `co_so_id`, nhân viên phải liên tục sửa trường này để đáp ứng từng bộ phận. Hệ quả là báo cáo tiếp nhận, hàng đợi thực hiện và đối soát viện phí đều có thể sai.

Bài học tập trung vào cách phân tích ba chiều địa điểm trong quy trình nghiệp vụ y tế: đăng ký, thực hiện và hạch toán. Mục tiêu là xác định đúng thông tin cần lưu, trách nhiệm cập nhật, quy tắc chuyển nơi phục vụ và bằng chứng đối soát. Không bàn về chẩn đoán, lựa chọn xét nghiệm hay điều trị; tên dịch vụ và số liệu bên dưới chỉ phục vụ mô phỏng nghiệp vụ.

## 2. Ba chiều địa điểm và những khái niệm không được dùng thay thế

### 2.1. Địa điểm đăng ký dịch vụ

Đây là nơi tiếp nhận và xác nhận yêu cầu đăng ký **một dòng dịch vụ** vào quy trình phục vụ. Nó trả lời: “Dịch vụ này được đăng ký từ đâu, bởi bộ phận nào?” Trong bài này, mã địa điểm đăng ký được lưu tại thời điểm xác nhận đăng ký và không bị đổi chỉ vì người bệnh chuyển sang nơi thực hiện khác.

Phải thống nhất thời điểm nào được coi là đăng ký: tạo yêu cầu nháp, nhân viên xác nhận tiếp nhận hay người bệnh chấp thuận dịch vụ. Các mốc này không mặc nhiên giống nhau. Có thể lưu các sự kiện riêng, nhưng báo cáo “dịch vụ đã đăng ký” phải chỉ rõ mốc đang dùng.

Địa điểm đăng ký dịch vụ cũng không mặc nhiên là:

- Nơi tạo lịch hẹn ban đầu.
- Nơi mở lượt khám.
- Phòng của người ra chỉ định.
- Nơi người bệnh đang có mặt hoặc nơi thu tiền.

Nếu các nơi trên trùng nhau trong một ca thông thường thì chúng vẫn có ý nghĩa nghiệp vụ khác nhau. Ca chuyển cơ sở sẽ làm sự khác biệt lộ rõ.

### 2.2. Địa điểm thực hiện dịch vụ

Đây là nơi dịch vụ thực sự được cung cấp theo xác nhận vận hành. Cần tách:

- **Nơi dự kiến thực hiện:** dùng để tìm lịch, kiểm tra năng lực, hướng dẫn di chuyển và xếp hàng.
- **Nơi thực tế thực hiện:** gắn với lần thực hiện và được xác nhận bởi bộ phận thực hiện.

Đổi nơi dự kiến trước giờ phục vụ không có nghĩa dịch vụ đã được thực hiện ở nơi mới. Tương tự, lịch hẹn đã qua giờ không phải bằng chứng hoàn tất dịch vụ.

Độ chi tiết tùy nhu cầu: cơ sở, khoa, phòng hay điểm phục vụ. Nếu bài toán cần chống đặt trùng phòng thì chỉ lưu mã cơ sở là chưa đủ. Nếu một dòng dịch vụ có nhiều công đoạn ở nhiều nơi, cần mô hình các lần/công đoạn thực hiện riêng; không ghi đè một “nơi thực hiện cuối cùng” rồi làm mất lịch sử.

### 2.3. Địa điểm hạch toán dịch vụ

Trong bài này, “địa điểm hạch toán” là mã đơn vị chịu trách nhiệm theo dõi tài chính của dịch vụ theo chính sách đã được cơ sở phê duyệt. Đây là một chiều quản trị có thể ánh xạ tới đơn vị doanh thu, trung tâm chi phí hoặc cấu trúc kế toán của tổ chức, không nhất thiết là một phòng vật lý.

Phải hỏi rõ “hạch toán” đang nói đến gì:

| Nội dung cần theo dõi | Câu hỏi nghiệp vụ | Có thể khác nơi thực hiện không? |
|---|---|---|
| Phân bổ doanh thu quản trị | Đơn vị nào được ghi nhận phần doanh thu của dịch vụ? | Có, theo chính sách được duyệt |
| Theo dõi chi phí thực hiện | Bộ phận nào chịu chi phí sử dụng nhân lực, vật tư, thiết bị? | Có thể có nhiều bộ phận/công đoạn |
| Ghi nhận trên sổ kế toán | Giao dịch thuộc pháp nhân, kỳ và tài khoản nào? | Cần mô hình tài chính riêng, không suy từ mã phòng |
| Theo dõi tiền thu | Quầy hoặc kênh nào nhận tiền, ai quản lý giao dịch thu? | Thường có thể khác cả nơi đăng ký lẫn thực hiện |

Một trường duy nhất tên “cơ sở hạch toán” sẽ thiếu rõ ràng nếu người dùng muốn vừa biết doanh thu của đơn vị sở hữu dịch vụ, vừa biết chi phí của nơi thực hiện. Khi cần cả hai, phải đặt tên hai chiều riêng và có quy tắc phân bổ. Bài học không quy định bút toán pháp định, thuế hay chế độ kế toán cụ thể; các ví dụ là sổ theo dõi nghiệp vụ để kiểm chứng hệ thống.

### 2.4. Địa điểm vật lý, đơn vị tổ chức, pháp nhân và kênh

Bốn khái niệm sau không nên dùng chung một danh mục không phân loại:

- **Địa điểm vật lý:** cơ sở, tầng, phòng, quầy, điểm lấy mẫu hoặc điểm cấp phát.
- **Đơn vị tổ chức:** khoa, bộ phận, đơn vị quản trị; một đơn vị có thể hoạt động tại nhiều địa điểm.
- **Pháp nhân:** chủ thể cung cấp dịch vụ, thu tiền hoặc phát hành chứng từ theo mô hình đã được xác nhận.
- **Kênh:** trực tiếp, tổng đài, ứng dụng, website hoặc nguồn giới thiệu.

“Website” là kênh đăng ký, không phải một phòng khám vật lý. Nếu đăng ký trực tuyến chưa được phân công về cơ sở nào, có thể lưu kênh và bộ phận tiếp nhận trực tuyến, để địa điểm vật lý trống có kiểm soát. Không tự gán cơ sở A chỉ để vượt qua trường bắt buộc. Nếu hệ thống dùng “điểm đăng ký trực tuyến” dạng logic, phải đánh dấu rõ loại điểm này để không đưa vào thống kê công suất mặt bằng.

## 3. Theo đúng đối tượng nghiệp vụ, không gắn mọi địa điểm lên hồ sơ người bệnh

Một người bệnh có thể đến nhiều cơ sở, có nhiều lịch hẹn và nhiều lượt khám. Ghi “cơ sở của người bệnh” trên hồ sơ không đủ để xác định nơi của từng dịch vụ.

| Đối tượng | Vai trò | Địa điểm liên quan | Điều không được suy ra |
|---|---|---|---|
| Hồ sơ người bệnh | Nhận diện người và liên kết lịch sử | Có thể lưu nơi tạo hồ sơ như nguồn phát sinh | Nơi tạo hồ sơ không sở hữu mọi lượt khám về sau |
| Lịch hẹn | Giữ chỗ theo thời gian, tài nguyên và trạng thái | Kênh/nơi đặt; nơi dự kiến phục vụ; phòng/tài nguyên được giữ | Có lịch hẹn không đồng nghĩa có lượt khám hoặc đã thực hiện |
| Lượt khám | Một lần tiếp nhận/đợt phục vụ được tổ chức theo quy tắc cơ sở | Nơi tiếp nhận, đơn vị phụ trách lượt | Mọi dịch vụ trong lượt không buộc thực hiện cùng nơi |
| Chỉ định/yêu cầu dịch vụ | Yêu cầu cung cấp dịch vụ trong phạm vi được phép | Đơn vị ra chỉ định; nơi đăng ký từng dòng | Nơi ra chỉ định không luôn là nơi đăng ký hoặc thực hiện |
| Dòng dịch vụ | Đơn vị theo dõi một dịch vụ cụ thể trong yêu cầu | Đăng ký; dự kiến thực hiện; quy tắc phân bổ tài chính | Không gán một mã chung cho cả nhóm nếu từng dòng đi khác nơi |
| Lần thực hiện | Bằng chứng vận hành dịch vụ đã diễn ra | Nơi thực tế, tài nguyên và thời điểm | Không lấy địa điểm trên lịch hẹn làm bằng chứng duy nhất |
| Kết quả | Tài liệu/dữ liệu đầu ra gắn với dịch vụ và phiên bản | Nơi thực hiện được tham chiếu; đơn vị phát hành nếu khác | Nơi in/trả phiếu không nhất thiết là nơi thực hiện |
| Khoản tính phí, thu, hoàn | Nghĩa vụ thanh toán và sự dịch chuyển tiền | Đơn vị tài chính, quầy/kênh thu hoặc hoàn | Quầy thu tiền không mặc nhiên được phân bổ doanh thu |

Một chỉ định có nhiều dòng dịch vụ, mỗi dòng có thể có đích thực hiện khác nhau. Một kết quả có thể có nhiều phiên bản. Một khoản tính phí có thể được phân chia cho nhiều bên trả. Vì vậy, không nối các bảng rồi cộng tiền trực tiếp mà bỏ qua số lượng bản ghi con; ba bên trả và hai phiên bản kết quả có thể làm một dòng tiền bị nhân thành sáu dòng.

Nếu cấp phát thuốc nằm trong phạm vi hệ thống, nơi lập yêu cầu, kho/quầy cấp phát thực tế và đơn vị tài chính cũng cần tách tương tự. Bài này không mô tả quy tắc dùng thuốc; mục tiêu chỉ là tránh coi nơi chỉ định hoặc nơi thanh toán là bằng chứng đã xuất hàng.

## 4. Sản phẩm mẫu: theo dấu dịch vụ tại cơ sở y tế giả lập An Bình

### 4.1. Phạm vi và danh mục

Toàn bộ mã, ngày và số tiền trong bài là giả lập. An Bình có hai cơ sở thuộc **cùng một pháp nhân `PN-AB`**, sử dụng hồ sơ người bệnh chung. Đây là giả định của tình huống, không phải mô hình bắt buộc cho mọi hệ thống y tế.

| Loại | Mã | Diễn giải |
|---|---|---|
| Cơ sở vật lý | `CS-A` | Cơ sở Đông |
| Cơ sở vật lý | `CS-B` | Cơ sở Tây |
| Điểm đăng ký | `DK-A`, `DK-B` | Quầy đăng ký tương ứng ở A, B |
| Điểm thực hiện | `TH-A101` | Phòng phục vụ tại A |
| Điểm thực hiện | `TH-B201`, `TH-B202` | Hai phòng phục vụ tại B |
| Điểm thu tiền | `TN-A`, `TN-B` | Quầy thu ở A, B |
| Đơn vị tài chính | `HT-A`, `HT-B` | Đơn vị theo dõi doanh thu quản trị của A, B |
| Kênh | `ONLINE`, `TRUC_TIEP` | Nguồn tiếp nhận, không thay mã cơ sở |

Giả định chính sách của An Bình:

1. Dòng dịch vụ được xác nhận đăng ký ở đâu thì lưu nguồn đăng ký ở đó, kể cả sau khi đổi nơi thực hiện.
2. Nơi dự kiến được phân công trước khi xác nhận lịch; nơi thực tế chỉ được xác nhận khi có sự kiện thực hiện hợp lệ.
3. Dịch vụ do đơn vị nào sở hữu theo danh mục và quy tắc đã duyệt thì phân bổ doanh thu quản trị cho đơn vị đó. Không suy từ quầy thu tiền.
4. Khoản thu trước chưa tự động được coi là doanh thu đã ghi nhận. Thời điểm ghi nhận và cách điều chỉnh phải theo chính sách tài chính đã được duyệt.
5. Mỗi giao dịch tính phí, thu, hoàn, phân bổ và điều chỉnh đều tham chiếu về dòng dịch vụ gốc.

### 4.2. Một lượt khám, ba dòng dịch vụ

Ngày mô phỏng: **15/06/2027**. Người bệnh giả lập có hồ sơ `HS-1001`, lịch hẹn `LH-2101`, lượt khám `LK-3101` được tiếp nhận tại A. Yêu cầu `CD-4101` phát sinh trong lượt khám có các dòng:

| Dòng | Nội dung giả lập | Đăng ký | Dự kiến thực hiện | Thực tế thực hiện | Đơn vị doanh thu | Phí sau giảm trừ |
|---|---|---|---|---|---|---:|
| `DVL-01` | Dịch vụ tiếp nhận chuyên môn K | `DK-A` | `TH-A101` | `TH-A101` | `HT-A` | 200.000 đồng |
| `DVL-02` | Dịch vụ kỹ thuật X | `DK-A` | `TH-B201` | `TH-B201` | `HT-B` | 600.000 đồng |
| `DVL-03` | Dịch vụ kỹ thuật Y bổ sung tại B | `DK-B` | `TH-B202` | Chưa thực hiện | `HT-B` dự kiến | 300.000 đồng |

Dòng `DVL-02` được thu phần người bệnh phải trả tại `TN-A`. Điều đó không biến `TN-A` thành nơi thực hiện, không chuyển nguồn đăng ký sang B và không chuyển đơn vị doanh thu từ `HT-B` về `HT-A`.

Dòng `DVL-03` được đăng ký bổ sung tại B dù vẫn liên kết với lượt khám gốc `LK-3101` của A. Nếu hệ thống chỉ sao chép nơi tiếp nhận của lượt khám xuống mọi dòng, nguồn đăng ký của dòng này sẽ bị sai.

### 4.3. Phần viện phí từng bên chịu

Đối với `DVL-02`, tình huống giả định đã kiểm tra và xác nhận phân chia nghĩa vụ thanh toán như sau. Các số này không đại diện cho một mức quyền lợi bảo hiểm thực tế:

| Bên trả | Phần chịu đã xác nhận | Đã thu tại thời điểm đối soát | Còn phải thu |
|---|---:|---:|---:|
| Người bệnh | 120.000 | 120.000 tại `TN-A` | 0 |
| Bảo hiểm giả lập `BH-Z` | 360.000 | 0 | 360.000 |
| Đơn vị bảo lãnh giả lập `BL-Q` | 120.000 | 0 | 120.000 |
| **Tổng** | **600.000** | **120.000** | **480.000** |

Ba điều phải nhìn riêng:

- **Quyền lợi/nghĩa vụ:** Ai chịu bao nhiêu trong phạm vi đã được xác nhận?
- **Dòng tiền/công nợ:** Ai đã trả, còn thiếu bao nhiêu, tiền vào quầy nào?
- **Phân bổ tài chính:** Khoản dịch vụ thuộc đơn vị nào để theo dõi doanh thu và chi phí?

`HT-B` không phải bên trả tiền; `BH-Z` không phải địa điểm hạch toán; `TN-A` không phải chủ sở hữu quyền lợi. Khi quyền lợi mới ở trạng thái dự kiến, phải hiển thị là dự kiến và lưu kết quả xác minh. Không được coi “có thẻ bảo hiểm” là bằng chứng bên bảo hiểm sẽ thanh toán toàn bộ phần dự kiến. Nếu bị từ chối, cần luồng giải quyết và căn cứ phân chia trách nhiệm đã được duyệt, không tự động đẩy mọi khoản sang người bệnh.

### 4.4. Bộ tiêu chí nghiệm thu đầu-cuối cho `DVL-02`

Đầu vào là hồ sơ `HS-1001`, lịch hẹn `LH-2101`, lượt `LK-3101`, yêu cầu `CD-4101` và dòng `DVL-02` trong ngày mô phỏng 15/06/2027. Bảng dưới là sản phẩm đặc tả nghiệp vụ hoàn chỉnh cho một lần đi qua quy trình, từ xác nhận đăng ký đến phát hành đầu ra và đối soát. Nó không yêu cầu công nợ bên thứ ba phải được thu hết mới coi dịch vụ đã thực hiện.

| Mã tiêu chí | Cho trước (Given) | Khi (When) | Thì (Then) |
|---|---|---|---|
| AC-01 | `DVL-02` thuộc `CD-4101`, đăng ký qua `DK-A` | Nhân viên tiếp nhận có quyền xác nhận dòng | Lưu nguồn `DK-A`, liên kết hồ sơ/lượt/yêu cầu, người xác nhận và thời điểm; không sao chép nguồn từ nơi thực hiện |
| AC-02 | Dịch vụ X được phép thực hiện tại `TH-B201`; tài nguyên phù hợp còn chỗ | Điều phối chốt phân công và giữ chỗ | Nơi dự kiến là `TH-B201`; giữ chỗ đúng tài nguyên; chưa có nơi thực tế; nguồn vẫn là `DK-A` |
| AC-03 | Phí 600.000; ba phần chịu đã xác nhận là 120.000/360.000/120.000 | `TN-A` thu thành công 120.000 từ người bệnh | Lưu giao dịch thu liên kết đúng dòng và điểm thu; người bệnh còn nợ 0; `BH-Z` còn 360.000 và `BL-Q` còn 120.000; không đổi `HT-B` thành `HT-A` |
| AC-04 | B nhận đúng người, đúng dòng được giao | Người có quyền tại B xác nhận hoàn tất lần thực hiện | Lưu một lần thực hiện tại `TH-B201`, người xác nhận và thời điểm; không suy hoàn tất từ phiếu thu hoặc giờ hẹn |
| AC-05 | Có lần thực hiện hợp lệ của `DVL-02` | Người được phân quyền phát hành `KQ-5101` phiên bản 1 | Kết quả liên kết lần thực hiện và dòng gốc; việc trả/in phiếu tại A không sửa nơi thực tế tại B; thu ngân không có quyền phát hành |
| AC-06 | Quy tắc của An Bình phân bổ dịch vụ X cho `HT-B` ở mốc đã duyệt | Tài chính áp dụng quy tắc và đối soát | Lưu căn cứ/phiên bản phân bổ; đếm một dòng; phí 600.000 = ba phần chịu; thu ròng 120.000 + còn phải thu 480.000 = 600.000 |
| AC-07 | Phiên bản 1 hiển thị sai tên nơi, nhưng nhật ký thực hiện đúng `TH-B201` | Người có quyền duyệt đính chính hành chính theo ca 9.4 | Phiên bản 2 thay thế bản 1 có lý do và dấu vết; vẫn một dòng, một lần thực hiện, phí 600.000; không thu thêm |

**Đầu ra sau luồng chính AC-01 đến AC-06:** `DVL-02` giữ nguồn `DK-A`, nơi dự kiến và thực tế `TH-B201`, đơn vị tài chính `HT-B`, điểm thu `TN-A`, kết quả `KQ-5101` có phiên bản và công nợ tách đúng bên trả. Mỗi bước kiểm tra được bằng bản ghi liên kết và sự kiện có người chịu trách nhiệm, không chỉ bằng một màn hình tổng hợp. AC-07 là nhánh ngoại lệ độc lập khi phát hiện sai hiển thị; dữ kiện chi tiết và giới hạn sửa sai nằm ở mục 9.4.

### 4.5. Ba lựa chọn thiết kế và cách xử lý biên

1. **Định danh dòng ổn định thay cho một trường cơ sở dùng chung.** `DVL-02` nối dữ liệu đăng ký, thực hiện và tài chính; nhờ vậy A giữ nguồn phát sinh trong khi B được ghi nhận công việc đã làm. Đổi phòng không tạo một dòng mới chỉ để đổi nơi.
2. **Tách dự kiến khỏi thực tế và tách vai trò cập nhật.** Điều phối có thể sửa phân công trước khi thực hiện, nhưng chỉ bộ phận có thẩm quyền xác nhận sự kiện thực tế. Thiết kế này ngăn việc dời lịch hoặc thanh toán vô tình tạo bằng chứng hoàn tất giả.
3. **Tách ba phần chịu khỏi điểm thu và phiên bản kết quả.** Tổng 600.000 được cân bằng theo nghĩa vụ từng bên, không theo số bản kết quả hay nơi thu; vì thế thu ở A không làm mất công nợ bên bảo hiểm/bảo lãnh và không đổi phân bổ của B.

**Biên chốt chỗ:** Nếu `TH-B201` hết chỗ ngay tại AC-02, từ chối xác nhận chỗ mới hoặc đưa vào trạng thái chờ điều phối theo chính sách; chưa tạo nơi thực tế, không sửa nguồn và không báo đã thực hiện. Nếu đổi nơi làm thay giá/quyền lợi, phải xác minh và xác nhận lại phần thay đổi trước khi tiếp tục. Không lấy phần chịu cũ áp cho nơi mới bằng suy đoán. Các ca hủy/hoàn tại mục 9.3 dùng `DVL-03` riêng, không cộng vào đầu ra tài chính của `DVL-02`.

## 5. Mô hình dữ liệu tối thiểu để không mất dấu ba chiều

### 5.1. Các quan hệ chính

```mermaid
flowchart TD
    HS["Hồ sơ người bệnh"] --> LH["Lịch hẹn: tài nguyên, giờ, nơi dự kiến"]
    HS --> LK["Lượt khám: nơi tiếp nhận"]
    LK --> CD["Yêu cầu hoặc chỉ định: đơn vị yêu cầu"]
    CD --> DV["Dòng dịch vụ: nguồn đăng ký, nơi dự kiến"]
    LH -->|"Giữ chỗ phục vụ dòng liên quan"| DV
    DV --> TH["Lần thực hiện: nơi thực tế"]
    TH --> KQ["Kết quả: phiên bản và trạng thái phát hành"]
    DV --> PHI["Khoản tính phí còn hiệu lực"]
    PHI --> BT["Phân chia nghĩa vụ từng bên trả"]
    PHI --> TIEN["Thu hoặc hoàn: điểm giao dịch, chứng từ gốc"]
    DV --> PB["Phân bổ tài chính: đơn vị, quy tắc, phiên bản"]
```

Đây là mô hình logic tham khảo, không yêu cầu mọi hệ thống phải có đúng tên bảng này. Điều bắt buộc là giữ được ý nghĩa và mối liên hệ. Khi một kết quả tổng hợp nhiều dòng dịch vụ, phải có liên kết rõ tới các dòng đó thay vì nhân bản khoản phí cho mỗi dòng trên phiếu.

### 5.2. Trường thông tin nên làm rõ với nghiệp vụ

| Nhóm | Trường tiêu biểu | Quy tắc cần thống nhất |
|---|---|---|
| Nhận diện | `patient_id`, `visit_id`, `request_id`, `service_line_id` | Dùng mã ổn định; không lấy số phòng hoặc tên người bệnh làm khóa |
| Nguồn đăng ký | `registration_location_id`, `registration_channel`, `registered_at`, `registered_by` | Lưu tại sự kiện xác nhận; phân biệt đăng ký trực tuyến với phân công cơ sở |
| Yêu cầu chuyên môn | `ordering_unit_id` | Không dùng thay `registration_location_id` |
| Phân công | `planned_execution_location_id`, `resource_id`, khoảng giờ | Kiểm tra năng lực và lịch còn hiệu lực trước khi xác nhận |
| Thực hiện | `execution_id`, `actual_location_id`, thời điểm, người xác nhận | Không sinh tự động từ việc thanh toán hoặc lịch hẹn hết giờ |
| Tài chính | `accounting_unit_id`, phiên bản quy tắc, căn cứ phân bổ | Có thể dùng bảng phân bổ nếu một dịch vụ chia cho nhiều đơn vị |
| Quyền lợi | Bên trả, số tiền, trạng thái xác minh, căn cứ, thời điểm | Tổng phần chịu khớp khoản tính phí sau giảm trừ; không nhầm dự kiến với đã chấp nhận |
| Thu/hoàn | Mã giao dịch, mã khoản tính phí, điểm thu/hoàn, số tiền, giao dịch gốc | Hoàn gắn khoản thu gốc; không xóa thu để làm số dư về 0 |
| Kết quả | Mã kết quả, `execution_id`, số phiên bản, trạng thái, người phát hành | Bản đính chính tham chiếu bản cũ; không tạo lần thực hiện giả |
| Theo dõi thay đổi | Người thao tác, trước/sau, thời điểm, lý do, người duyệt, mã liên kết sự kiện | Không chỉ lưu `updated_at` cuối cùng |

Không nên gắn tiền thu trực tiếp vào lịch hẹn nếu tiền thực chất trả cho nhiều dòng dịch vụ. Nếu thu một khoản chung cho lượt khám, cần bảng phân bổ khoản thu xuống từng khoản tính phí để xác định phần nào có thể hoàn khi hủy một dịch vụ.

### 5.3. Danh mục có hiệu lực theo thời gian

Danh mục cần phân biệt “được phép đăng ký tại đâu”, “được phép thực hiện tại đâu” và “được phân bổ tài chính cho đơn vị nào”. Một điểm đăng ký được bán/tiếp nhận dịch vụ không có nghĩa điểm đó đủ năng lực thực hiện dịch vụ.

Ví dụ cấu hình giả lập:

| Dịch vụ | Điểm được đăng ký | Điểm được thực hiện | Đơn vị doanh thu theo quy tắc tình huống |
|---|---|---|---|
| K | `DK-A`, `DK-B` | `TH-A101` | `HT-A` |
| X | `DK-A`, `DK-B` | `TH-B201` | `HT-B` |
| Y | `DK-B` | `TH-B202` | `HT-B` |

Cấu hình cần có thời gian hiệu lực và phiên bản. Nếu từ tháng sau dịch vụ X chuyển đơn vị quản trị, báo cáo kỳ cũ không được âm thầm thay theo danh mục hiện tại. Phải lưu quyết định phân bổ đã áp dụng cho giao dịch và quy định rõ khi nào được điều chỉnh hồi tố, ai duyệt và kỳ nào nhận điều chỉnh.

Mã phòng ngừng hoạt động không bị xóa khỏi lịch sử. Đổi tên hiển thị có thể được phép, nhưng không được tái sử dụng mã cũ cho một địa điểm hoàn toàn khác rồi khiến giao dịch cũ mang nghĩa mới.

## 6. Theo dõi vòng đời bằng các trạng thái độc lập

Không nên có một nút “Hoàn tất” làm đồng thời hoàn thành lịch, lượt khám, dịch vụ, kết quả và viện phí. Các trục có thể tiến triển khác nhau:

| Trục | Ví dụ trạng thái | Bằng chứng chính |
|---|---|---|
| Lịch hẹn | Giữ chỗ, xác nhận, dời lịch, hủy, không đến | Đặt/nhả tài nguyên và lịch sử thông báo |
| Lượt khám | Đã tiếp nhận, đang phục vụ, đóng lượt | Sự kiện tiếp nhận và quy tắc đóng lượt |
| Dòng dịch vụ | Đã đăng ký, đã phân công, đang thực hiện, hoàn tất, hủy | Xác nhận của đơn vị thực hiện và lý do chuyển trạng thái |
| Kết quả | Chưa có, bản nháp, đã phát hành, đã đính chính | Người có quyền phát hành, phiên bản và dấu vết |
| Tính phí | Dự kiến, xác nhận, điều chỉnh, đảo/hủy | Quy tắc giá và giao dịch điều chỉnh |
| Thu tiền | Chưa thu, thu một phần, thu đủ, chờ hoàn, đã hoàn | Giao dịch tiền và đối soát |
| Quyền lợi | Chờ xác minh, đã xác nhận, gửi đối soát, chấp nhận, từ chối | Căn cứ quyền lợi và phản hồi bên trả |

Tên trạng thái có thể khác theo hệ thống. Điểm quan trọng là không suy luận sai: “đã thu đủ” không chứng minh đã thực hiện; “đã trả kết quả” không chứng minh các bên đã thanh toán hết; “đã đóng lượt” không cho phép xóa công nợ.

Một luồng đăng ký ở A, thực hiện ở B có thể diễn ra như sau:

1. Quầy `DK-A` xác nhận `DVL-02`, ghi nhận nguồn đăng ký và kiểm tra các ràng buộc tiếp nhận.
2. Bộ phận điều phối chọn `TH-B201`, giữ đúng tài nguyên và xác nhận lịch còn trống.
3. Nhân viên xác minh phần người bệnh, bảo hiểm và bên bảo lãnh chịu; quầy `TN-A` thu phần được yêu cầu theo chính sách tình huống.
4. B tiếp nhận người bệnh vào hàng đợi của dòng dịch vụ; xác nhận đúng người, đúng dòng và nơi phục vụ trước khi bắt đầu.
5. Bộ phận thực hiện tại B ghi sự kiện thực hiện. Kết quả được lập và phát hành theo quyền riêng, không theo quyền của nhân viên thu tiền.
6. Tài chính áp dụng quy tắc phân bổ `HT-B` ở mốc đã được quy định, đồng thời theo dõi khoản đã thu tại A và công nợ còn lại.
7. Khi đối soát, truy được từ khoản tiền tới `DVL-02`, `execution_id`, nguồn đăng ký và căn cứ phân chia bên trả.

Thời điểm đăng ký, giờ hẹn, thời điểm thực hiện, thời điểm phát hành kết quả, ngày thu và kỳ ghi sổ cần lưu riêng. Báo cáo theo ngày nào phải ghi rõ ngày đó. Với hệ thống nhiều múi giờ, thống nhất cách lưu dấu thời gian và múi giờ hiển thị; không dùng ngày thu ở A thay cho ngày thực hiện ở B.

## 7. Quy tắc chuyển nơi và xử lý ngoại lệ

### 7.1. Đổi nơi dự kiến trước khi thực hiện

Giả sử dịch vụ X có thêm một điểm thực hiện hợp lệ trong cấu hình mới. Khi đổi nơi dự kiến, hệ thống cần kiểm tra lại ít nhất:

- Điểm mới có nhận loại dịch vụ và còn hiệu lực tại thời điểm dự kiến không?
- Tài nguyên, thời lượng, điều kiện tiếp nhận và năng lực còn đủ không?
- Nguồn đăng ký và mã dòng dịch vụ có được giữ nguyên không?
- Giá, quyền lợi, đơn vị tài chính hoặc phần người bệnh chịu có thay đổi không? Nếu có, bước xác nhận và điều chỉnh nào được yêu cầu?
- Chỗ cũ đã được nhả đúng lúc, chỗ mới đã được giữ và người bệnh đã nhận hướng dẫn cập nhật chưa?

Chuyển nơi là một giao dịch có kết quả rõ ràng: thành công toàn bộ hoặc còn ở trạng thái chờ xử lý với trách nhiệm cụ thể. Không báo “đã chuyển” khi mới nhả chỗ cũ nhưng chưa giữ được chỗ mới. Trường hợp không thể cập nhật đồng thời giữa hai hệ thống, cần trạng thái trung gian, thời hạn xử lý và cơ chế phục hồi; không tạo hai lịch cùng xác nhận để che việc chưa đồng bộ.

### 7.2. Sau khi đã bắt đầu hoặc hoàn tất

Không cho phép đổi trường nơi thực tế như sửa một ghi chú thông thường. Phải phân biệt:

- **Sửa sai dữ liệu:** lần thực hiện thật ở B nhưng nhân viên ghi nhầm mã A. Cần bằng chứng vận hành, lý do, người có quyền phê duyệt và lịch sử trước/sau. Đánh giá ảnh hưởng tới kết quả, báo cáo và phân bổ tài chính.
- **Chuyển công việc còn lại:** phần chưa thực hiện chuyển sang nơi khác. Phải giữ lần/công đoạn đã thực hiện và tạo phân công phần còn lại, không sửa quá khứ thành “tất cả đã ở nơi mới”.
- **Thực hiện lại:** nếu quy trình có yêu cầu một lần thực hiện mới, đó là sự kiện mới được liên kết theo căn cứ nghiệp vụ; không giả vờ chỉ đổi địa điểm của lần cũ. Việc tính phí lại phải được quyết định riêng, không tự động do đổi nơi.

Nếu một dịch vụ gồm nhiều phần được phép tính phí riêng, cần xác định đơn vị theo dõi và quy tắc phân bổ ngay trong thiết kế. Không áp dụng quy tắc hủy toàn bộ cho một dòng đã hoàn tất một phần mà không kiểm tra mức độ hoàn thành.

### 7.3. Chuyển sang cơ sở thuộc pháp nhân khác

Ví dụ An Bình chỉ mô phỏng chuyển nội bộ cùng pháp nhân. Không mở rộng quy tắc này thành “mọi nơi có cùng thương hiệu đều dùng chung khoản thu”. Với pháp nhân khác, phải làm rõ bên cung cấp, hồ sơ giao dịch, giá, quyền lợi, trách nhiệm thanh toán, chia sẻ thông tin và đối soát giữa các bên trước khi tự động hóa. Đây có thể là một quy trình liên kết/chuyển tiếp khác, không phải sửa một mã cơ sở trên dòng dịch vụ.

### 7.4. Không có nơi thực hiện hợp lệ

Nếu điểm B đóng tạm thời hoặc không có năng lực, hệ thống phải dừng xác nhận thực hiện hoặc đưa vào hàng chờ xử lý theo chính sách. Không tự chuyển trạng thái hoàn tất để giải phóng hàng đợi. Thông tin “chưa có nơi thực hiện”, người chịu trách nhiệm điều phối và các khoản tiền/quyền lợi liên quan phải nhìn thấy được cho đúng vai trò.

## 8. Quyền truy cập theo nhiệm vụ, không theo suy đoán “cùng hệ thống”

Một hồ sơ chung không có nghĩa mọi nhân viên tại A và B đều xem được toàn bộ thông tin. Phân quyền nên xét vai trò, đơn vị, nhiệm vụ đang thực hiện và loại dữ liệu. Địa điểm đăng ký chỉ là một điều kiện, không phải chìa khóa mở mọi kết quả của người bệnh.

| Vai trò | Cần xem để làm việc | Được thay đổi theo phân quyền | Không mặc nhiên được làm |
|---|---|---|---|
| Tiếp nhận A | Thông tin nhận diện tối thiểu; lịch và trạng thái dòng liên quan; hướng dẫn đến B | Xác nhận đăng ký, cập nhật thông tin hành chính được phép | Sửa nơi thực tế đã xác nhận hoặc đọc mọi nội dung kết quả |
| Điều phối B | Hàng đợi, tài nguyên, thời gian và điều kiện tiếp nhận cần thiết | Phân công/dời lịch trong phạm vi được giao | Đổi nguồn đăng ký hoặc tự sửa phân chia viện phí |
| Bộ phận thực hiện B | Dòng được giao, thông tin cần thiết cho thực hiện đúng người/đúng dịch vụ | Xác nhận lần thực hiện; ghi nhận đầu ra theo quyền | Sửa khoản thu hoặc tự hoàn tiền |
| Người phát hành kết quả | Dữ liệu liên quan và lịch sử phiên bản cần thẩm định | Phát hành/đính chính theo thẩm quyền | Xóa phiên bản cũ để che thay đổi |
| Thu ngân | Khoản phải thu, phân chia bên trả đã được duyệt, giao dịch thu liên quan | Thu/đề nghị hoàn theo quy trình | Xác nhận dịch vụ đã thực hiện hoặc sửa nội dung kết quả |
| Bộ phận quyền lợi | Dữ liệu định danh, hợp đồng, dịch vụ và chứng từ cần xác minh | Cập nhật kết quả kiểm tra, đối soát và ngoại lệ được giao | Mở toàn bộ hồ sơ không liên quan chỉ vì có mã bảo hiểm |
| Tài chính | Khoản tính phí, phân bổ, thu/hoàn và bằng chứng cần đối chiếu | Điều chỉnh tài chính theo quyền và cơ chế duyệt | Đổi lịch sử thực hiện để làm khớp báo cáo |
| Quản trị danh mục | Mã đơn vị, quan hệ, thời gian hiệu lực | Tạo phiên bản cấu hình đã được phê duyệt | Sửa mọi giao dịch cũ theo cấu hình mới |
| Kiểm tra nội bộ | Dấu vết và dữ liệu trong phạm vi được giao | Ghi nhận nhận xét/đề nghị xử lý | Can thiệp trực tiếp vào bản ghi gốc không có thẩm quyền |

Quyền xem và quyền sửa phải kiểm soát cả trên màn hình, API, tìm kiếm, xuất báo cáo và tệp tải về. Cần kiểm thử tài khoản ở cơ sở A cố mở trực tiếp mã kết quả của người bệnh khác hoặc dòng không được giao; không chỉ kiểm tra nút trên giao diện đã bị ẩn.

Với gộp hồ sơ, điều chỉnh nơi thực tế sau hoàn tất, hoàn tiền và đính chính kết quả, nên làm rõ yêu cầu phân tách người đề nghị/người duyệt theo mức rủi ro mà cơ sở lựa chọn. Nhật ký cần ghi người thao tác thực, thời gian, hành động, đối tượng, giá trị trước/sau phù hợp, lý do và mã phê duyệt. Tránh sao chép toàn bộ nội dung nhạy cảm vào nhật ký kỹ thuật khi chỉ cần mã bản ghi và tham chiếu phiên bản có kiểm soát.

## 9. Bốn phép kiểm chứng bắt buộc trên dữ liệu giả lập

Các ca dưới đây độc lập về thao tác kiểm thử, không cộng các số tiền giữa các ca thành một hóa đơn. Chúng dùng chung danh mục An Bình để kiểm tra sự nhất quán của ba chiều địa điểm.

### 9.1. Đặt trùng lịch dù đăng ký ở hai nơi khác nhau

**Dữ kiện:** `TH-B201` có một tài nguyên `R-B201-01`, sức chứa một dịch vụ tại một thời điểm. Hai yêu cầu cùng cần toàn bộ tài nguyên trong khoảng 09:00 đến 09:20 ngày 15/06/2027:

| Yêu cầu | Nguồn đăng ký | Nơi dự kiến | Tài nguyên | Khoảng giờ | Trạng thái đầu |
|---|---|---|---|---|---|
| `LH-2201` | `DK-A` | `TH-B201` | `R-B201-01` | 09:00–09:20 | Chờ xác nhận |
| `LH-2202` | `DK-B` | `TH-B201` | `R-B201-01` | 09:00–09:20 | Chờ xác nhận |

**Thao tác:** Hai nhân viên xác nhận gần như đồng thời. Giả định `LH-2201` được giữ chỗ thành công trước.

**Kết quả mong đợi:** Chỉ `LH-2201` được xác nhận; `LH-2202` nhận kết quả hết chỗ hoặc đề nghị chọn giờ khác. Nguồn đăng ký khác nhau không tạo thêm sức chứa cho B. Phép kiểm phải được thực hiện tại bước chốt giữ chỗ chung, không chỉ ở màn hình tìm giờ trống. Gửi lại cùng yêu cầu xác nhận do lỗi mạng không tạo thêm một lượt giữ chỗ.

Khoảng thời gian nên có quy ước biên rõ ràng. Nếu cơ sở dùng khoảng bắt đầu bao gồm, kết thúc không bao gồm và không cần thời gian đệm, 09:20–09:40 có thể tiếp nối 09:00–09:20. Nếu có thời gian đệm, phải đưa đệm vào kiểm tra tài nguyên. Không chặn hai phòng chỉ vì cùng mã cơ sở; cũng không cho phép một người hoặc tài nguyên dùng chung bị giữ ở hai phòng trùng giờ nếu quy tắc yêu cầu độc quyền.

**Dấu vết cần đối chiếu:** mã lịch, mã dòng dịch vụ, nguồn đăng ký, tài nguyên, khoảng giờ, sự kiện giữ/nhả, người thao tác và kết quả xung đột. Kiểm tra sau đó báo cáo đăng ký vẫn thể hiện đúng A/B, không “sửa” nguồn của yêu cầu bị từ chối thành B.

### 9.2. Gộp hồ sơ trùng không làm mất nguồn dịch vụ

**Dữ kiện:** `HS-1001` được tạo tại A, `HS-1099` được tạo tại B. Sau khi đối chiếu theo quy trình nhận diện của cơ sở, người có thẩm quyền xác nhận đây là cùng một người. Tên giống nhau đơn thuần chưa đủ để gộp. Dữ liệu đang có:

- `LK-3101`, `DVL-02` liên kết `HS-1001`; đăng ký tại `DK-A`, thực hiện tại `TH-B201`, đơn vị tài chính `HT-B`.
- `LK-3199`, dòng giả lập `DVL-99` liên kết `HS-1099`; đăng ký tại `DK-B`, chưa thực hiện.

**Thao tác:** Gộp về hồ sơ chuẩn `HS-1001` sau phê duyệt, giữ ánh xạ từ mã cũ và dấu vết quyết định.

**Kết quả mong đợi:** Tra cứu hồ sơ chuẩn thấy các lượt liên quan theo quyền, nhưng mã lượt, dòng, nguồn đăng ký, nơi thực hiện, khoản thu và phiên bản kết quả không bị tạo lại hoặc đổi hàng loạt. `DVL-99` vẫn có nguồn `DK-B`. Các tham chiếu bên ngoài dùng mã cũ vẫn có cơ chế tra về hồ sơ chuẩn, không rơi vào trạng thái “không tìm thấy” vô cớ.

Gộp hồ sơ không đồng nghĩa gộp hai lượt khám, hai dòng dịch vụ hoặc hai khoản thu trông giống nhau. Cần kiểm tra riêng các lịch tương lai sau gộp vì hai mã hồ sơ trước đó có thể đang giữ lịch trùng. Nếu phát hiện xung đột, chuyển cho điều phối xử lý; không tự hủy một lịch hoặc một khoản thanh toán chỉ để hết trùng.

**Dấu vết cần đối chiếu:** hai mã hồ sơ trước gộp, mã chuẩn, bằng chứng/phê duyệt, danh sách tham chiếu được chuyển hoặc ánh xạ, người thực hiện, thời gian và cơ chế xử lý khi gộp nhầm. Không dùng thao tác xóa vật lý hồ sơ cũ làm cơ chế duy nhất.

### 9.3. Hủy dịch vụ đã thu tiền nhưng chưa thực hiện

**Dữ kiện:** `DVL-03` có phí 300.000 đồng; phần người bệnh chịu 180.000, phần bảo hiểm giả lập chịu 120.000. Đã thu người bệnh 180.000 tại `TN-A` bằng giao dịch `THU-7003`; phía bảo hiểm chưa thanh toán. Dịch vụ đăng ký tại `DK-B`, dự kiến `TH-B202`, chưa có lần thực hiện và chưa phát hành kết quả. Đơn vị tài chính dự kiến là `HT-B`. Giả định chính sách ca này cho phép hủy toàn bộ, không giữ phí, hoàn đủ phần người bệnh đã trả.

**Thao tác:** Nhân viên có quyền đề nghị hủy, người có thẩm quyền duyệt. Hệ thống hủy lịch/nhả tài nguyên nếu có, đảo khoản tính phí, hủy phần yêu cầu bảo hiểm chưa thanh toán và tạo giao dịch hoàn gắn `THU-7003`. Giả định thực tế hoàn tiền cũng tại `TN-A`.

**Kết quả mong đợi sau khi hoàn thành toàn bộ:**

| Đại lượng | Trước hủy | Sau xử lý |
|---|---:|---:|
| Khoản tính phí dịch vụ còn hiệu lực | 300.000 | 0 |
| Nghĩa vụ người bệnh còn hiệu lực | 180.000 | 0 |
| Nghĩa vụ bảo hiểm còn hiệu lực | 120.000 | 0 |
| Tiền đã thu người bệnh | 180.000 | Giữ nguyên giao dịch thu gốc 180.000 |
| Tiền đã hoàn người bệnh | 0 | 180.000, có giao dịch hoàn riêng |
| Thu ròng của người bệnh cho dòng này | 180.000 | 0 |
| Số lần thực hiện | 0 | 0 |

Không hoàn 300.000 vì chỉ có 180.000 đã thu của người bệnh. Không xóa khoản thu để tạo cảm giác chưa từng thu tiền. Nếu khoản hoàn chưa thành công ở kênh thanh toán, trạng thái phải là “chờ hoàn” hoặc “hoàn thất bại” phù hợp, không báo “đã hoàn” chỉ vì yêu cầu được duyệt. Thử gửi lại yêu cầu hoàn phải không hoàn lần hai.

Nguồn đăng ký `DK-B` vẫn được giữ cho thống kê phát sinh/hủy; `TH-B202` chỉ là nơi dự kiến và không có nơi thực tế. `HT-B` vẫn xuất hiện trong lịch sử phân bổ/đảo theo quy tắc của ca, nhưng báo cáo doanh thu ròng phải phản ánh dịch vụ đã hủy. Nếu hệ thống đã ghi nhận doanh thu trước đó, phải có điều chỉnh liên kết theo chính sách, không sửa dữ liệu thực hiện để ép tài chính về 0.

### 9.4. Đính chính kết quả mà không đổi lịch sử thực hiện

**Dữ kiện:** `DVL-02` đã thực hiện tại `TH-B201`; nhật ký vận hành xác nhận điều này. Kết quả `KQ-5101`, phiên bản 1 đã phát hành, nhưng trường hành chính “địa điểm thực hiện” trên tệp hiển thị nhầm `TH-A101`. Ca này chỉ kiểm tra lỗi trình bày hành chính, không mô phỏng nội dung chẩn đoán hay điều trị.

**Thao tác:** Người có quyền đề nghị đính chính nêu lý do; người được phân quyền kiểm tra bằng chứng và phát hành phiên bản 2. Phiên bản 2 hiển thị `TH-B201`, có liên kết thay thế phiên bản 1. Bản đã phát hành không bị ghi đè bằng một tệp mới cùng tên mà mất dấu.

**Kết quả mong đợi:**

- `DVL-02` và lần thực hiện gốc không đổi mã; không phát sinh một dịch vụ hoặc khoản thu mới chỉ do phát hành lại.
- Lưu được phiên bản 1, phiên bản 2, nội dung thay đổi, lý do, người đề nghị, người duyệt/phát hành và thời điểm.
- Màn hình xem hiện tại nhận diện rõ bản đang có hiệu lực; bản cũ thể hiện đã được thay thế. Người có quyền tra được lịch sử, không hiểu hai phiên bản là hai kết quả độc lập.
- Có cơ chế thông báo/thu hồi hoặc đánh dấu bản cũ theo chính sách của cơ sở đối với nơi đã nhận kết quả, không tuyên bố có thể thu hồi mọi bản in ngoài hệ thống.
- Phần phí 600.000 và phân chia 120.000/360.000/120.000 không đổi trong ca này vì chỉ sửa lỗi hiển thị, không thay đổi dịch vụ thực tế.

Nếu sai chính là dữ liệu nơi thực tế trong nhật ký, không chỉ sửa tệp kết quả. Phải mở quy trình sửa sai dữ liệu thực hiện, đánh giá ảnh hưởng tài chính và phát hành tài liệu liên quan theo quyền. Hai lỗi có thể có đầu ra giống nhau trên phiếu nhưng là hai quy trình điều chỉnh khác nhau.

## 10. Đối soát và báo cáo: chọn đúng chiều cho đúng câu hỏi

### 10.1. Không đếm cùng một dịch vụ ba lần

Với `DVL-02`, ba báo cáo có thể cùng nhìn thấy một dịch vụ:

| Câu hỏi | Chiều dùng | Giá trị của `DVL-02` |
|---|---|---|
| Đăng ký phát sinh từ đâu? | Nguồn đăng ký | `DK-A` |
| Nơi nào thực sự phục vụ? | Nơi thực tế của lần thực hiện | `TH-B201` |
| Đơn vị nào theo dõi doanh thu? | Phân bổ tài chính | `HT-B` |
| Tiền người bệnh đã thu ở đâu? | Điểm thu của giao dịch | `TN-A`, 120.000 đồng |

Đây là các cách phân tích khác nhau của cùng dòng, không phải bốn dịch vụ. Tổng toàn hệ thống cần đếm theo khóa và định nghĩa chỉ tiêu, không cộng tổng các báo cáo theo chiều khác nhau. Khi dùng số lần thực hiện thay vì số dòng dịch vụ, phải nêu rõ một dòng có thể có nhiều lần/công đoạn.

### 10.2. Định nghĩa mẫu các chỉ tiêu

- **Dịch vụ đăng ký trong kỳ:** số dòng được xác nhận đăng ký trong kỳ, nhóm theo nguồn đăng ký. Nêu rõ có bao gồm dòng đã hủy sau đó không; nên tách số phát sinh và số hủy để tránh che biến động.
- **Dịch vụ đã thực hiện trong kỳ:** số dòng hoặc số lần thực hiện đạt mốc được định nghĩa, nhóm theo nơi thực tế và thời điểm thực hiện. Không thay bằng giờ hẹn.
- **Giá trị dịch vụ theo đơn vị tài chính:** tổng giá trị được phân bổ theo chính sách, kỳ và trạng thái đã quy định. Không tự gọi mọi khoản tính phí là doanh thu đã ghi nhận.
- **Thu ròng tại quầy trong kỳ:** các khoản thu thành công trừ các khoản hoàn thành công theo ngày tiền, không phải tổng phí của các dịch vụ đăng ký ở quầy đó.
- **Công nợ bên trả:** nghĩa vụ được ghi nhận còn hiệu lực trừ các khoản thanh toán/điều chỉnh đã phân bổ, theo từng người bệnh, bảo hiểm hoặc bên bảo lãnh.

Có thể đối chiếu chéo theo ma trận đăng ký × thực hiện hoặc thực hiện × đơn vị tài chính. Các ô trống cần phân biệt “chưa phân công”, “chưa thực hiện”, “không áp dụng” và “lỗi dữ liệu”; không gom tất cả thành một mã “Khác”.

### 10.3. Các phép cân đối nghiệp vụ

Trong phạm vi giả định không có thuế/phụ phí bổ sung và đã áp dụng giảm trừ:

```text
Khoản tính phí còn hiệu lực = Tổng phần chịu còn hiệu lực của các bên trả

Thu ròng đã phân bổ = Thu thành công - Hoàn thành công

Số còn phải thu - Số phải hoàn/chưa phân bổ
  = Khoản tính phí còn hiệu lực - Thu ròng đã phân bổ
```

Số dư dương và âm cần được phân loại đúng, không hiển thị số âm như “người bệnh nợ âm” mà không giải thích. Nếu có tiền đặt trước chưa gắn dịch vụ, phải theo dõi riêng phần chưa phân bổ. Nếu có thuế, phụ phí, làm tròn, nhiều tiền tệ hoặc giữ lại phí hủy, bổ sung thành phần và quy tắc vào phép cân đối trước khi dùng.

Với `DVL-02`, tại thời điểm đã thu 120.000: phí còn hiệu lực 600.000, thu ròng 120.000, còn phải thu 480.000. Cần tách đúng 360.000 của bảo hiểm và 120.000 của bên bảo lãnh, không hiển thị thành khoản người bệnh còn nợ.

Với `DVL-03` sau hủy và hoàn trong ca kiểm chứng: phí còn hiệu lực 0; thu 180.000, hoàn 180.000, thu ròng 0; không còn phải thu hay phải hoàn. Hai phép đối chiếu này dùng riêng từng dòng, không bù tiền giữa hai ca một cách ngầm định.

Khi một dòng chia doanh thu cho nhiều đơn vị, tổng các phần phân bổ phải khớp giá trị cần phân bổ theo chính sách. Khi tổng hợp, lấy đúng phiên bản phân bổ có hiệu lực và xử lý điều chỉnh; không cộng cả phiên bản cũ lẫn mới. Tương tự, tổng tiền không được nhân theo số phiên bản kết quả hoặc số sự kiện nhật ký.

## 11. Những quyết định nghiệp vụ cần chốt trước khi triển khai

Các câu hỏi này dành cho bộ phận vận hành và người có thẩm quyền của cơ sở, không phải quyết định để người phân tích tự đặt thay:

| Quyết định | Điều cần chốt | Bằng chứng đầu ra |
|---|---|---|
| Mốc đăng ký | Khi nào phát sinh một dòng đã đăng ký, có phân biệt nguồn đặt lịch không? | Định nghĩa sự kiện, trường dữ liệu, báo cáo mẫu |
| Phân cấp địa điểm | Cần tới cơ sở, khoa hay phòng? Mã logic và vật lý khác nhau thế nào? | Danh mục, quan hệ, thời gian hiệu lực |
| Phân công thực hiện | Dịch vụ nào được đến nơi nào, tài nguyên nào kiểm tra sức chứa? | Ma trận dịch vụ–địa điểm–tài nguyên |
| Chính sách tài chính | “Hạch toán” là doanh thu, chi phí hay sổ kế toán? Mốc và quy tắc phân bổ nào? | Quy tắc có chủ sở hữu, phiên bản và tình huống ngoại lệ |
| Quyền lợi | Nơi thực hiện thay đổi có làm thay đổi phần bên trả chịu không? | Luồng xác minh lại và cách hiển thị dự kiến/xác nhận |
| Điều chuyển | Chuyển trước/sau khi bắt đầu; thay giá; giữ hay nhả lịch thế nào? | Trạng thái, phê duyệt, hướng dẫn cập nhật |
| Hủy và hoàn | Ai quyết định phần được hoàn, hoàn từ nguồn nào và khi nào coi là thành công? | Giao dịch gốc, quy tắc chống hoàn trùng, đối soát |
| Sửa dữ liệu thực tế | Sau hoàn tất/khóa kỳ còn sửa được gì, ai duyệt? | Quy trình điều chỉnh và đánh giá ảnh hưởng |
| Kết quả | Ai phát hành/đính chính, thông báo bản thay thế tới đâu? | Vòng đời phiên bản và quyền truy cập |
| Báo cáo | Mỗi chỉ tiêu dùng ngày nào, khóa đếm nào và trạng thái nào? | Ví dụ đối chiếu về từng dòng dịch vụ |

Nếu chưa có chính sách, ghi rõ phần chưa quyết định và ảnh hưởng. Không dùng giá trị mặc định “bằng cơ sở đăng ký” để biến một câu hỏi chưa được trả lời thành quy tắc chính thức.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Dùng `co_so_id` cho đăng ký, thực hiện và hạch toán; chuyển đến B thì ghi đè A | Nhầm các chiều độc lập; báo cáo nguồn phát sinh thay đổi và mất trách nhiệm từng bên | Sai: đổi mọi chiều thành B. Đúng: giữ `registration_location_id=DK-A`, dự kiến/thực tế theo sự kiện tại B, phân bổ `HT-B` theo quy tắc |
| Lấy nơi trên lịch hẹn làm nơi thực tế ngay khi đã thu tiền | Nhầm giữ chỗ và dòng tiền với bằng chứng phục vụ; dịch vụ chưa làm vẫn tăng công suất thực tế | Để nơi thực tế chưa có cho đến khi bộ phận có quyền xác nhận lần thực hiện; kiểm thử “đã thu, chưa thực hiện” phải không có bản ghi hoàn tất |
| Chặn lịch theo quầy đăng ký thay vì tài nguyên thực hiện | Mỗi cơ sở có một kiểm tra riêng nên A và B đều giữ được cùng phòng/thiết bị | Kiểm tra sức chứa tại bước chốt chỗ dùng chung, theo tài nguyên, khoảng giờ, trạng thái và thời gian đệm; gửi lặp không tạo chỗ thứ hai |
| Tự chuyển mọi công nợ về người bệnh vì thu ngân chỉ thấy một tổng số | Gộp bên trả với đối tượng phục vụ; đòi sai 480.000 của bảo hiểm/bảo lãnh ở `DVL-02` | Hiển thị từng phần chịu, căn cứ xác nhận, số đã thanh toán và số còn phải thu; người bệnh còn 0, `BH-Z` 360.000, `BL-Q` 120.000 |
| Gộp hồ sơ rồi đổi nguồn mọi dịch vụ thành nơi tạo hồ sơ chuẩn | Coi nơi tạo định danh là nơi sở hữu lịch sử; sai nguồn đăng ký và phân bổ cũ | Chỉ chuyển/ánh xạ liên kết nhận diện theo phê duyệt, giữ mã dòng/lượt/giao dịch, địa điểm từng sự kiện và nhật ký; rà riêng lịch tương lai |
| Hủy dịch vụ 300.000 thì hoàn đủ 300.000 và xóa thu 180.000 | Nhầm tổng phí với tiền đã thu của người bệnh; hoàn vượt, mất chứng từ và có thể hoàn lặp | Ca `DVL-03` chỉ hoàn 180.000 theo chính sách giả định; giữ thu gốc, đảo nghĩa vụ còn hiệu lực, tạo hoàn có liên kết và chỉ báo thành công sau xác nhận tiền |
| Nối phiên bản kết quả vào khoản phí rồi cộng mọi dòng | Quan hệ một-nhiều làm một phí 600.000 thành 1.200.000 khi có hai phiên bản; hoặc ghi đè bản cũ để tránh nhân tiền | Tổng hợp tài chính ở khóa khoản phí/dòng theo hiệu lực; đếm thực hiện ở khóa lần thực hiện; giữ phiên bản cũ có đánh dấu thay thế và kiểm soát quyền tra cứu |

## Bài thực hành

Sáu bài dùng dữ liệu giả lập An Bình và độc lập về số liệu đầu ra. Không cộng thu, phí hoặc công nợ giữa các bài. Thứ tự đi từ phân loại thông tin đến kiểm thử ngoại lệ và thiết kế tổng hợp.

### Bài 1. Phân loại đúng chiều địa điểm

**Đầu vào:** `DVL-02` thuộc lượt `LK-3101` tiếp nhận ở A, đăng ký tại `DK-A`, thực hiện ở `TH-B201`, chính sách phân bổ cho `HT-B`, đã thu người bệnh 120.000 tại `TN-A`. B đề xuất đổi nguồn đăng ký về B để tăng chỉ tiêu tiếp nhận.

**Yêu cầu đầu ra:** Lập một dòng đặc tả gồm mã dòng, nguồn đăng ký, nơi thực tế, đơn vị tài chính và điểm thu. Kết luận có chấp nhận đề xuất của B không và viết một tiêu chí kiểm thử việc đổi nơi không đổi nguồn.

### Bài 2. Đối soát phần từng bên chịu

**Đầu vào:** Riêng `DVL-02`, phí sau giảm trừ 600.000 đồng; phần đã xác nhận: người bệnh 120.000, `BH-Z` 360.000, `BL-Q` 120.000. Người bệnh đã trả đủ 120.000; hai bên còn lại chưa trả. Màn hình đang hiển thị “Người bệnh còn nợ 480.000”.

**Yêu cầu đầu ra:** Lập bảng từng bên gồm phần chịu, đã thanh toán, còn phải thu; tính thu ròng và công nợ toàn dòng; viết câu hiển thị thay thế không khiến người bệnh hiểu sai. Giả định không có phụ phí, hoàn hoặc khoản thu chưa phân bổ.

### Bài 3. Kiểm thử trùng lịch xuyên nguồn đăng ký

**Đầu vào:** `LH-2201` từ `DK-A` và `LH-2202` từ `DK-B` cùng giữ toàn bộ `R-B201-01` tại `TH-B201`, 09:00–09:20 ngày 15/06/2027. Sức chứa bằng một; `LH-2201` chốt thành công trước. Không có thời gian đệm; dùng khoảng bắt đầu bao gồm, kết thúc không bao gồm. Hệ thống hiện chỉ kiểm tra “nguồn đăng ký + khoảng giờ”.

**Yêu cầu đầu ra:** Viết ba ca kiểm thử có điều kiện và kết quả mong đợi: xác nhận cạnh tranh, gửi lại xác nhận `LH-2201` do lỗi mạng, và yêu cầu mới cho cùng tài nguyên 09:20–09:40. Nêu khóa/phạm vi kiểm tra cần đổi và dữ liệu lịch sử không được sửa để “hết trùng”.

### Bài 4. Gộp định danh không gộp lịch sử địa điểm

**Đầu vào:** Quy trình nhận diện đã xác nhận `HS-1001` tạo tại A và `HS-1099` tạo tại B là cùng người. `HS-1001` có `LK-3101`/`DVL-02`, nguồn `DK-A`, thực tế `TH-B201`, phân bổ `HT-B`. `HS-1099` có `LK-3199`/`DVL-99`, nguồn `DK-B`, chưa thực hiện. Hồ sơ chuẩn được duyệt là `HS-1001`.

**Yêu cầu đầu ra:** Liệt kê liên kết được cập nhật/ánh xạ, ít nhất bốn dữ liệu bất biến, dấu vết cần lưu và một kiểm tra sau gộp cho lịch còn hoạt động. Đánh giá đề xuất chuyển mọi dịch vụ về nguồn A và cơ chế tra cứu mã hồ sơ cũ.

### Bài 5. Hủy có thu trước và kênh hoàn chưa xác nhận

**Đầu vào:** Riêng `DVL-03`, nguồn `DK-B`, dự kiến `TH-B202`, phân bổ dự kiến `HT-B`; chưa thực hiện/chưa có kết quả. Phí 300.000; người bệnh chịu và đã trả 180.000 tại `TN-A` qua `THU-7003`; bảo hiểm chịu 120.000 nhưng chưa trả. Chính sách giả lập cho phép hủy toàn bộ, không giữ phí. Người duyệt đã chấp thuận hoàn, nhưng kênh tiền chưa báo thành công.

**Yêu cầu đầu ra:** Viết chuỗi sự kiện và bảng hai mốc “đã hủy/chờ hoàn” và “hoàn thành công” gồm phí còn hiệu lực, nghĩa vụ còn hiệu lực, thu gốc, hoàn thành công, thu ròng và số còn phải hoàn. Nêu số tiền hoàn đúng, liên kết chứng từ, cách chống hoàn lặp và ba chiều địa điểm sau hủy. Không xóa giao dịch thu.

### Bài 6. Đính chính và tổng hợp không nhân dịch vụ

**Đầu vào:** `DVL-02` có một lần thực hiện tại `TH-B201`, phí còn hiệu lực 600.000, phần chịu 120.000/360.000/120.000 và đã thu 120.000. `KQ-5101` phiên bản 1 hiển thị nhầm `TH-A101`; nhật ký thực hiện đúng. Phiên bản 2 đã được người có quyền duyệt/phát hành, sửa nơi hiển thị thành `TH-B201`. Báo cáo nối hai phiên bản nên ra hai dịch vụ và phí 1.200.000.

**Yêu cầu đầu ra:** Thiết kế bộ ba quy tắc: quản lý bản thay thế/lịch sử, quyền xem-sửa, khóa tổng hợp tiền và số lần thực hiện. Viết ít nhất ba tiêu chí Given–When–Then bao gồm truy cập bị từ chối cho thu ngân muốn sửa kết quả, đối chiếu bản cũ và tính phí sau đính chính. Nêu số đúng của phí, thu ròng, công nợ và số lần thực hiện.

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>

**Bài 1.** Dòng đúng là `DVL-02 | DK-A | TH-B201 | HT-B | TN-A`. Không chấp nhận đổi nguồn để thay chỉ tiêu vì nguồn đăng ký và nơi phục vụ là hai sự kiện khác nhau. Tiêu chí: Given dòng đã xác nhận nguồn `DK-A`, When điều phối hợp lệ đổi phân công thực hiện, Then nguồn vẫn `DK-A` và có nhật ký phân công trước/sau; không sửa hàng loạt các chiều.

**Bài 2.** Bảng đối soát:

| Bên trả | Phần chịu | Đã thanh toán | Còn phải thu |
|---|---:|---:|---:|
| Người bệnh | 120.000 | 120.000 | 0 |
| `BH-Z` | 360.000 | 0 | 360.000 |
| `BL-Q` | 120.000 | 0 | 120.000 |
| Tổng | 600.000 | 120.000 | 480.000 |

Thu ròng bằng 120.000, còn phải thu toàn dòng 480.000, khớp 600.000. Hiển thị: “Phần người bệnh còn phải trả: 0 đồng. Khoản đang chờ bên bảo hiểm: 360.000 đồng; bên bảo lãnh: 120.000 đồng, theo phần chịu đã xác nhận.” Lý do: người bệnh là đối tượng được phục vụ, không mặc nhiên là bên chịu mọi khoản chưa thu.

**Bài 3.** Kiểm tra chung tài nguyên thực hiện, khoảng chồng lấn, sức chứa, trạng thái giữ chỗ và ràng buộc tài nguyên/người dùng chung, thay cho quầy đăng ký:

| Ca | Kết quả mong đợi và lý do |
|---|---|
| `LH-2202` xác nhận sau `LH-2201` | Bị từ chối/hết chỗ vì cùng chiếm toàn bộ tài nguyên; khác nguồn không tạo sức chứa mới |
| Gửi lại xác nhận `LH-2201` với cùng định danh thao tác | Trả trạng thái lần giữ chỗ đã thành công, không tạo lượt giữ chỗ mới; tránh lặp do lỗi mạng |
| Yêu cầu mới 09:20–09:40 | Có thể chốt nếu các điều kiện khác đều đạt, vì biên kết thúc không bao gồm và đề bài không có đệm |

Giữ `DK-A`/`DK-B` theo nguồn thực tế, mã lịch và nhật ký xung đột. Không sửa nguồn hoặc giả hoàn tất một lịch để né kiểm tra. Cần kiểm tra tại bước chốt chỗ, không chỉ khi tải danh sách giờ trống.

**Bài 4.** Cập nhật hoặc ánh xạ liên kết nhận diện của các lượt về `HS-1001`, giữ cơ chế từ mã `HS-1099` tra ra hồ sơ chuẩn theo quyền. Giữ nguyên mã lượt, mã dòng, nguồn `DK-A`/`DK-B`, nơi thực tế, phân bổ tài chính, các khoản thu và phiên bản kết quả; gộp định danh không chứng minh các sự kiện này trùng nhau. Lưu mã trước/sau, bằng chứng đối chiếu/phê duyệt, người thao tác, thời gian, danh sách tham chiếu và cách xử lý gộp nhầm. Rà các lịch tương lai của cả hai mã để phát hiện trùng; chuyển điều phối xử lý, không tự hủy. Đề xuất chuyển mọi nguồn về A bị bác vì nơi tạo hồ sơ chuẩn không thay lịch sử dịch vụ tại B.

**Bài 5.** Chuỗi phù hợp: đề nghị → duyệt hủy → hủy/nhả lịch và đảo phí/phần chịu → tạo yêu cầu hoàn liên kết `THU-7003` → chờ xác nhận tiền → ghi hoàn thành công → đối soát. Trong đề bài hoàn toàn bộ phần đã thu của người bệnh là **180.000**, không phải 300.000. Không có 120.000 của bảo hiểm đã thu để hoàn cho người bệnh.

| Đại lượng | Đã hủy/chờ hoàn | Hoàn thành công |
|---|---:|---:|
| Phí còn hiệu lực | 0 | 0 |
| Nghĩa vụ còn hiệu lực của người bệnh/bảo hiểm | 0 / 0 | 0 / 0 |
| Thu gốc được giữ | 180.000 | 180.000 |
| Hoàn đã thành công | 0 | 180.000 |
| Thu ròng | 180.000 | 0 |
| Còn phải hoàn người bệnh | 180.000 | 0 |

Mốc chờ hoàn không còn công nợ phải thu; 180.000 là nghĩa vụ phải hoàn, không phải doanh thu ròng được giữ lại. Gửi lại dùng định danh yêu cầu hoàn gốc và kiểm tra số hoàn đã thành công/đang xử lý để không tạo lần hai. Giữ quyết định hủy, điều chỉnh phí/phần bên trả, giao dịch thu, yêu cầu/giao dịch hoàn, phản hồi kênh tiền và trạng thái đối soát. Nguồn vẫn `DK-B`; `TH-B202` chỉ còn trong lịch sử dự kiến, nơi thực tế chưa có; `HT-B` giữ trong lịch sử phân bổ/đảo, không tạo doanh thu còn hiệu lực cho dịch vụ đã hủy.

**Bài 6.** Bản 2 là bản có hiệu lực, bản 1 được lưu và đánh dấu đã thay thế, có lý do/người duyệt/thời điểm/liên kết; không ghi đè để che lịch sử. Người phát hành có quyền mới được đính chính, thu ngân chỉ được xem trạng thái cần cho viện phí chứ không sửa nội dung. Tổng hợp tiền theo khoản tính phí có hiệu lực/dòng, thực hiện theo mã lần thực hiện, không theo phiên bản kết quả. Ví dụ tiêu chí:

- Given thu ngân không có quyền phát hành, When gửi yêu cầu sửa kết quả qua màn hình hoặc API, Then bị từ chối và không thay đổi bản đã phát hành; không chỉ ẩn nút trên giao diện.
- Given bản 2 đã thay bản 1, When người có quyền tra lịch sử, Then thấy hai phiên bản có trạng thái, lý do và liên kết rõ; người dùng hiện tại không nhầm bản cũ là bản đang hiệu lực.
- Given một khoản phí và một lần thực hiện liên kết hai phiên bản, When chạy báo cáo, Then phí vẫn 600.000, thu ròng 120.000, còn phải thu 480.000 và một lần thực hiện; không cộng nhân theo bản kết quả.

Công nợ tách 0 của người bệnh, 360.000 của bảo hiểm, 120.000 của bảo lãnh. Vì đây là sửa lỗi hiển thị hành chính, không đổi dịch vụ thực tế hoặc phần chịu. Nếu nhật ký nơi thực tế cũng sai thì cần quy trình sửa dữ liệu thực hiện riêng, không chỉ sửa tệp.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một “điểm đăng ký trực tuyến” không nên được cộng vào công suất phòng vật lý?
2. Một đơn vị tổ chức có thể vận hành nhiều địa điểm không? Điều đó thay đổi cách lập danh mục như thế nào?
3. Vì sao “đã thu đủ” và “đã phát hành kết quả” vẫn không thay được trạng thái thực hiện của dịch vụ?
4. Nếu chính sách phân bổ đổi từ tháng sau, vì sao báo cáo tháng trước không được tự chạy theo danh mục hiện tại?
5. Chuyển giữa hai cơ sở cùng thương hiệu nhưng khác pháp nhân có nhất thiết chỉ là đổi nơi dự kiến không? Cần chốt gì trước?
6. Phân biệt “chưa phân công”, “chưa thực hiện” và “lỗi thiếu địa điểm thực tế” trong báo cáo. Vì sao không gom thành một mã “Khác”?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Điểm trực tuyến thể hiện kênh/đơn vị tiếp nhận logic, không chứng minh có mặt bằng, phòng hoặc tài nguyên. Cần phân loại loại điểm và chỉ tính công suất theo tài nguyên vật lý phù hợp, nếu không sẽ tạo năng lực phục vụ giả.
2. Có. Tách mã đơn vị khỏi mã địa điểm, lưu quan hệ quản lý/vận hành và hiệu lực thay vì ép một đơn vị bằng một phòng. Nhờ đó cùng đơn vị có thể nhận trách nhiệm ở nhiều nơi mà lịch phòng vẫn được kiểm tra riêng.
3. Thu tiền là sự kiện tài chính; phát hành là sự kiện đầu ra. Trạng thái thực hiện phải có bằng chứng vận hành và người xác nhận theo quyền; dùng trạng thái khác thay thế có thể làm mất ca thu trước hoặc giữ lại sai một ca chưa thực hiện.
4. Giao dịch cũ đã áp dụng quy tắc có hiệu lực tại thời điểm được định nghĩa. Phải giữ phiên bản/căn cứ phân bổ và điều chỉnh có phê duyệt nếu cần hồi tố; tự dùng danh mục mới khiến số liệu kỳ cũ đổi mà không có dấu vết.
5. Không. Cùng thương hiệu không chứng minh cùng chủ thể thu/cung cấp dịch vụ. Cần chốt pháp nhân chịu trách nhiệm, giá, quyền lợi, chứng từ, tiền đã thu, công nợ, chia sẻ dữ liệu và đối soát trước khi quyết định quy trình chuyển tiếp; không mặc nhiên dùng chung khoản thu.
6. “Chưa phân công” là chưa có nơi dự kiến; “chưa thực hiện” có thể đã có nơi dự kiến nhưng chưa có sự kiện thực tế; “lỗi thiếu địa điểm thực tế” là trường hợp đã có sự kiện hoàn tất nhưng thiếu dữ liệu bắt buộc. Phân loại riêng mới giao đúng điều phối hoặc người sửa dữ liệu, thay vì che lỗi trong một nhóm chung.

</details>

## Checklist nghiệm thu

- [ ] Mỗi dòng có mã ổn định, nguồn đăng ký theo sự kiện và liên kết đúng hồ sơ/lượt/yêu cầu; nơi tạo hồ sơ không ghi đè nguồn dòng.
- [ ] Danh mục phân biệt địa điểm vật lý, đơn vị tổ chức, pháp nhân và kênh; mã ngừng hoạt động vẫn tra được lịch sử.
- [ ] Nơi dự kiến và nơi thực tế là hai thông tin tách biệt; ca đã thu nhưng chưa thực hiện không sinh bằng chứng hoàn tất.
- [ ] Ca A/B cùng giữ một tài nguyên chỉ chốt trong sức chứa; kiểm thử đồng thời, gửi lặp, quy ước biên giờ và thời gian đệm đều có kết quả xác định.
- [ ] Chuyển nơi kiểm tra năng lực, chỗ cũ/chỗ mới, giá/quyền lợi và trạng thái trung gian; thất bại không được báo chuyển thành công.
- [ ] Quy tắc phân bổ có chủ sở hữu, phiên bản, mốc hiệu lực; tổng phân bổ khớp giá trị theo chính sách và không lấy điểm thu thay đơn vị doanh thu.
- [ ] Với `DVL-02`, phần chịu cộng đúng 600.000, thu 120.000, công nợ 480.000 tách đúng bên, người bệnh còn 0.
- [ ] Gộp hồ sơ giữ mã cũ/chuẩn, phê duyệt và lịch sử từng dịch vụ; không đổi nguồn, nhân lượt/tiền hoặc tự hủy lịch tương lai.
- [ ] Ca `DVL-03` chỉ hoàn 180.000 theo giả định; giữ thu gốc, điều chỉnh phí/phần chịu, liên kết hoàn; chờ hoàn khác đã hoàn và gửi lặp không hoàn hai lần.
- [ ] Đính chính kết quả giữ hai phiên bản và dấu vết; một dòng/một lần thực hiện không tăng phí hoặc số lượng vì có bản thay thế.
- [ ] Quyền xem/sửa được thử ở màn hình, API, tìm kiếm và xuất dữ liệu; thu ngân không phát hành kết quả, điều phối không sửa thu/hoàn.
- [ ] Báo cáo công bố rõ khóa đếm, ngày/kỳ, trạng thái và phiên bản có hiệu lực; phân biệt chưa phân công/chưa thực hiện/lỗi dữ liệu và truy ngược được tới chứng từ gốc.

## 12. Kết luận

Ba chiều địa điểm không phải ba cách gọi của cùng một trường. Địa điểm đăng ký giữ dấu nguồn phát sinh; nơi thực hiện giữ bằng chứng phục vụ; đơn vị hạch toán giữ trách nhiệm theo dõi tài chính theo chính sách. Điểm thu tiền, nơi ra chỉ định, nơi tiếp nhận lượt khám và nơi phát hành/trả kết quả là các chiều liên quan nhưng không được mặc nhiên dùng thay thế.

Một thiết kế đúng cho phép theo dấu từ hồ sơ người bệnh tới dòng dịch vụ, lần thực hiện, phiên bản kết quả, khoản tính phí và từng giao dịch thu/hoàn. Khi đổi nơi, gộp hồ sơ, hủy dịch vụ hoặc đính chính kết quả, liên kết này vẫn tồn tại; quyền truy cập và lịch sử thay đổi không bị mất. Nhờ vậy, vận hành biết ai đang phục vụ ở đâu, người bệnh biết phần nào mình phải trả, và tài chính đối soát được mà không phải sửa lại lịch sử để làm số liệu khớp nhau.

## Tài liệu tham khảo

Các nguồn dưới đây là đặc tả chính thức **HL7 FHIR R4, phiên bản 4.0.1** để tra cứu ranh giới khái niệm; không yêu cầu hệ thống phải triển khai FHIR hoặc ánh xạ một-một mọi bảng của bài. Quy tắc phân bổ, hoàn tiền và phần bảo hiểm trong An Bình là giả định đào tạo, không phải chính sách pháp định được các nguồn này quy định.

- [HL7 FHIR R4 — Location](https://hl7.org/fhir/R4/location.html): Tra phần Scope and Usage, Boundaries and Relationships, `partOf` và `managingOrganization` để phân biệt nơi vật lý, cấu trúc địa điểm và đơn vị quản lý.
- [HL7 FHIR R4 — Organization](https://hl7.org/fhir/R4/organization.html): Tra mô hình tổ chức và quan hệ phân cấp để tách đơn vị trách nhiệm khỏi nơi phòng/cơ sở thực tế.
- [HL7 FHIR R4 — ServiceRequest](https://hl7.org/fhir/R4/servicerequest.html): Tra yêu cầu dịch vụ và `locationReference` là nơi được yêu cầu; không dùng nơi dự kiến này làm bằng chứng đã thực hiện.
- [HL7 FHIR R4 — ChargeItem](https://hl7.org/fhir/R4/chargeitem.html): Tra `requestingOrganization`, `performingOrganization`, `costCenter` và Boundaries and Relationships; phân biệt bên yêu cầu, bên cung cấp, đơn vị sở hữu doanh thu tiềm năng và giao dịch dòng tiền thực tế.
