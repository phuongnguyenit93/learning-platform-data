# Phòng học, sức chứa và yêu cầu thiết bị

> **Trọng tâm bài học:** Kiểm chứng phòng và thiết bị cho từng buổi của đúng lớp học phần, nhóm người học và chương trình áp dụng cho khóa. **Nguyên tắc cốt lõi:** Chỉ cam kết lịch khi mọi điều kiện bắt buộc về năng lực, cấu hình và khoảng chiếm dụng đều đạt; phòng lớn hơn không tự làm tăng chỉ tiêu lớp hoặc thay đổi yêu cầu đào tạo.

## Mục tiêu học tập

- Phân biệt sức chứa vật lý, năng lực theo hoạt động, chỉ tiêu lớp học phần và hạn mức nhóm thực hành.
- Tính năng lực phục vụ học viên từ số chỗ, tổng người, máy phù hợp và quyền phần mềm sẵn sàng.
- Kiểm chứng từng buổi trong lịch lặp, tính cả chuẩn bị, thu dọn và xung đột người tham gia.
- Đặc tả kết quả giữ phòng và phân bổ thiết bị khi có yêu cầu đồng thời, hết hạn hoặc gửi lại.
- Đánh giá tác động của đổi phòng tới danh sách nhóm, các khóa theo chương trình khác nhau và lịch đã công bố.

## 1. Phạm vi

Một lớp học phần có đủ giảng viên và số người đăng ký vẫn có thể không tổ chức được nếu phòng được giao thiếu máy thực hành, đang bảo trì hoặc chỉ đủ chỗ cho cách bố trí khác. Phân tích nghiệp vụ xếp lịch phải chứng minh được **đúng nhóm người học có thể thực hiện đúng hoạt động đào tạo tại đúng địa điểm và thời gian**.

Trong phạm vi BUSINESS_DOMAIN_EDUCATION, bài này phân tích yêu cầu phòng, thiết bị và dịch vụ đi kèm theo từng buổi học, từ đánh giá phương án đến cam kết tài nguyên và xử lý thay đổi.

Các tên cơ sở, mã và con số trong ví dụ đều là **dữ liệu giả định để học**, không phải quy định chung của các trường. Khi áp dụng thực tế, phải xác định cơ sở đào tạo, cơ sở vật chất liên quan, đơn vị phê duyệt, phiên bản chính sách và thời gian hiệu lực. Bài không thay thế nội dung BA cơ bản của module BUSINESS_ANALYSIS.

## 2. Các đối tượng không được nhập làm một

| Đối tượng | Ý nghĩa trong bài | Ví dụ |
|---|---|---|
| Học phần | Đơn vị kiến thức trong danh mục đào tạo, có thể có nhiều phiên bản đề cương | CSDL201, gồm lý thuyết và thực hành |
| Chương trình áp dụng cho khóa | Xác định học phần, điều kiện và yêu cầu đào tạo của một nhóm tuyển sinh | CT-CNTT-K25-v1 |
| Kỳ học | Phạm vi tổ chức đào tạo có lịch tuần, ngày nghỉ và các đợt học | HK1-2027 |
| Lớp học phần | Một đợt mở cụ thể của học phần trong kỳ | CSDL201-01, chỉ tiêu 36 |
| Nhóm thành phần | Nhóm tham gia một hoạt động trong lớp học phần | TH-A và TH-B, mỗi nhóm 18 người |
| Buổi học | Một lần diễn ra hoạt động có ngày, giờ, nhóm tham gia và nơi học | TH-A ngày 12/10, 08:00–10:00 |
| Lần đăng ký | Hồ sơ của một người học vào một lớp học phần, có trạng thái riêng | Đã xác nhận, chờ chỗ hoặc đã rút |
| Lần thi | Một lần dự đánh giá có danh sách, điều kiện và bố trí riêng | Thi kết thúc lần 1 của CSDL201 |
| Phòng | Không gian có định danh, vị trí, trạng thái và cấu hình | LAB-301, cơ sở Đông |
| Lượt phân bổ tài nguyên | Cam kết dùng một phòng hoặc thiết bị trong một khoảng thời gian | LAB-301 được giữ cho buổi TH-A |

Không gắn một trường “phòng học” duy nhất lên học phần rồi xem đó là lịch. Cùng một học phần có thể có lớp học phần khác nhau; cùng một lớp có buổi lý thuyết, buổi thực hành và buổi bù dùng các phòng khác nhau.

Tương tự, sức chứa phòng không quyết định một sinh viên đã đăng ký hay chưa. Khi phòng đủ 36 chỗ nhưng lớp chỉ được mở 30 chỉ tiêu, hệ thống đăng ký không được tự nhận người thứ 31.

## 3. Sức chứa phải có ngữ nghĩa và phạm vi

### 3.1. Các loại giới hạn

| Loại giới hạn | Câu hỏi cần trả lời | Không được suy diễn |
|---|---|---|
| Giới hạn sử dụng không gian đã được phê duyệt | Có thể có tối đa bao nhiêu người trong cấu hình đang dùng? Có tính giảng viên và trợ giảng không? | Không lấy tổng số ghế làm bằng chứng thay thế |
| Số chỗ học viên sử dụng được | Có bao nhiêu vị trí ngồi, bàn học hoặc vị trí tiếp cận thực sự hoạt động? | Ghế hỏng hoặc vị trí bị chiếm không phải chỗ trống |
| Sức chứa theo hoạt động | Cấu hình này phục vụ bao nhiêu người cho giảng, thực hành, thảo luận hay thi? | Phòng giảng 50 chỗ không mặc nhiên là phòng thi 50 chỗ |
| Năng lực thiết bị | Có bao nhiêu máy, bộ thực hành hoặc chỗ có giấy phép phần mềm đồng thời? | 30 máy được kiểm kê không có nghĩa 30 máy dùng được hôm đó |
| Chỉ tiêu lớp học phần | Cơ sở cho phép nhận bao nhiêu người vào lớp này? | Phòng lớn hơn không tự làm tăng chỉ tiêu |
| Hạn mức nhóm thực hành | Mỗi nhóm có tối đa bao nhiêu người theo phương án đào tạo đã duyệt? | Không tự tăng tỷ lệ người/máy để xếp vừa |
| Số người cần bố trí | Bao nhiêu người thực sự phải tham gia hoạt động này? | Không lấy toàn bộ danh sách học phần cho một nhóm nhỏ |

Mỗi giá trị cần kèm đơn vị, cách tính, cấu hình, thời gian hiệu lực và nguồn xác nhận. Cụm “phòng 40 chỗ” chưa đủ để ra quyết định nếu chưa biết đó là 40 học viên, 40 người bao gồm giảng viên hay chỉ là số ghế được lắp đặt.

### 3.2. Công thức có điều kiện

Với một buổi thực hành mà mỗi sinh viên cần một máy riêng, có thể xác định:

```text
khả_năng_phục_vụ_học_viên =
  min(
    số_chỗ_học_viên_dùng_được,
    giới_hạn_tổng_người - số_nhân_sự_hỗ_trợ_cần_có,
    số_máy_phù_hợp_dùng_được,
    số_quyền_sử_dụng_phần_mềm_đồng_thời_dành_cho_buổi
  )
```

Công thức chỉ áp dụng khi các đại lượng đã được đưa về cùng ngữ nghĩa “số học viên phục vụ được”. Phải kiểm tra riêng tình trạng phòng, loại thiết bị và các yêu cầu bắt buộc khác. Phòng đóng cửa không trở thành hợp lệ chỉ vì phép tính cho kết quả lớn.

Nếu một bộ thiết bị phục vụ hai người theo phương án thực hành đã duyệt thì năng lực thiết bị có thể bằng số bộ dùng được nhân hai. Không dùng phép nhân này cho hoạt động bắt buộc mỗi người một máy. Với thi, đánh giá thực hành hoặc bài làm cá nhân, phải lấy cấu hình được phê duyệt cho hoạt động tương ứng.

### 3.3. Chỗ tiếp cận và cách bố trí

Chỗ đáp ứng nhu cầu tiếp cận thường là một phần của tổng chỗ dùng được, không phải số chỗ cộng thêm. Ví dụ, 30 chỗ bao gồm hai vị trí phù hợp xe lăn thì tổng vẫn là 30.

Mô hình nên mô tả nhu cầu chức năng cần đáp ứng, như lối vào không bậc, bàn phù hợp hoặc thiết bị hỗ trợ, thay vì phổ biến hồ sơ sức khỏe cho người xếp lịch. Chỉ những người có nhiệm vụ hỗ trợ mới cần xem chi tiết nhạy cảm cần thiết.

Một phòng có đủ tổng chỗ nhưng không đáp ứng nhu cầu tiếp cận đã được xác nhận vẫn không phù hợp cho nhóm người học đó.

## 4. Thiết bị: từ “có máy chiếu” tới năng lực được bảo đảm

### 4.1. Phân loại yêu cầu

| Nhóm yêu cầu | Nội dung cần mô tả |
|---|---|
| Thiết bị cố định | Bảng, màn chiếu, máy chiếu, hệ thống âm thanh, bàn thí nghiệm |
| Thiết bị di động | Máy tính xách tay, bộ thực hành, micro, camera có thể điều chuyển |
| Phần mềm và quyền dùng | Phiên bản, số quyền đồng thời, thời hạn, phạm vi cơ sở được cấp |
| Hạ tầng | Mạng, nguồn điện, kết nối trình chiếu, tài khoản môi trường thực hành |
| Cấu hình không gian | Bàn cố định hay di chuyển, khoảng thao tác, bố trí nhóm |
| Dịch vụ hỗ trợ | Kỹ thuật viên, chuẩn bị vật tư, mở phòng ngoài giờ |
| Khả năng tiếp cận | Lối đi, bàn, thiết bị hỗ trợ phù hợp với nhu cầu đã xác nhận |

Cần tách **yêu cầu bắt buộc** khỏi **ưu tiên**. Nếu bài thực hành phụ thuộc phiên bản phần mềm X và mỗi người một quyền dùng, đây là điều kiện chặn. “Ưu tiên phòng cùng tầng với khoa” có thể là tiêu chí chọn giữa các phương án đã hợp lệ.

### 4.2. Thiết bị phải được kiểm tra theo thời gian

Thông tin “có 20 laptop” không đủ. Cần biết:

- Bao nhiêu chiếc hoạt động và phù hợp cấu hình vào ngày học?
- Có chiếc nào đang được giữ hoặc phân bổ cho buổi khác?
- Có thời gian vận chuyển, cài đặt, kiểm tra và thu hồi không?
- Thiết bị ở cơ sở nào; người phụ trách có thể bàn giao đúng giờ không?
- Quyền phần mềm có đủ cho các buổi diễn ra đồng thời không?
- Trạng thái và nguồn xác nhận gần nhất là gì?

Đối với tài nguyên dùng chung, việc phân bổ phải làm giảm số lượng khả dụng trong **toàn bộ khoảng chiếm dụng**, không chỉ trong giờ học. Không cho hai lớp cùng dựa vào một bộ thiết bị di động chưa được giữ riêng.

### 4.3. Không thay thế chỉ dựa vào tên gần giống

Yêu cầu “máy tính có môi trường mô phỏng phiên bản 3” không tự được đáp ứng bằng phòng ghi “phòng máy”. Quan hệ tương đương phải có người có thẩm quyền xác nhận: phần mềm khác có đạt mục tiêu thực hành không, có thay đổi đề bài hoặc cách đánh giá không, có cần hướng dẫn bổ sung không?

Kết quả nên là một trong ba trạng thái:

- Đáp ứng đã xác nhận.
- Không đáp ứng.
- Chưa đủ dữ liệu để xác nhận.

Không chuyển trạng thái “chưa biết” thành “đạt” chỉ để lịch có thể được công bố.

## 5. Khoảng chiếm dụng và lịch lặp

### 5.1. Phân biệt giờ học với thời gian dùng tài nguyên

Giả sử buổi học diễn ra 08:00–10:00, cần 15 phút chuẩn bị và 10 phút thu dọn. Phòng bị chiếm từ 07:45 đến 10:10.

Có thể biểu diễn khoảng chiếm dụng theo dạng nửa mở:

```text
[bắt_đầu_chuẩn_bị, kết_thúc_thu_dọn)
```

Hai khoảng giao nhau khi:

```text
bắt_đầu_A < kết_thúc_B
và
bắt_đầu_B < kết_thúc_A
```

Nhờ cách biểu diễn này, một lượt chiếm dụng kết thúc đúng 10:10 có thể nối tiếp lượt bắt đầu 10:10, nếu chính sách cho phép và các khoảng chuẩn bị, thu dọn đã được tính đủ. Nếu cần thêm thời gian bàn giao thì phải đưa nó vào dữ liệu, không thêm ngầm trong đầu người xếp lịch.

Thời gian đi lại giữa hai cơ sở của giảng viên và người học là điều kiện khác với thời gian chiếm dụng phòng. Hai phòng đều trống chưa chứng minh người tham gia có thể tới kịp buổi sau.

### 5.2. Phải kiểm tra từng ngày diễn ra

“Thứ ba tiết 1–3” là mẫu lặp, chưa phải danh sách buổi cuối cùng. Cần mở rộng theo:

- Ngày bắt đầu, ngày kết thúc và lịch tuần thực học của kỳ.
- Tuần chẵn, tuần lẻ hoặc đợt học riêng.
- Ngày nghỉ, buổi bù, buổi chuyển và buổi bị hủy.
- Cửa sổ bảo trì, thời gian đóng cửa và đặt phòng đặc biệt.
- Múi giờ của cơ sở khi có nhiều địa điểm hoặc hình thức trực tuyến.

Một phương án hợp lệ ở tuần đầu nhưng trùng bảo trì ở tuần thứ năm không được công bố như thể tất cả các buổi đã có phòng. Có thể chọn phòng thay thế cho đúng buổi đó nếu phương án hỗn hợp được phê duyệt và được thông báo rõ.

### 5.3. Phạm vi tài nguyên cần rõ ràng

Một phòng chia vách có thể vận hành như một phòng lớn hoặc hai phòng nhỏ. Nếu mở chế độ phòng lớn, cả hai phần nhỏ phải bị chiếm tương ứng. Không cho đặt phòng lớn và một nửa của nó cùng thời gian chỉ vì mã phòng khác nhau.

Phòng chứa thiết bị cố định cũng có thể có ràng buộc với khu vực chung, nguồn điện hoặc hệ thống hỗ trợ. Chỉ mô hình hóa các ràng buộc thực sự ảnh hưởng tới việc tổ chức hoạt động, tránh biến danh mục phòng thành danh sách thuộc tính không ai cập nhật.

## 6. Cách xác định phòng hợp lệ

### 6.1. Điều kiện chặn

Một phòng chỉ được chấp nhận cho một buổi khi đồng thời thỏa mãn:

1. Phòng và cấu hình được phép sử dụng tại thời điểm đó.
2. Đúng loại hoạt động hoặc có tương đương đã được duyệt.
3. Sức chứa đáp ứng số người và giới hạn liên quan.
4. Đủ thiết bị, phần mềm và dịch vụ bắt buộc.
5. Đáp ứng nhu cầu tiếp cận đã xác nhận.
6. Không trùng lượt giữ hoặc phân bổ tài nguyên còn hiệu lực.
7. Toàn bộ thời gian chuẩn bị, học và thu dọn nằm trong cửa sổ sử dụng.
8. Không làm phát sinh xung đột bắt buộc của nhóm học, giảng viên hoặc lịch liên quan.

Không cộng điểm để bù điều kiện chặn: phòng gần hơn hoặc đẹp hơn không bù cho thiếu ba máy bắt buộc.

### 6.2. Xếp ưu tiên sau khi lọc hợp lệ

Trong tập phòng đã hợp lệ, cơ sở có thể ưu tiên:

- Ít di chuyển và giữ ổn định phòng cho chuỗi buổi.
- Không dùng phòng chuyên dụng cho buổi chỉ cần phòng thông thường nếu còn lựa chọn phù hợp.
- Giảm chỗ bỏ trống nhưng vẫn giữ mức dự phòng đã được phê duyệt.
- Giảm công vận chuyển thiết bị hoặc mở phòng ngoài giờ.
- Gần khu học trước và sau của nhóm liên quan.

Thứ tự ưu tiên phải truy được về chính sách của cơ sở. Khi không có phương án hợp lệ, kết quả đúng là “chưa xếp được” kèm lý do và lựa chọn cần phê duyệt, không phải nới ngầm điều kiện bắt buộc.

## 7. Vòng đời giữ phòng và phân bổ thiết bị

Một vòng đời tham khảo:

```mermaid
stateDiagram-v2
    [*] --> DeXuat
    DeXuat --> GiuTam: Kiểm tra và giữ tài nguyên
    GiuTam --> XacNhan: Phê duyệt trước hạn giữ
    GiuTam --> HetHan: Quá hạn
    GiuTam --> Huy: Rút phương án
    XacNhan --> Huy: Hủy có kiểm soát
    XacNhan --> KetThuc: Đã sử dụng
```

Đây là mô hình minh họa, không phải trạng thái bắt buộc cho mọi trường.

### 7.1. Ý nghĩa nghiệp vụ

- **Đề xuất:** chưa cam kết tài nguyên; kết quả tìm kiếm có thể thay đổi.
- **Giữ tạm:** khóa tài nguyên trong thời hạn xác định, có người hoặc nghiệp vụ sở hữu; được tính khi phát hiện trùng.
- **Xác nhận:** tài nguyên đã được cam kết cho lịch được duyệt.
- **Hết hạn hoặc hủy:** giải phóng tài nguyên đúng một lần, có dấu vết.
- **Kết thúc:** lưu lịch sử đã sử dụng, không xóa như thể chưa từng có lịch.

Lịch đã xác nhận nội bộ và lịch đã công bố cho người học có thể là hai trạng thái khác nhau. Không suy ra rằng xác nhận phòng đồng nghĩa sinh viên đã nhận được thông báo.

### 7.2. Tranh phòng và thiết bị dùng chung

Hai cán bộ có thể cùng thấy LAB-301 còn trống. Đến lúc xác nhận, chỉ một yêu cầu được phép sở hữu cùng khoảng chiếm dụng. Bên còn lại nhận kết quả từ chối rõ phòng nào, buổi nào và có thể tìm lại phương án.

Yêu cầu nghiệp vụ cần bao gồm:

- Kiểm tra lại khả dụng tại thời điểm cam kết, không dựa vào ảnh chụp tìm kiếm trước đó.
- Đặt phòng và các thiết bị bắt buộc thành một gói nhất quán.
- Nếu không giữ được một thành phần, không để lại các phần giữ tạm mồ côi.
- Gửi lại cùng một yêu cầu không tạo hai lượt phân bổ.
- Người khác không được gia hạn hoặc giải phóng lượt giữ nếu không có quyền.
- Khi giữ cả chuỗi buổi, phải xác định rõ cam kết toàn bộ hay cho phép từng buổi; không để kết quả một phần bị hiểu là thành công toàn bộ.

Đối với tập thiết bị số lượng, tổng số đã giữ và đã xác nhận tại mọi thời điểm không vượt số lượng dùng được. Đối với phòng dùng độc quyền, không có hai lượt còn hiệu lực giao nhau trên cùng không gian vật lý.

## Sản phẩm mẫu: lớp CSDL201 tại cơ sở Đông

### 8.1. Bộ dữ kiện giả định

Cơ sở đào tạo giả định **Đông Minh** áp dụng cho ví dụ:

| Hồ sơ | Phạm vi và nội dung dùng trong bài |
|---|---|
| CSVC-DM-v3, hiệu lực 01/08/2027 | Cơ sở Đông; buổi thực hành CSDL201 cần mỗi người một máy có cấu hình phần mềm đã duyệt; chuẩn bị 15 phút và thu dọn 10 phút |
| HV-DM-v5, hiệu lực cho HK1-2027 | Chỉ người có lần đăng ký được xác nhận vào lớp và được phân nhóm mới vào danh sách thực hành thường kỳ; người chờ chưa chiếm chỉ tiêu lớp |
| CT-CNTT-K25-v1 | Áp dụng khóa K25; CSDL101 là tiên quyết CSDL201; mỗi người phải hoàn thành thành phần thực hành theo chương trình |
| CT-CNTT-K26-v1 | Áp dụng khóa K26; yêu cầu tiên quyết và mục tiêu thực hành như trên, kèm yêu cầu môi trường mô phỏng phiên bản 3 trong các buổi đang xét |

CSVC, quy định học vụ và chương trình là các hồ sơ khác nhau. Mỗi quyết định phải dùng đúng hồ sơ đang áp dụng; không lấy “phiên bản mới nhất” thay cho chương trình của mọi khóa. Với lớp ghép nhiều khóa, phòng phải đáp ứng yêu cầu của các thành phần thực sự cùng tham gia buổi đó, hoặc phải có phương án tổ chức được duyệt.

Lớp học phần CSDL201-01 thuộc HK1-2027 có:

- Chỉ tiêu đã duyệt 36; hiện có 35 lần đăng ký được xác nhận.
- Một danh sách chờ gồm hai người, chưa tính trong 35.
- Dự kiến chia thực hành thành TH-A và TH-B, mỗi nhóm tối đa 18.
- Buổi TH-A đang xét có 18 sinh viên, gồm K25 và K26; một giảng viên và một trợ giảng.
- Mọi người trong nhóm đã đáp ứng điều kiện học vụ cho buổi đang xét; việc kiểm tra phòng không thay thế kiểm tra đó.
- Nhu cầu tiếp cận được xác nhận: có ít nhất một vị trí phù hợp; vị trí này nằm trong số chỗ học viên.

Các phòng còn có thể xem xét:

| Phòng | Chỗ học viên dùng được | Giới hạn tổng người | Thiết bị và cấu hình | Tình trạng |
|---|---:|---:|---|---|
| LAB-301 | 24 | 26 | 20 máy hoạt động, môi trường phiên bản 3, 18 quyền phần mềm dành riêng cho buổi, có 1 vị trí tiếp cận | Có thể sử dụng |
| LAB-302 | 30 | 32 | 24 máy hoạt động, môi trường phiên bản 2, 24 quyền phần mềm, có 1 vị trí tiếp cận | Có thể sử dụng |
| A-201 | 40 | 42 | Máy chiếu, không có máy học viên | Có thể sử dụng |

Các số về quyền dùng trong bảng đã trừ cam kết của các lớp khác. Nếu chưa trừ, không thể dùng trực tiếp làm năng lực sẵn sàng cho buổi này.

### 8.2. Quyết định về năng lực

Với LAB-301:

```text
năng_lực_học_viên = min(24, 26 - 2, 20, 18) = 18
nhu_cầu_học_viên = 18
tổng_người_thực_tế = 18 + 1 + 1 = 20 <= 26
```

Phòng đáp ứng về năng lực và cấu hình cho buổi đang xét. Còn phải kiểm tra lịch và quyền sử dụng trước khi cam kết.

LAB-302 tuy lớn hơn nhưng chưa hợp lệ cho nhóm có sinh viên K26: môi trường phiên bản 2 chưa đáp ứng yêu cầu phiên bản 3. Không được coi 24 máy là lý do đủ để chọn phòng. Nếu có phương án nâng cấp, chỉ sau khi hoàn thành và được xác nhận đúng thời điểm thì phòng mới có thể được đánh giá lại.

A-201 không đáp ứng yêu cầu một người một máy bằng thiết bị hiện có. Việc mượn laptop chỉ là một phương án mới, cần chứng minh đủ số lượng, phần mềm, điện, mạng và thời gian chuẩn bị, không phải một ngoại lệ tự động.

### 8.3. Quyết định về thời gian

Buổi TH-A được đề xuất 08:00–10:00. Theo CSVC-DM-v3, khoảng chiếm dụng LAB-301 là 07:45–10:10.

Một buổi khác đã được xác nhận tại LAB-301, chiếm phòng 10:00–12:10. Hai khoảng giao nhau 10 phút nên phương án TH-A bị từ chối, dù giờ học của TH-A kết thúc đúng 10:00.

Có thể đề xuất học TH-A 07:45–09:45 để khoảng chiếm dụng kết thúc 09:55. Tuy nhiên, phương án chỉ hợp lệ nếu:

- Phòng được phép mở từ 07:30 để chuẩn bị.
- Giảng viên, trợ giảng và nhóm học không có xung đột.
- Thời gian đi lại và các ràng buộc khác đều đạt.
- Thay đổi giờ được duyệt theo quy trình của Đông Minh.

Nếu không đáp ứng, phải tìm ngày, phòng hoặc cách tổ chức khác. Không bỏ thời gian thu dọn chỉ để lịch “hết trùng”.

### 8.4. Chia nhóm không làm tăng chỉ tiêu lớp

Với 35 người, có thể phân TH-A 18 và TH-B 17. Nếu nhận thêm một người vào chỉ tiêu thứ 36, TH-B thành 18 và cần có lịch thực hành hợp lệ cho người đó.

Hai người U và V cùng tranh suất thứ 36:

1. Cả hai có thể cùng nhìn thấy còn một chỗ.
2. Tại lúc cam kết, hệ thống phải kiểm tra lại chỉ tiêu và điều kiện của từng lần đăng ký.
3. Chỉ một người được xác nhận; người còn lại xử lý theo HV-DM-v5 và quy tắc danh sách chờ cụ thể.
4. Việc có phòng lý thuyết 40 chỗ không cho phép nhận cả hai.
5. Không xếp người còn lại vào nhóm thực hành thứ 19 nếu hạn mức nhóm vẫn là 18.

Dữ kiện trên chưa quy định thứ tự ưu tiên của danh sách chờ. Vì vậy không thể kết luận U hay V được nhận chỉ từ thời điểm họ mở màn hình hoặc từ tên trong ví dụ. Thứ tự và thời hạn phản hồi phải được lấy từ chính sách có phiên bản của cơ sở.

### 8.5. Hồ sơ quyết định đầu-cuối cho buổi TH-A

Đầu ra dưới đây là **hồ sơ nghiệp vụ mẫu**, không phải thao tác đặt phòng thật. Nhánh chấp thuận bổ sung các dữ kiện giả định: LAB-301 mở từ 07:30; khoảng 07:30–09:55 chưa có lượt giữ hay cam kết khác; người học, giảng viên và trợ giảng đi lại kịp và không trùng lịch; cán bộ có thẩm quyền đã duyệt giờ 07:45–09:45. Các điều kiện này phải có bằng chứng khi áp dụng, không được mặc định chỉ vì phòng đủ máy.

| Thành phần hồ sơ THA-PH-01 | Kết quả hoàn chỉnh cho buổi đang xét |
|---|---|
| Nhu cầu | CSDL201-01 / HK1-2027 / TH-A; 18 sinh viên đã được xác nhận và phân nhóm, 1 giảng viên, 1 trợ giảng; 1 vị trí tiếp cận nằm trong tổng chỗ |
| Căn cứ | Đông Minh, cơ sở Đông; CSVC-DM-v3; HV-DM-v5; CT-CNTT-K25-v1 và CT-CNTT-K26-v1 theo từng người |
| Phương án ban đầu | LAB-301, học 08:00–10:00, chiếm dụng [07:45, 10:10); từ chối vì giao lượt đã xác nhận [10:00, 12:10) |
| Phương án thay thế được duyệt | LAB-301, học 07:45–09:45; chiếm dụng [07:30, 09:55); 18 máy phù hợp và 18 quyền phần mềm được bảo đảm cho buổi; năng lực phục vụ 18 học viên |
| Cam kết | Kiểm tra lại tại thời điểm giữ; giữ phòng cùng thiết bị và quyền dùng theo cùng mã yêu cầu THA-PH-01; xác nhận trước hạn giữ; chỉ có một cam kết hiệu lực |
| Công bố | Tạo phiên bản lịch mới cho đúng buổi, thông báo đúng nhóm và nhân sự liên quan; lưu kết quả gửi riêng với kết quả xác nhận phòng |
| Dấu vết | Lưu người duyệt, thời điểm duyệt, phiên bản căn cứ, kết quả từng kiểm tra và lý do bỏ giờ cũ; không đổi chỉ tiêu 36 hoặc danh sách đăng ký |

Trước khi công bố, hồ sơ thực phải điền mốc giữ/hạn giữ, thời điểm kiểm tra, định danh người duyệt và kết quả thông báo từ nghiệp vụ thực tế. Bảng mẫu xác định nội dung đầu ra, không dùng tên trường giả để thay cho bằng chứng duyệt.

Các tiêu chí nghiệm thu cho chính hồ sơ này:

| Mã | Given — Dữ kiện | When — Hành động | Then — Kết quả |
|---|---|---|---|
| THA-01 | LAB-301 đủ năng lực nhưng khoảng 07:45–10:10 giao lượt đã xác nhận | Xin xác nhận giờ 08:00–10:00 | Từ chối vì trùng tài nguyên; không để lại giữ máy hoặc quyền dùng mồ côi |
| THA-02 | Toàn bộ điều kiện bổ sung của giờ mới đã được xác minh và lượt giữ còn hạn | Duyệt và xác nhận THA-PH-01 | Một cam kết cho [07:30, 09:55), đủ gói tài nguyên, không chạm lượt [10:00, 12:10) |
| THA-03 | THA-PH-01 đã xác nhận nhưng phản hồi mạng bị mất | Gửi lại cùng yêu cầu | Trả kết quả cũ; không nhân đôi phòng, máy hoặc quyền phần mềm |
| THA-04 | Chỉ còn 17 quyền phần mềm lúc cam kết hoặc phòng mới bị giữ bởi yêu cầu khác | Xác nhận phương án từng tìm thấy hợp lệ | Không cam kết thiếu tài nguyên; trả lý do và yêu cầu tìm lại phương án, không đẩy một người ra khỏi danh sách đã xác nhận |
| THA-05 | Cam kết đã xong nhưng gửi thông báo thất bại | Xử lý lại tác vụ thông báo | Gửi lại thông tin của cùng phiên bản lịch; không đặt phòng lại |

### 8.6. Vì sao chọn thiết kế này?

1. **Nhu cầu gắn với buổi và nhóm, không chỉ mã học phần:** 18 người thực hành mới là đầu vào năng lực của buổi; 35 người đã đăng ký và chỉ tiêu 36 vẫn được quản lý ở cấp lớp. Cách tách này tránh vừa đếm thiếu người hỗ trợ vừa dùng sức chứa phòng để tăng tuyển vào lớp.
2. **Kiểm tra chặn trước, tối ưu sau:** LAB-302 rộng hơn nhưng thiếu môi trường phiên bản 3 cho K26 nên bị loại trước khi so độ tiện lợi. Căn cứ theo khóa giúp yêu cầu bắt buộc không bị ghi đè bằng cấu hình phổ biến của K25.
3. **Cam kết một gói có kiểm tra lại:** Kết quả tìm kiếm không phải quyền sử dụng phòng. Kiểm tra lại và giữ gói phòng–thiết bị giúp xử lý tranh tài nguyên mà không để lịch có phòng nhưng không có máy hoặc quyền dùng.
4. **Tách cam kết khỏi thông báo:** Thông báo có thể được gửi lại độc lập, trong khi phiên bản lịch chỉ có một kết quả hiệu lực. Cách này hỗ trợ xử lý lỗi mà không gây đổi phòng hoặc gửi hai lịch trái nhau.

## 9. Đổi phòng sau khi công bố: phải kiểm tra tác động

### 9.1. Không giảm chỉ tiêu một cách âm thầm

Giả sử lớp đã đủ 36 người và một phòng thực hành mất bốn quyền phần mềm, năng lực nhóm giảm từ 18 xuống 14. Không được:

- Tự xóa bốn lần đăng ký đã xác nhận.
- Chuyển họ sang danh sách chờ mà không có quyết định xử lý.
- Giữ nguyên lịch rồi để sinh viên tự chia sẻ máy trái với phương án đào tạo.

Các hướng xử lý có thể xem xét gồm cấp thêm quyền phần mềm đúng hạn, đổi phòng, tăng số nhóm hoặc đổi lịch. Mỗi hướng phải được kiểm tra về giảng viên, thiết bị, người học, giờ thực hành và khả năng hoàn thành yêu cầu chương trình. Chỉ tiêu của lớp không phải công cụ che một sự cố tài nguyên.

### 9.2. Quy trình thay thế có kiểm soát

Một thay đổi sau công bố nên đi qua các kết quả nghiệp vụ rõ ràng:

1. Ghi nhận tài nguyên bị ảnh hưởng và khoảng thời gian không sử dụng được.
2. Xác định đúng các buổi, nhóm, lớp học phần và người tham gia bị ảnh hưởng.
3. Tìm, kiểm tra và giữ phương án thay thế.
4. Phê duyệt thay đổi, chuyển cam kết và giải phóng phần cũ theo thứ tự an toàn.
5. Công bố phiên bản lịch mới và theo dõi việc gửi thông báo.
6. Lưu lịch cũ cùng lý do thay đổi để đối soát.

Thông thường nên giữ được phương án mới trước khi bỏ phương án cũ. Nếu phòng cũ phải đóng khẩn cấp thì phải chặn sử dụng ngay; lịch được chuyển sang trạng thái cần bố trí lại, không tiếp tục coi phòng cũ là phương án khả dụng trong lúc tìm phòng mới.

Giữ thành công phòng mới nhưng gửi thông báo thất bại là hai kết quả khác nhau. Cần có cách xử lý lại thông báo mà không tạo thêm lượt đặt phòng hoặc đổi lịch lần nữa.

## 10. Các trường hợp học vụ ảnh hưởng tới số người cần bố trí

Việc tính số người cho một buổi không chỉ là đếm tất cả hồ sơ mang mã học phần.

| Trường hợp | Cách phân tích trong phạm vi xếp phòng |
|---|---|
| Học lại | Phải có lần đăng ký mới phù hợp kỳ và lớp; dùng chương trình áp dụng cùng quyết định chuyển tiếp nếu có, không tự áp đề cương mới nhất |
| Chờ đăng ký | Chưa tính như người đã được xác nhận vào nhóm; vẫn cần kiểm chứng phương án phục vụ chỉ tiêu dự kiến khi mở lớp |
| Đã rút hoặc hủy đăng ký | Không còn trong danh sách tham gia kể từ mốc hiệu lực, nhưng lịch sử trước đó vẫn được giữ |
| Công nhận tín chỉ | Dùng quyết định có hiệu lực để xác định đã hoàn thành học phần hay được miễn thành phần nào; không suy ra miễn thực hành từ một ghi chú chưa được duyệt |
| Phúc khảo | Đơn phúc khảo đang xử lý không tự tạo lần thi mới, không tự hủy đăng ký học lại và không tự giải phóng chỗ |
| Thi lại hoặc đánh giá bổ sung | Lập nhu cầu theo lần thi hoặc hoạt động đánh giá được duyệt; kiểm tra cấu hình thi riêng, không dùng ngay sức chứa lớp học thường kỳ |

Ví dụ, một quyết định công nhận tín chỉ có thể giúp người học đáp ứng tiên quyết CSDL101. Điều đó không tự miễn thực hành CSDL201. Phải đọc đúng phạm vi quyết định và CT áp dụng cho khóa của người học.

Nếu kết quả phúc khảo làm thay đổi điều kiện học lại, bộ phận học vụ cần có quyết định cập nhật lần đăng ký hoặc danh sách đánh giá theo quy định hiệu lực. Người xếp phòng dựa vào danh sách chính thức đã cập nhật, không tự diễn giải kết quả đang chờ.

Các thay đổi phát sinh sau ngày chốt danh sách cần được xử lý theo chính sách của cơ sở. Không coi “chốt” là lý do bỏ qua người đã được bổ sung hợp lệ, cũng không cho thêm người vào phòng vượt năng lực được bảo đảm.

## 11. Dữ liệu cần lưu để giải thích được quyết định

| Nhóm dữ liệu | Thành phần quan trọng |
|---|---|
| Phòng và cấu hình | Mã phòng, cơ sở, không gian liên quan, loại cấu hình, số chỗ dùng được, giới hạn tổng người, nhu cầu tiếp cận đáp ứng được |
| Hiệu lực sử dụng | Trạng thái, ngày hiệu lực, lịch mở cửa, cửa sổ bảo trì, người xác nhận |
| Năng lực thiết bị | Loại, số lượng hoạt động, cấu hình phần mềm, quyền dùng, nơi lưu, thời gian chuẩn bị và thu hồi |
| Nhu cầu buổi | Lớp học phần, nhóm thành phần, ngày giờ, số học viên, số nhân sự hỗ trợ, hoạt động, yêu cầu bắt buộc và ưu tiên |
| Căn cứ đào tạo | Khóa, chương trình áp dụng, phiên bản đề cương hoặc yêu cầu thành phần, quyết định ngoại lệ nếu có |
| Căn cứ chính sách | Cơ sở áp dụng, mã và phiên bản chính sách, thời gian hiệu lực, đơn vị phê duyệt |
| Phân bổ | Tài nguyên, khoảng chiếm dụng, trạng thái, hạn giữ, chủ sở hữu, phiên bản lịch và liên kết yêu cầu gốc |
| Dấu vết quyết định | Ai đề xuất, ai duyệt, thời điểm kiểm tra, lý do từ chối hoặc thay đổi, kết quả thông báo |

Nên giữ **căn cứ đã dùng khi quyết định** cùng liên kết tới hồ sơ nguồn. Nếu danh mục phòng sau này thay đổi từ 20 máy xuống 18, vẫn phải giải thích được tại sao buổi trước đó được duyệt. Đồng thời, trước buổi tương lai cần kiểm tra tác động của thay đổi mới, không viện dẫn ảnh chụp cũ để bỏ qua máy đang hỏng.

Không cần sao chép toàn bộ dữ liệu cá nhân vào lịch phòng. Danh sách chi tiết và nhu cầu hỗ trợ phải được phân quyền; lịch công khai chỉ thể hiện thông tin cần thiết cho người tham gia.

## 12. Quy tắc nghiệp vụ mẫu và cách kiểm chứng

Các mã dưới đây là quy tắc minh họa để cơ sở xây dựng đặc tả của mình, không phải mã chính sách thực.

| Mã | Quy tắc minh họa | Bằng chứng cần kiểm tra |
|---|---|---|
| PH-01 | Chỉ xác nhận buổi khi phòng đủ năng lực cho đúng hoạt động và cấu hình | Số người, năng lực hiệu lực, căn cứ chính sách |
| PH-02 | Mọi thiết bị bắt buộc phải được bảo đảm trong cùng phương án | Phân bổ thiết bị, quyền phần mềm, thời gian sẵn sàng |
| PH-03 | Lượt giữ tạm chưa hết hạn cũng chặn tài nguyên dùng độc quyền | Chủ giữ, hạn giữ, khoảng chiếm dụng |
| PH-04 | Mẫu lặp chỉ được công bố đầy đủ khi mọi buổi đã có phương án hợp lệ | Danh sách buổi cụ thể, ngoại lệ và buổi thay thế |
| PH-05 | Chỉ tiêu lớp và năng lực nhóm là các giới hạn độc lập | Chỉ tiêu duyệt, danh sách đăng ký, danh sách nhóm |
| PH-06 | Đổi phòng không được làm mất lần đăng ký đã xác nhận | So sánh danh sách trước, sau và quyết định xử lý |
| PH-07 | Phòng không đủ yêu cầu bắt buộc không được hợp thức hóa bằng điểm ưu tiên | Kết quả từng điều kiện chặn |
| PH-08 | Cam kết đồng thời không làm phân bổ vượt năng lực | Kết quả cuối sau các yêu cầu tranh tài nguyên |
| PH-09 | Thay đổi yêu cầu đào tạo phải xét đúng chương trình của từng khóa | Khóa, chương trình, quyết định chuyển tiếp |
| PH-10 | Lần thi dùng danh sách và cấu hình thi được duyệt riêng | Mã lần thi, người đủ điều kiện, năng lực thi |

## 13. Tình huống nghiệm thu nên có

| Dữ kiện | Kết quả cần quan sát |
|---|---|
| 18 sinh viên, 20 máy nhưng chỉ 17 quyền phần mềm bắt buộc | Không xác nhận năng lực 18; nêu thiếu một quyền |
| 18 sinh viên và hai nhân sự, giới hạn tổng người là 19 | Không đạt dù có 18 ghế và 18 máy |
| Phòng đủ mọi điều kiện nhưng thiếu vị trí tiếp cận đã xác nhận | Không coi tổng số chỗ là đủ |
| Hai buổi chỉ giao nhau ở thời gian thu dọn | Vẫn phát hiện trùng |
| Phòng trống 9 tuần, bảo trì ở tuần 10 | Chặn công bố toàn bộ chuỗi hoặc yêu cầu phương án riêng cho tuần 10 |
| Hai yêu cầu cùng xác nhận một phòng, cùng khoảng | Tối đa một yêu cầu thành công; bên còn lại nhận kết quả xác định |
| Hai lớp dùng chung 10 bộ thiết bị, lần lượt cần 6 và 5 bộ cùng thời gian | Không cam kết cả hai nhu cầu |
| Lượt giữ đã hết hạn, yêu cầu xác nhận đến muộn | Kiểm tra lại tài nguyên; không phục hồi quyền giữ cũ tự động |
| Gửi lại cùng yêu cầu xác nhận vì mạng gián đoạn | Không tạo lượt phân bổ thứ hai |
| Lớp chỉ tiêu 36, đã nhận 35, hai yêu cầu đăng ký cùng tranh chỗ cuối | Tổng xác nhận không vượt 36; xử lý người còn lại đúng chính sách |
| Phòng lớn hơn nhưng môi trường phần mềm không phù hợp với K26 | Không đánh đổi yêu cầu bắt buộc lấy số chỗ |
| Phòng bị đóng sau công bố, đã có người đăng ký | Đánh dấu ảnh hưởng, bố trí lại; không tự xóa đăng ký |
| Có đơn phúc khảo chưa quyết định | Không tự thay danh sách học hoặc danh sách thi |
| Đổi phòng thành công nhưng thông báo thất bại | Lịch mới chỉ có một phiên bản hiệu lực; thông báo được xử lý lại riêng |

Cần thử cả dữ liệu sát ngưỡng: đúng bằng giới hạn, vượt một người, hết hạn giữ đúng lúc xác nhận và thay đổi tình trạng thiết bị giữa bước tìm kiếm với bước cam kết.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể: Sai → Đúng |
|---|---|---|
| Lấy 24 ghế làm năng lực nhóm có 18 quyền phần mềm | Chỉ kiểm kê vật lý; nhận người học nhưng không đủ điều kiện thực hành | “24 chỗ nên nhận 24 người” → Tính min của các giới hạn cùng đơn vị, kiểm tra cấu hình và chỉ tiêu lớp riêng |
| Chọn LAB-302 vì nhiều máy hơn LAB-301 | Bỏ yêu cầu của CT-CNTT-K26-v1; người học K26 không thực hiện đúng hoạt động bắt buộc | “Phòng máy nào cũng được” → Xác nhận môi trường phiên bản 3 hoặc tương đương được duyệt trước thời điểm học |
| Xem buổi 08:00–10:00 không trùng lượt bắt đầu 10:00 | Không tính chuẩn bị/thu dọn; hai lớp cần cùng phòng trong 10 phút | So giờ học → So [07:45, 10:10) với toàn bộ khoảng chiếm dụng của lượt kia |
| Chỉ kiểm tra tuần đầu rồi công bố cả học kỳ | Mẫu lặp bị nhầm với các buổi thực tế; gặp bảo trì mới phát hiện thiếu phòng | Kiểm tra một thứ ba mẫu → Mở rộng từng ngày học, lập phòng thay thế được duyệt cho ngày ngoại lệ |
| Giữ phòng thành công rồi coi thiết bị dùng chung là có sẵn | Danh mục không phản ánh phân bổ; hai lớp cùng hứa dùng một số máy hoặc quyền dùng | Giữ rời rạc → Cam kết gói đủ tài nguyên, xử lý lại hoặc giải phóng phần giữ nếu một thành phần thất bại |
| Phòng hỏng nên tự chuyển người đã đăng ký sang danh sách chờ | Trộn sự cố tài nguyên với quyết định học vụ; làm mất quyền học đã xác nhận | Xóa đăng ký để khớp phòng → Lưu danh sách, đánh dấu ảnh hưởng và xin phương án bổ sung nguồn lực hoặc bố trí lại |
| Đơn phúc khảo được tiếp nhận thì xóa ngay nhu cầu học lại | Nhầm yêu cầu đang xử lý với quyết định hiệu lực; giảm sai số người và giải phóng chỗ sớm | Dựa vào đơn → Chỉ cập nhật theo quyết định học vụ đã duyệt và lần đăng ký/lần thi tương ứng |

## Bài thực hành

Mỗi bài là một ca độc lập; không cộng dồn tài nguyên hoặc kết quả giữa các bài. Dữ kiện đều giả định tại Đông Minh, không phải quy định học vụ dùng chung.

### Bài 1 — Đánh giá hai phương án phòng

Tiếp tục dùng cơ sở Đông Minh, CSVC-DM-v3 và nhóm TH-A của sản phẩm mẫu. Các dữ kiện bổ sung dưới đây chỉ dùng cho bài tập này:

- Nhóm có 18 sinh viên, một giảng viên và một trợ giảng.
- Buổi cần môi trường phiên bản 3, mỗi sinh viên một máy và một quyền phần mềm.
- Phòng P có 22 chỗ học viên, giới hạn tổng người 24, 19 máy hoạt động và 18 quyền phần mềm dành cho buổi.
- Phòng P có một vị trí tiếp cận phù hợp, nằm trong 22 chỗ.
- Buổi đề xuất 13:00–15:00; chuẩn bị 15 phút, thu dọn 10 phút.
- Một lượt khác đã xác nhận chiếm phòng P từ 15:00 đến 17:10.
- Phòng Q có 24 chỗ học viên, giới hạn tổng người 26, 22 máy và 22 quyền phần mềm, nhưng chỉ có môi trường phiên bản 2.
- Không có xác nhận tương đương hoặc nâng cấp phần mềm cho Q.
- Cả hai phòng mở cửa trong khoảng cần xét; không có phòng thứ ba đã được kiểm chứng.

Hãy trả lời:

1. P có đủ năng lực cho nhóm không?
2. P có thể được xác nhận cho giờ đề xuất không? Nêu khoảng chiếm dụng.
3. Q có phải phương án thay thế hợp lệ không?
4. Cần thu thập hoặc phê duyệt điều gì trước khi đề xuất học sớm hơn hay tách nhóm?
5. Nếu chưa có phương án hợp lệ, trạng thái lịch và thông điệp cho cán bộ xếp lịch nên thể hiện gì?

Đầu ra: bảng kết luận năng lực, thời gian và cấu hình cho P/Q; kèm điều kiện còn thiếu trước khi đổi giờ hoặc tách nhóm và thông điệp trạng thái lịch.

### Bài 2 — Hai lớp tranh thiết bị dùng chung

Tại cơ sở Đông, danh mục tài nguyên TS-DM-v2 của ngày đang xét ghi 10 bộ máy di động hoạt động, mỗi người một bộ; hai phòng R và S đủ chỗ, tổng người, tiếp cận và phần mềm. Lớp R cần 6 bộ cho khoảng chiếm dụng [08:00, 10:15), lớp S cần 5 bộ cho [10:00, 12:15). Lượt giữ của R đã thành công và chưa hết hạn. Hai người xếp lịch S cùng gửi lại **một mã yêu cầu** vì mạng gián đoạn. Chưa có thiết bị bổ sung được xác nhận.

Đầu ra: tính khoảng giao và số bộ còn khả dụng cho S; nêu kết quả giữ gói S và tác động tới R; đặc tả kết quả khi gửi lại cùng mã. Nếu dời S để chiếm dụng từ 10:15, hãy nêu điều kiện phải xác minh trước khi chấp thuận, thay vì kết luận chỉ dựa trên phép tính số bộ.

### Bài 3 — Ngoại lệ trong chuỗi buổi

Theo CSVC-DM-v3, nhóm 18 sinh viên và hai nhân sự cần môi trường phiên bản 3. Bốn buổi thực tế là ngày 05, 12, 19 và 26/10/2027, học 13:00–15:00. Phòng L đáp ứng năng lực, tiếp cận và cấu hình ở cả bốn ngày; được phép mở và không có lịch khác, nhưng bị đóng bảo trì từ 12:00–17:00 ngày 19/10. Phòng M đủ mọi điều kiện và trống cho khoảng chuẩn bị/thu dọn **chỉ ngày 19/10**. Người tham gia đi lại kịp; thẩm quyền chưa duyệt phương án nhiều phòng. Chính sách công bố của ca này yêu cầu mọi buổi trong chuỗi có phương án hợp lệ trước khi công bố đầy đủ.

Đầu ra: lập bảng bốn ngày, giờ học, khoảng chiếm dụng và phòng đề xuất; chỉ rõ quyết định còn chờ. Viết một tiêu chí Given–When–Then cho trường hợp cố công bố toàn bộ chuỗi chỉ với phòng L và một tiêu chí cho phương án thay phòng ngày ngoại lệ.

### Bài 4 — Bố trí lại và bảo toàn quyết định học vụ

Trong ca độc lập này, CSDL201-02 / HK1-2027 đã nhận đủ chỉ tiêu 36 theo HV-DM-v5, chia TH-A 18 và TH-B 18. Một phòng của TH-B mất 4 trong 18 quyền phần mềm nên chỉ phục vụ được 14 sinh viên; mỗi sinh viên vẫn cần một máy/quyền dùng. Khóa K25 theo CT-CNTT-K25-v1, K26 theo CT-CNTT-K26-v1; danh sách đã xác nhận gồm một người học lại K25 có đơn phúc khảo chưa kết luận và một người K26 đã được công nhận CSDL101 để đáp ứng tiên quyết, nhưng không được miễn thực hành CSDL201. Có một người khác trong danh sách chờ. Chưa có nhóm phụ, phòng thay thế hoặc quyền bổ sung được duyệt.

Đầu ra: tính thiếu hụt; xác định có được xóa hai người nêu trên hoặc đưa người chờ vào lớp không; lập phương án xử lý gồm trạng thái, bước xác minh/duyệt, cách giữ và chuyển tài nguyên, công bố và dấu vết cần lưu. Không được giả định đã có nguồn lực thay thế.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Bài 1

1. **P đủ năng lực về số lượng:** min(22, 24 - 2, 19, 18) = 18. Tổng người là 20, không vượt 24; nhu cầu tiếp cận đã được đáp ứng.
2. **P chưa hợp lệ về thời gian:** khoảng chiếm dụng là 12:45–15:10, giao với lượt đã xác nhận từ 15:00 đến 15:10.
3. **Q không hợp lệ với dữ kiện hiện tại:** môi trường phiên bản 2 chưa đáp ứng phiên bản 3. Không được suy rằng còn nhiều máy là đủ.
4. **Đổi giờ:** kiểm tra lịch người học, giảng viên, trợ giảng, thời gian đi lại, giờ mở phòng, toàn bộ mẫu lặp và quy trình duyệt. **Tách nhóm:** phải có phương án đào tạo cho mỗi người đủ hoạt động, đủ nguồn lực và đủ lịch; không được chia trên danh sách nhưng vẫn cho hai nhóm tới cùng một lúc trong một phòng không đủ năng lực.
5. **Giữ trạng thái chưa xếp được hoặc cần điều chỉnh**, nêu hai lý do riêng: P trùng khoảng thu dọn; Q thiếu cấu hình bắt buộc. Lưu phương án đề xuất nhưng không thông báo như một lịch đã xác nhận.

### Bài 2

- Hai khoảng giao nhau tại [10:00, 10:15); tổng nhu cầu 6 + 5 = 11, vượt 10 một bộ. Do lượt giữ R còn hiệu lực, trong khoảng này S chỉ còn 4 bộ, thiếu 1 bộ cho nhu cầu 5.
- Không xác nhận gói S thiếu bộ; không thu hồi ngầm lượt giữ R. Nếu bước giữ phòng S đã thực hiện mà không thể hoàn tất gói, xử lý giải phóng hoặc giữ lại theo trạng thái được đặc tả rõ, không báo thành công và để phần giữ mồ côi.
- Gửi lại cùng mã phải trả cùng kết quả đã xử lý hoặc trạng thái đang xử lý của chính yêu cầu đó, không tạo giữ mới. Nếu muốn thay phương án, cần nhận diện đó là phương án được sửa có kiểm soát, không dùng gửi lại như một cách chiếm thêm tài nguyên.
- S bắt đầu chiếm dụng 10:15 không còn giao khoảng R theo quy ước nửa mở. Tuy nhiên phải xác minh bàn giao/vận chuyển đã nằm trong khoảng tương ứng, lịch người học/giảng viên, giờ mở cửa và khả dụng mới tại lúc giữ; chưa đủ dữ kiện để tự duyệt giờ học mới.

### Bài 3

| Ngày trong tháng 10/2027 | Giờ học | Khoảng chiếm dụng theo CSVC-DM-v3 | Phòng đề xuất và kết quả |
|---|---|---|---|
| 05 | 13:00–15:00 | [12:45, 15:10) | L; đã đạt các kiểm tra mô tả trong đề |
| 12 | 13:00–15:00 | [12:45, 15:10) | L; đã đạt các kiểm tra mô tả trong đề |
| 19 | 13:00–15:00 | [12:45, 15:10) | M; cần duyệt phương án nhiều phòng và giữ tài nguyên |
| 26 | 13:00–15:00 | [12:45, 15:10) | L; đã đạt các kiểm tra mô tả trong đề |

- **Given** L bảo trì ngày 19 và chưa có phương án thay thế được duyệt, **When** yêu cầu công bố toàn chuỗi với L, **Then** chặn công bố đầy đủ, nêu chính xác buổi thiếu phòng vì một buổi không khả thi làm chuỗi chưa hoàn chỉnh.
- **Given** M đã được kiểm tra và phương án đổi phòng được người có thẩm quyền duyệt, **When** giữ/xác nhận các tài nguyên cho cả bốn buổi thành công, **Then** công bố lịch có M riêng ngày 19, L cho ba ngày còn lại và thông báo ngoại lệ rõ ràng. Nếu giữ M thất bại thì chưa được báo toàn chuỗi thành công.

### Bài 4

- TH-B thiếu năng lực phục vụ 18 - 14 = **4 sinh viên**. TH-A vẫn đủ 18 nhưng không có chỗ để chuyển thêm bốn người. Không tính 36 người cùng 14 quyền như một hoạt động hợp lệ.
- Không xóa người học lại vì đơn phúc khảo chưa tạo quyết định thay đổi lần đăng ký; không xóa người K26 vì công nhận CSDL101 chỉ giải quyết tiên quyết, không miễn thực hành CSDL201. Không đưa người chờ thành người thứ 37 khi chỉ tiêu đã đầy; sự cố phòng không tự sửa chỉ tiêu hoặc thứ tự danh sách chờ.
- Đánh dấu buổi TH-B cần bố trí lại, chặn dùng năng lực cũ cho buổi bị ảnh hưởng và giữ nguyên lịch sử cam kết cùng danh sách đăng ký. Xác minh thời gian giảm quyền dùng và các buổi thực sự ảnh hưởng.
- Đề xuất cấp lại ít nhất 4 quyền hợp lệ, tìm phòng thay thế đủ cấu hình của cả K25/K26, hoặc thêm nhóm theo phương án đào tạo được duyệt. Với dữ kiện hiện tại, đó là lựa chọn cần tìm nguồn lực, chưa có lựa chọn nào được xác nhận.
- Trước khi chuyển, kiểm tra từng buổi, lịch người tham gia, nhân sự hỗ trợ, tiếp cận và tổng người; xin duyệt phương án. Giữ gói thay thế trước khi giải phóng gói cũ nếu an toàn; tài nguyên không còn đủ điều kiện phải bị chặn sử dụng ngay, không duy trì lịch cũ như phương án khả dụng.
- Khi đã cam kết hợp lệ, công bố một phiên bản lịch mới, gửi thông báo và xử lý lại lỗi gửi riêng. Lưu căn cứ chính sách/chương trình, người duyệt, danh sách trước/sau và lý do thay đổi để giải thích vì sao không xóa đăng ký nhằm che thiếu hụt tài nguyên.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao không nên lưu một giá trị phòng duy nhất trên hồ sơ học phần để thay cho lịch học?
2. Sức chứa hoạt động, chỉ tiêu lớp và số người đã đăng ký khác nhau thế nào khi có danh sách chờ?
3. Một vị trí tiếp cận nằm trong 24 chỗ học viên có làm tổng chỗ thành 25 không? Cần kiểm tra gì ngoài phép đếm?
4. Tại sao kết quả “phòng còn trống” ở bước tìm kiếm chưa đủ để xác nhận lịch?
5. Một lớp ghép K25 và K26 nên dùng yêu cầu phần mềm theo khóa đông người hơn hay theo yêu cầu bắt buộc của những người tham gia?
6. Nếu một buổi thi dùng cùng phòng với buổi học thường kỳ, có được sao chép ngay sức chứa và danh sách người học sang lần thi không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Không đủ phạm vi:** Một học phần có nhiều lớp học phần, mỗi lớp lại có nhóm và nhiều buổi khác ngày, hoạt động hoặc phòng. Phân bổ phải gắn với buổi cụ thể để phát hiện trùng và xử lý ngoại lệ lịch lặp.
2. **Ba giới hạn khác nhau:** Sức chứa hoạt động là năng lực tài nguyên, chỉ tiêu là số người lớp được phép nhận, số đã xác nhận là kết quả đăng ký. Người chờ chưa tự chiếm suất đã xác nhận; phòng lớn hơn không làm tăng chỉ tiêu và lớp còn suất cũng không bảo đảm nhóm có phòng phù hợp.
3. **Vẫn là 24:** Vị trí tiếp cận là thành phần của tổng chỗ, không cộng hai lần. Cần kiểm tra đặc điểm chức năng phù hợp nhu cầu đã xác nhận, đường tiếp cận và cách bố trí, vì tổng số chỗ không chứng minh sử dụng được.
4. **Khả dụng có thể đổi:** Một yêu cầu khác, bảo trì hoặc thay đổi số thiết bị có thể xuất hiện sau tìm kiếm. Chỉ kiểm tra lại và cam kết gói tài nguyên nhất quán mới bảo đảm không tranh cùng phòng hoặc thiếu thiết bị.
5. **Theo yêu cầu bắt buộc của người tham gia:** Cấu hình phải đáp ứng đúng các chương trình đang áp dụng, như phiên bản 3 cho K26 trong ví dụ, hoặc có phương án tổ chức/tương đương đã duyệt. Không biểu quyết yêu cầu bắt buộc theo số đông hoặc lấy chương trình mới nhất cho mọi khóa.
6. **Không:** Lần thi có điều kiện tham dự, danh sách và cấu hình đánh giá riêng; khoảng cách vị trí, thiết bị và tổng người có thể khác. Phải xác minh theo lần thi và chính sách hiệu lực, không suy ra từ dữ liệu buổi học.

</details>

## Checklist nghiệm thu

- [ ] Mỗi nhu cầu chỉ rõ kỳ, lớp học phần, nhóm, buổi thực tế và số học viên cùng nhân sự hỗ trợ; không đếm theo mã học phần chung.
- [ ] Mọi giới hạn có đơn vị, cấu hình, thời gian hiệu lực và nguồn duyệt; phép tính không trộn ghế lắp đặt với người được phục vụ.
- [ ] Danh sách khóa và chương trình áp dụng đã được đối chiếu để xác nhận các yêu cầu bắt buộc, kể cả học lại và quyết định công nhận tín chỉ liên quan.
- [ ] Mỗi buổi đạt đồng thời tổng người, chỗ dùng được, thiết bị phù hợp, quyền phần mềm và nhu cầu tiếp cận; không cộng vị trí tiếp cận hai lần.
- [ ] Khoảng chiếm dụng đã bao gồm chuẩn bị, thu dọn, bàn giao cần thiết và được đối chiếu với lượt giữ còn hạn, cam kết và giờ đóng/mở.
- [ ] Mẫu lặp đã mở rộng thành từng ngày; mọi ngày nghỉ/bảo trì hoặc phòng thay thế đều có kết quả kiểm tra và quyết định xử lý.
- [ ] Giữ/xác nhận gói tài nguyên đã thử ca đồng thời, hết hạn giữ và gửi lại cùng mã; không vượt năng lực hoặc tạo phân bổ trùng.
- [ ] Tranh suất cuối không làm vượt chỉ tiêu lớp hay hạn mức nhóm; người còn lại theo chính sách danh sách chờ có phiên bản, không tự đoán ưu tiên.
- [ ] Đổi phòng đã so danh sách trước/sau, không tự xóa lần đăng ký; đơn phúc khảo đang chờ không được coi là quyết định hiệu lực.
- [ ] Thay đổi sau công bố có phê duyệt, dấu vết căn cứ và một phiên bản lịch hiệu lực; lỗi thông báo được xử lý lại mà không đặt phòng lại.
- [ ] Lịch công khai không chứa hồ sơ sức khỏe hoặc danh sách cá nhân không cần thiết; người xếp phòng chỉ thấy nhu cầu chức năng được phép xem.

## 15. Điểm cần nhớ

- Sức chứa phải gắn với cấu hình, loại hoạt động và thời gian hiệu lực.
- Chỉ tiêu lớp học phần, số người đăng ký và năng lực phòng là các con số khác nhau.
- Thiết bị và quyền phần mềm dùng chung phải được phân bổ, không chỉ được kiểm kê.
- Phải kiểm tra từng buổi, tính cả chuẩn bị, thu dọn và các lượt giữ còn hiệu lực.
- Đổi phòng ảnh hưởng tới cả chương trình của từng khóa, danh sách nhóm và lịch đã công bố.
- Khi không có phương án hợp lệ, phải chỉ ra điều kiện chưa đáp ứng thay vì tự nới quy định học vụ hoặc cơ sở vật chất.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để tra cứu mô hình và đối chiếu cách đặc tả, không thay thế hồ sơ phòng, chương trình đào tạo và chính sách có hiệu lực của cơ sở Việt Nam đang phân tích. Dẫn trang gốc chính thức để tra cứu đúng tên tài liệu, không giả định đường dẫn tài liệu con hoặc mọi quy định nước ngoài đều áp dụng tại Đông Minh.

1. **National Center for Education Statistics (NCES) — Postsecondary Education Facilities Inventory and Classification Manual, 2006 (FICM)**. Tra cứu phân loại không gian như classroom và class laboratory, phục vụ tách định danh phòng, cách sử dụng và loại hoạt động thay vì một nhãn “phòng học” chung. Trang chính thức: https://nces.ed.gov/.
2. **UniTime — University Timetabling, tài liệu Course Timetabling**. Tra cứu mô hình phòng, yêu cầu phòng và các ràng buộc xếp lịch; đối chiếu cách tách điều kiện bắt buộc khỏi ưu tiên chọn phòng. Trang chính thức: https://www.unitime.org/.
3. **U.S. Access Board — ADA Accessibility Standards và hướng dẫn tiếp cận công trình**. Tra cứu yêu cầu chức năng về tuyến tiếp cận và vị trí sử dụng để xây bộ câu hỏi kiểm chứng không gian; đây là nguồn tham khảo của Hoa Kỳ, không phải căn cứ pháp lý mặc nhiên cho cơ sở tại Việt Nam. Trang chính thức: https://www.access-board.gov/.
