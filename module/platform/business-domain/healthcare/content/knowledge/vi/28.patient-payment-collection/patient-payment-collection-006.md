# Chuyển khoản đến nhưng chưa xác định được người bệnh hoặc bảng kê

> **Trọng tâm nghiệp vụ:** Có một khoản đến đã được xác nhận trong nguồn thu giả lập không đồng nghĩa đã biết khoản đó trả cho ai, trả bảng kê nào hoặc được phép phân bổ bao nhiêu. Khi chưa đủ căn cứ, giữ khoản thu trong danh sách **chờ xác minh, chưa phân bổ**; không tự chọn người bệnh chỉ vì trùng số tiền.

## Mục tiêu học tập

- Phân biệt khoản đến đã xác nhận, hồ sơ chờ xác minh, đề nghị và dòng phân bổ có hiệu lực trên một tình huống thu tiền y tế.
- Tính số chưa phân bổ, số khả dụng sau giữ chỗ và nghĩa vụ còn mở của từng bên mà không cộng trùng khoản đến.
- Thiết kế điều kiện chấp thuận phân bổ theo đúng người bệnh, phiên bản bảng kê, chứng cứ và phạm vi quyền.
- Kiểm chứng trường hợp trùng số tiền, nhận lặp sự kiện nguồn và bảng kê đổi phiên bản trước khi duyệt.
- Dựng lại lịch sử phân bổ và đảo hiệu lực bằng các bản ghi liên kết, không sửa đè đích cũ hoặc xem đảo phân bổ là hoàn tiền.

Bài học thuộc nghiệp vụ thu tiền tại cơ sở y tế, tập trung vào mối nối giữa khoản đến, người nộp, người bệnh, bảng kê và trách nhiệm thanh toán. Không nhắc lại kỹ thuật BA nền tảng. Các mã, chứng cứ, số tiền và quy tắc phê duyệt dưới đây đều là mô phỏng phục vụ thiết kế yêu cầu; không phải chỉ dẫn kế toán, pháp lý, tài chính hoặc hướng dẫn chẩn đoán, điều trị. Không có tài khoản, mã tham chiếu ngân hàng thực hoặc thao tác chuyển tiền.

## 1. Bốn việc thường bị gộp thành một

Một nhân viên thấy khoản đến 840.000 đồng và một bảng kê còn phải thu 840.000 đồng. Nếu hệ thống lập tức hiển thị “người bệnh đã thanh toán”, hệ thống đã bỏ qua ba câu hỏi: khoản đến đã thực sự được xác nhận chưa, có đúng người có nghĩa vụ thanh toán không và có căn cứ phân bổ cho bảng kê đó không?

Cần tách bốn việc:

| Việc | Câu hỏi phải trả lời | Đầu ra của tình huống mô phỏng |
|---|---|---|
| Xác nhận khoản đến | Nguồn thu được phân quyền đã xác nhận có khoản đến nào? | Bản ghi khoản đến nội bộ, số tiền, thời điểm nghiệp vụ, nguồn chứng cứ giả lập |
| Xác minh người liên quan | Ai nộp, cho người bệnh nào, người xác nhận có thẩm quyền gì? | Quan hệ được xác minh và chứng cứ tối thiểu, hoặc vẫn chưa xác định |
| Xác minh nghĩa vụ | Khoản này nhằm thanh toán bảng kê nào, phiên bản nào, phần trách nhiệm nào? | Đề nghị phân bổ có đích và số tiền cụ thể |
| Phân bổ được duyệt | Ai được phép chấp thuận và ghi nhận khoản đó cho nghĩa vụ đã xác minh? | Dòng phân bổ có hiệu lực và số còn chờ xử lý |

“Đã xác nhận có tiền đến” và “đã thanh toán cho bảng kê” là hai sự kiện khác nhau. Ảnh hoặc lời trình bày do người yêu cầu cung cấp chỉ là đầu vào để đối chiếu, không tự thay thế việc xác nhận từ nguồn thu được giao quyền. Bài học không mô tả cách kiểm tra hệ thống thanh toán bên ngoài.

### Phân biệt đối tượng y tế

- **Hồ sơ người bệnh** xác định chủ thể được cơ sở quản lý. Một người có thể có nhiều bảng kê; người nộp không nhất thiết là người bệnh.
- **Lịch hẹn** ghi kế hoạch tiếp nhận. Hai lịch trùng nhau không chứng minh có hai khoản phải thu, cũng không chứng minh một khoản đến thuộc lịch nào.
- **Lượt khám** là lần tiếp nhận thực tế. Không gán khoản đến cho lượt khám chỉ vì nó gần thời điểm khoản đến.
- **Chỉ định dịch vụ** và **kết quả** mô tả các đối tượng vận hành chuyên môn, không phải chứng từ xác nhận thu tiền. Nhân viên xử lý khoản chưa xác định không cần xem nội dung kết quả.
- **Bảng kê** tập hợp nghĩa vụ của các bên theo phiên bản đã xác nhận trong quy trình viện phí. Bảng kê không đồng nhất với hóa đơn hoặc một tờ giấy thu tiền.
- **Bản ghi khoản đến** lưu sự kiện thu đã xác nhận. **Dòng phân bổ** nối một phần khoản đó với một nghĩa vụ cụ thể. Chứng từ xác nhận thanh toán, nếu được tạo, phải dựa vào dòng phân bổ có hiệu lực, không dựa riêng vào số dư khoản đến.

## 2. Đưa khoản chưa rõ đích vào đâu?

Trong mô hình này, **hàng đợi khoản đến chưa phân bổ** là nơi theo dõi các khoản đã xác nhận nhưng chưa có đích phân bổ hợp lệ. Có thể gọi ngắn là “chờ xác minh”. Đây là tên trạng thái vận hành, không chỉ định tài khoản hạch toán hay cách ghi sổ ngoài thực tế.

Hàng đợi cần chứa cả hai nhóm:

1. Chưa biết người bệnh: chưa có quan hệ đáng tin cậy giữa khoản đến với hồ sơ.
2. Đã biết người bệnh nhưng chưa biết bảng kê: người đó có nhiều lượt, nhiều bảng kê hoặc chưa xác nhận mục đích nộp.

Còn có nhóm thứ ba: đã phân bổ một phần nhưng vẫn còn tiền chưa xác định mục đích. Không được đóng hồ sơ chỉ vì đã tìm thấy một bảng kê phù hợp.

### Bộ dữ liệu tối thiểu

Các mã dưới đây là khóa nội bộ giả lập, không phải định danh dùng được ở một tổ chức tài chính.

| Đối tượng | Trường nghiệp vụ cần có | Lưu ý |
|---|---|---|
| Khoản đến `KHOAN-SIM-01` | Mã duy nhất, số tiền, đơn vị tiền, thời điểm xác nhận, khóa sự kiện nguồn giả lập, phiên bản | Không có tài khoản hoặc dữ liệu ngân hàng trong bộ bài tập |
| Hồ sơ xử lý `XMINH-SIM-01` | Khoản đến, lý do treo, người phụ trách, trạng thái, mốc rà soát, lịch sử bàn giao | Một khoản không được mở nhiều hồ sơ đang xử lý độc lập mà không có liên kết |
| Bên nộp `NOP-SIM-Q` | Mã giả lập và trạng thái xác minh quan hệ | Không suy quan hệ gia đình hoặc quyền đại diện từ tên giống nhau |
| Người bệnh `NB-SIM-A` | Mã hồ sơ, tham chiếu định danh tối thiểu được phép xem | Không đưa thông tin lâm sàng vào danh sách dò khoản thu |
| Bảng kê `BK-SIM-A/v1` | Chủ thể, lượt liên quan, phiên bản, trạng thái, phần từng bên chịu, số đã phân bổ | Số tổng bảng kê chưa đủ để xác định số được phân bổ cho người bệnh |
| Đề nghị `DN-SIM-01` | Khoản đến, danh sách bảng kê và phiên bản, bên chịu, số đề nghị, căn cứ, người lập | Có thể có nhiều dòng; tổng không vượt số còn khả dụng |
| Phê duyệt `DUYET-SIM-01` | Người duyệt có quyền, quyết định, thời điểm, phiên bản đề nghị | Duyệt bản nào phải có dấu vết của bản đó |
| Dòng phân bổ `PB-SIM-01` | Khoản đến, bảng kê, bên chịu, số tiền, trạng thái hiệu lực, quyết định duyệt | Không được sửa đè đích cũ để che một lần gán sai |
| Chứng cứ `CC-SIM-01` | Loại chứng cứ, kết luận xác minh, người xác minh, quyền truy cập | Màn hình chung chỉ hiển thị mã và kết luận cần thiết |

Một bản ghi khoản đến có thể chưa có `patient_id` và `statement_id`. Không tạo hồ sơ người bệnh giả hoặc bảng kê tạm chỉ để lấp trường bắt buộc. Mã hồ sơ xử lý khoản treo đã đủ làm điểm theo dõi trong lúc chưa rõ chủ thể.

## 3. Các bất biến phải giữ được

### 3.1. Bảo toàn số tiền trong phạm vi tình huống

Tình huống chỉ dùng đồng Việt Nam giả lập, không có phí, chênh lệch tỷ giá hoặc điều chỉnh nguồn thu. Khi chưa có quy trình hoàn hay điều chỉnh nguồn thu riêng:

```text
Số khoản đến đã xác nhận
  = Tổng dòng phân bổ đang có hiệu lực
  + Số chưa phân bổ

Số có thể đề nghị phân bổ mới
  = Số chưa phân bổ hiện tại
  - Số đang được giữ cho các đề nghị còn hiệu lực khác
```

Số đang giữ cho đề nghị chưa duyệt vẫn nằm trong “chưa phân bổ”, không được tính thêm một lần vào tổng khoản đến. Khi đề nghị bị từ chối hoặc hết hiệu lực theo chính sách mô phỏng, phần giữ chỗ được giải phóng; lịch sử đề nghị vẫn còn.

Không được để hai nhân viên cùng nhìn số còn 840.000 rồi mỗi người duyệt phân bổ 840.000. Tại thời điểm chấp thuận, hệ thống phải kiểm tra lại phiên bản khoản đến, các phần giữ chỗ và số còn khả dụng.

### 3.2. Phân chia nghĩa vụ

```text
Phải thu của một bên trên một bảng kê
  = Phần nghĩa vụ đã xác nhận của bên đó
  - Tổng phân bổ có hiệu lực cho chính bên đó
```

Trong bài này, quy trình xử lý khoản chưa xác định **không tự đổi** phần người bệnh, bảo hiểm hoặc bên khác phải chịu. Khoản nộp nhằm trả phần người bệnh không mặc nhiên giảm phần bảo hiểm còn phải đối chiếu. Nếu có chính sách cho phép trả thay một nghĩa vụ khác, phải có căn cứ và phê duyệt riêng; không suy ra từ khoản đến.

### 3.3. Các điều kiện không được vượt qua bằng thao tác tay

- Không phân bổ vượt số còn khả dụng của khoản đến hoặc vượt nghĩa vụ còn mở của đúng bên trên đúng phiên bản bảng kê.
- Không phân bổ khi chứng cứ chỉ đủ tạo ứng viên, chưa đủ kết luận.
- Không duyệt đề nghị mà người duyệt không được xem hoặc không được xử lý trong phạm vi cơ sở được giao.
- Không đánh dấu “đã trả hết” khi vẫn còn nghĩa vụ chưa được phân bổ có hiệu lực.
- Không coi hết thời gian chờ là căn cứ xóa khoản treo, tự gán sang bảng kê khác hoặc tự chuyển thành doanh thu.
- Một sự kiện nguồn giả lập được tiếp nhận lại không được tạo thêm một khoản đến. Ngược lại, hai khoản đến khác khóa nguồn không bị gộp chỉ vì cùng số tiền.

## 4. Tách trạng thái để không đánh đồng “đã rõ người” với “đã thu xong”

Nên mô tả tối thiểu ba chiều trạng thái độc lập:

| Chiều trạng thái | Ví dụ giá trị trong bài | Ý nghĩa |
|---|---|---|
| Xác nhận nguồn | `CHO_XAC_NHAN`, `DA_XAC_NHAN` | Chỉ khoản đã xác nhận mới vào quy trình phân bổ ở đây |
| Xác minh đích | `CHUA_RO_NGUOI`, `RO_NGUOI_CHUA_RO_BANG_KE`, `DA_DU_CAN_CU` | Biết đến mức nào, không mô tả số tiền đã sử dụng |
| Phân bổ | `CHUA_PHAN_BO`, `PHAN_BO_MOT_PHAN`, `PHAN_BO_DU` | Tính từ các dòng có hiệu lực và số còn chưa phân bổ |

Đề nghị phân bổ có vòng đời riêng: `NHAP` → `CHO_DUYET` → `DUOC_DUYET` hoặc `TU_CHOI`. Khi căn cứ hoặc phiên bản bảng kê thay đổi, đề nghị cũ chuyển `CAN_XAC_MINH_LAI`; không tiếp tục duyệt bản cũ.

Một hồ sơ có thể ở trạng thái `DA_DU_CAN_CU` cho hai dòng phân bổ 800.000 đồng, nhưng vẫn `PHAN_BO_MOT_PHAN` do còn 40.000 đồng chưa có mục đích. Kết luận về 800.000 không được mở rộng sang phần 40.000 chưa được xác minh.

```mermaid
flowchart TD
    A[Khoản đến đã xác nhận từ nguồn giả lập] --> B[Tạo hoặc mở hồ sơ chờ xác minh]
    B --> C{Đủ căn cứ về người bệnh?}
    C -- Chưa --> D[Giữ chưa phân bổ và giao người phụ trách]
    D --> B
    C -- Có --> E{Rõ bảng kê, phiên bản và bên chịu?}
    E -- Chưa --> F[Chờ làm rõ mục đích nộp]
    F --> B
    E -- Có --> G[Lập đề nghị theo số còn khả dụng]
    G --> H[Người có quyền kiểm tra độc lập]
    H --> I{Đúng căn cứ và phiên bản còn hiệu lực?}
    I -- Không --> J[Từ chối hoặc yêu cầu xác minh lại]
    J --> B
    I -- Có --> K[Ghi phân bổ có hiệu lực và lưu vết]
    K --> L{Còn số chưa phân bổ?}
    L -- Có --> M[Tiếp tục theo dõi phần còn lại]
    M --> B
    L -- Không --> N[Đóng hồ sơ xử lý sau đối chiếu]
```

Sơ đồ không có bước gửi tiền, hoàn tiền hoặc quyết định cho thực hiện dịch vụ. Đó là các quy trình khác, không được kích hoạt chỉ vì nhân viên đã tìm thấy một ứng viên.

## 5. Quy trình xử lý từ đầu đến cuối

### Bước 1. Ghi nhận đúng một khoản đến

Nhận bản ghi từ nguồn giả lập đã được phân quyền, kiểm tra tính duy nhất của sự kiện và giữ nguyên dấu vết nguồn. Nếu nguồn chưa xác nhận, hiển thị đúng “chờ xác nhận”; chưa đưa số đó vào số thu đã xác nhận.

Nguồn đã xác nhận nhưng không có mã bảng kê không phải là lỗi để bỏ qua bản ghi. Hệ thống vẫn tạo khoản đến và hồ sơ xử lý, để khoản này xuất hiện trong báo cáo khoản chưa phân bổ.

### Bước 2. Phân công và tìm ứng viên trong phạm vi được phép

Nhân viên được giao chỉ tìm trên các trường phục vụ xác minh khoản thu. Số tiền, thời điểm tương đối hoặc thông tin do người yêu cầu trình bày giúp tìm ứng viên, không phải là quy tắc tự chấp thuận. Một kết quả tìm kiếm duy nhất vẫn có thể sai.

Không mở rộng sang toàn bộ hồ sơ khám hoặc kết quả chuyên môn để “đoán người”. Nếu cần đơn vị khác xác minh định danh, bàn giao mã hồ sơ xử lý và câu hỏi tối thiểu qua kênh nội bộ có quyền; không phát tán danh sách người bệnh.

### Bước 3. Xác minh người nộp, người bệnh và mục đích riêng biệt

Cần phân biệt ba kết luận:

1. Người yêu cầu giải thích khoản đến đã được xác minh theo quy trình nội bộ mô phỏng.
2. Người đó có quan hệ hoặc sự cho phép phù hợp để yêu cầu áp dụng khoản này cho chủ thể liên quan.
3. Mục đích nộp đã rõ tới từng bảng kê, bên chịu và số tiền.

Kết luận thứ nhất không tự bao hàm hai kết luận sau. Nếu khoản đến dùng cho nhiều người bệnh, từng đích phải có căn cứ riêng trong phạm vi được phép. Không chia cho các bảng kê còn mở theo thứ tự bất kỳ.

### Bước 4. Lập và duyệt đề nghị

Người lập đề nghị đưa ra danh sách dòng cần phân bổ, bằng chứng hỗ trợ, số còn dư và các điểm chưa rõ. Người duyệt kiểm tra độc lập theo quyền được giao, không chỉ bấm xác nhận vì “khớp tiền”.

Ngay trước khi ghi hiệu lực, kiểm tra lại: khoản đến còn khả dụng, bảng kê còn hiệu lực, đúng chủ thể, đúng bên chịu, nghĩa vụ chưa được trả bằng nguồn khác và căn cứ chưa bị thu hồi. Nếu một điều kiện đổi, dừng và trả về xác minh lại; không sửa số âm cho khớp.

### Bước 5. Phân bổ và hiển thị kết quả chính xác

Một lần chấp thuận phải cho ra kết quả nhất quán: các dòng phân bổ, số còn chưa phân bổ, số phải thu từng bên và lịch sử quyết định. Nếu không ghi nhận được trọn vẹn kết quả đã duyệt, hệ thống hiển thị đang chờ đối chiếu; không thông báo thanh toán thành công một nửa mà không chỉ rõ trạng thái.

Chứng từ hoặc thông báo thuộc bảng kê chỉ thể hiện phần có hiệu lực cho đúng chủ thể. Không đưa thông tin bảng kê của người bệnh khác vào chứng từ chung gửi cho một người chỉ được phép xem phần của mình.

### Bước 6. Bàn giao hoặc đóng hồ sơ

Đóng hồ sơ khi số chưa phân bổ bằng không, các dòng hiệu lực đã đối chiếu và không còn điểm tranh chấp mở. Nếu vẫn còn số dư, giữ hồ sơ với người phụ trách và mốc rà soát tiếp theo. Trong mô phỏng, mốc rà soát là cuối ca; đây không phải một thời hạn pháp định hay chuẩn chung.

## 6. Sản phẩm mẫu: một khoản đến, hai đích đã rõ và một phần còn treo

### 6.1. Dữ kiện giả lập ban đầu

Nguồn `NGUON-SIM-A` xác nhận khoản `KHOAN-SIM-01` là **840.000 đồng**. Bản ghi chưa xác định người bệnh hoặc bảng kê. Khóa nguồn `SK-SIM-01` chỉ tồn tại trong mô hình bài tập.

Hai bảng kê hợp lệ có dữ liệu sau, chưa nhận phân bổ nào:

| Bảng kê | Hồ sơ | Tổng nghĩa vụ | Người bệnh chịu | Bảo hiểm chịu |
|---|---|---:|---:|---:|
| `BK-SIM-A/v1` | `NB-SIM-A` | 1.200.000 | 500.000 | 700.000 |
| `BK-SIM-B/v1` | `NB-SIM-B` | 900.000 | 300.000 | 600.000 |
| **Tổng A và B** | | **2.100.000** | **800.000** | **1.300.000** |

Ngoài ra, tìm kiếm trả về `BK-SIM-C/v1` của `NB-SIM-C`, có phần người bệnh còn mở **840.000 đồng**. Đây là một ứng viên do trùng số tiền, **chưa có căn cứ liên quan**. Không cộng bảng kê C vào nhóm A và B.

Giả định vận hành của ca: bên nộp `NOP-SIM-Q` đã được đơn vị có quyền xác minh; có hai hồ sơ chứng cứ giả lập riêng cho phép yêu cầu phân bổ 500.000 đồng vào phần người bệnh của A và 300.000 đồng vào phần người bệnh của B. Căn cứ chỉ xác nhận hai mục đích đó. Chưa xác minh mục đích 40.000 đồng còn lại. Không có thông tin định danh thật trong bài.

### 6.2. Diễn tiến và điểm quyết định

| Mốc | Hành động nghiệp vụ | Kết quả kiểm soát |
|---|---|---|
| Ca S1, nhận khoản | Tiếp nhận đúng một lần `SK-SIM-01` | Khoản đến 840.000; phân bổ 0; chưa phân bổ 840.000 |
| Ca S1, tìm ứng viên | Hệ thống gợi ý C vì trùng số tiền | Chỉ là ứng viên; C vẫn còn phải thu 840.000 |
| Ca S1, xác minh | Ghi nhận `CC-SIM-A` và `CC-SIM-B` cho hai mục đích của Q | A và B đủ căn cứ; C không đủ căn cứ; 40.000 chưa rõ đích |
| Ca S1, lập đề nghị | `DN-SIM-01` gồm A: 500.000 và B: 300.000, đúng phần người bệnh | Tổng đề nghị 800.000; phần chưa được đề nghị 40.000 |
| Ca S1, chấp thuận | Người duyệt độc lập kiểm tra phiên bản và số khả dụng | `PB-SIM-A`: 500.000; `PB-SIM-B`: 300.000 có hiệu lực |
| Cuối ca S1 | Đối chiếu, giữ hồ sơ cho phần còn lại | Đã phân bổ 800.000; chưa phân bổ 40.000; không đóng hồ sơ |

Không tạo một dòng 40.000 vào A để “hết treo”. Không chia 40.000 sang phần bảo hiểm, không biến thành khoản tạm ứng đã có chủ sở hữu nếu căn cứ chưa xác định.

### 6.3. Kết quả mong đợi

```text
KHOAN-SIM-01:
  Khoản đến đã xác nhận          840.000
  Phân bổ hiệu lực cho A        500.000
  Phân bổ hiệu lực cho B        300.000
  Còn chưa phân bổ               40.000
  Kiểm tra: 840.000 = 500.000 + 300.000 + 40.000

Nghĩa vụ trên hai bảng kê A và B:
  Người bệnh còn phải thu             0
  Bảo hiểm còn phải thu       1.300.000

Bảng kê C:
  Người bệnh còn phải thu       840.000
  Không có phân bổ từ KHOAN-SIM-01
```

Tổng số thu đã xác nhận của khoản này là 840.000, nhưng số đã gắn cho bảng kê mới là 800.000. Báo cáo phải đặt hai chỉ tiêu cạnh nhau cùng số chưa phân bổ 40.000 để không khiến người đọc hiểu nhầm đã thu cho bảng kê 840.000.

Các điểm cần chấp thuận trước khi coi ca xử lý đạt yêu cầu: không chọn C theo số tiền; A và B có chứng cứ riêng; người duyệt có quyền; không đổi phần bảo hiểm; 40.000 vẫn có chủ thể xử lý; lịch sử cho biết ai quyết định từng dòng.

### 6.4. Quyết định thiết kế và bộ tiêu chí nghiệm thu

Ba quyết định thiết kế làm cho kết quả trên có thể kiểm chứng:

1. **Tách khoản đến khỏi đích phân bổ:** `KHOAN-SIM-01` tồn tại ngay cả khi chưa có người bệnh. Nhờ vậy 840.000 được theo dõi đầy đủ từ đầu, không phải tạo hồ sơ người bệnh tạm và không làm biến mất phần 40.000 chưa rõ mục đích.
2. **Duyệt từng đích, đúng phần trách nhiệm:** hai dòng A/B gắn căn cứ riêng và phiên bản bảng kê riêng, dù dùng chung một khoản đến. Thiết kế này ngăn việc lấy kết luận về A để suy ra quyền sử dụng cho B, C hoặc phần bảo hiểm.
3. **Gắn quyết định với lịch sử số dư:** các dòng hiệu lực và mọi lần đảo có liên kết tới quyết định được duyệt. Nhờ vậy có thể dựng lại trạng thái tại từng mốc và giải thích vì sao khoản đến không thay đổi khi phân bổ thay đổi.

Bộ tiêu chí sau là đầu ra yêu cầu của ca, dùng cùng bảng dữ kiện và kết quả ở trên:

| Mã | Given: điều kiện đầu vào | When: sự kiện trong mô hình | Then: kết quả nghiệm thu |
|---|---|---|---|
| AC-01 | `SK-SIM-01` đã tạo đúng một khoản đến 840.000 | Nhận lại cùng khóa nguồn và nội dung | Vẫn chỉ có một khoản đến; không tăng số thu, số chưa phân bổ hoặc tạo hồ sơ xử lý độc lập thứ hai |
| AC-02 | C trùng số tiền nhưng chưa có căn cứ liên quan | Người lập chọn C | Không cho gửi đề nghị hợp lệ chỉ dựa trên số tiền; C còn mở 840.000 và khoản đến chưa bị gán cho C |
| AC-03 | A/B có căn cứ riêng, đúng phiên bản; khả dụng 840.000; người lập và duyệt khác nhau, đều đúng quyền | Chấp thuận `DN-SIM-01` trị giá 800.000 | Ghi đúng `PB-SIM-A` 500.000 và `PB-SIM-B` 300.000, cùng quyết định `DUYET-SIM-01`; tổng phân bổ 800.000, chưa phân bổ 40.000 |
| AC-04 | AC-03 đã thành công; 40.000 chưa có mục đích | Đối chiếu cuối ca S1 | Người bệnh A/B còn phải thu 0; bảo hiểm A/B còn 1.300.000; C không đổi; hồ sơ chưa đóng, có người phụ trách phần 40.000 |
| AC-05 | Nhánh độc lập: sau khi lập đề nghị, `BK-SIM-B/v1` đã được thay bằng phiên bản mới | Người duyệt yêu cầu chấp thuận bản đề nghị cũ | Chuyển đề nghị sang `CAN_XAC_MINH_LAI`; không ghi hiệu lực một phần A rồi báo thành công cả đề nghị; rà lại phiên bản, số còn mở và giữ chỗ |
| AC-06 | AC-03 đã thành công nhưng người tiếp nhận chỉ có quyền với A | Người đó xem xác nhận cho A | Chỉ thấy phần được phép của A, không thấy bảng kê B, C hoặc chứng cứ về các chủ thể đó |

AC-05 là nhánh thay thế tại thời điểm duyệt, không cộng vào kết quả chính. Khi căn cứ mới chỉ cho phép A, cần một phiên bản đề nghị mới được kiểm tra và duyệt đúng phạm vi; không ngầm biến việc duyệt bản cũ thành chấp thuận cho A.

### 6.5. Lịch sử số dư nghiệp vụ để đối chiếu

Đây là mẫu lịch sử nội bộ giả lập, **không phải bút toán kế toán**, không dùng số hiệu tài khoản hay hướng dẫn ghi sổ thực tế. Các số dưới đây là đồng Việt Nam mô phỏng. Hai dòng phân bổ tại E03 là cùng một kết quả chấp thuận, không được công bố một dòng thành công còn dòng kia chưa rõ trạng thái.

| Sự kiện | Vai trò thực hiện và căn cứ | Khoản đến lũy kế | Phân bổ hiệu lực trước → sau | Chưa phân bổ trước → sau | Liên kết phải giữ |
|---|---|---:|---:|---:|---|
| E01: xác nhận nguồn tại ca S1 | Bộ phận nguồn thu được quyền; `SK-SIM-01` | 840.000 | 0 → 0 | 0 → 840.000 | `KHOAN-SIM-01`, `NGUON-SIM-A` |
| E02: đề nghị chờ duyệt | Người lập; `CC-SIM-A`, `CC-SIM-B` | 840.000 | 0 → 0 | 840.000 → 840.000 | `DN-SIM-01`; giữ chỗ 800.000 nằm trong 840.000 chưa phân bổ |
| E03: chấp thuận và ghi hiệu lực | Người duyệt độc lập đúng quyền; `DUYET-SIM-01` | 840.000 | 0 → 800.000 | 840.000 → 40.000 | `PB-SIM-A`, `PB-SIM-B`, A/v1, B/v1, quyết định và căn cứ |
| E04: bàn giao cuối ca | Người đối chiếu; còn 40.000 chưa rõ mục đích | 840.000 | 800.000 → 800.000 | 40.000 → 40.000 | `XMINH-SIM-01`, người phụ trách, lý do và mốc rà soát tiếp |

Ở E02, số khả dụng cho đề nghị **khác** là 840.000 − 800.000 = 40.000, nhưng chưa phân bổ vẫn là 840.000. Khi E03 có hiệu lực, phần giữ chỗ tương ứng được kết thúc, không tiếp tục trừ 800.000 thêm lần nữa. Ngoài các mốc nghiệp vụ của bảng, mỗi sự kiện phải có thời điểm ghi nhận thực tế trong hệ thống mô phỏng và định danh tác nhân; ca S1 không thay thế thời điểm của nhật ký.

Nhánh sửa sai độc lập ở mục 8.4 có thể thêm sự kiện `E05-DC`: quyết định điều chỉnh hợp lệ đảo `PB-SIM-B` 300.000, liên kết nguyên dòng gốc và lý do. Khi đó khoản đến vẫn 840.000, phân bổ hiệu lực 800.000 → 500.000, chưa phân bổ 40.000 → 340.000. Giữ cả E03 và sự kiện điều chỉnh, không xóa E03, không tạo thêm khoản đến và không ghi “đã hoàn 300.000”.

## 7. Quyền truy cập và dấu vết kiểm tra

Ma trận dưới đây là phân vai **giả định** cho tình huống; cần được cơ sở xác nhận khi thu thập yêu cầu thực tế.

| Vai trò | Được làm trong mô hình | Không được làm |
|---|---|---|
| Nhân viên được giao xác minh | Xem khoản đến và dữ liệu hành chính tối thiểu trong phạm vi; lập đề nghị; bổ sung kết luận chứng cứ | Tự duyệt đề nghị do mình lập; xem kết quả chuyên môn không liên quan |
| Người phê duyệt | Xem căn cứ cần thiết, kiểm tra và duyệt hoặc từ chối trong phạm vi được giao | Duyệt vượt phạm vi; đổi nghĩa vụ bảo hiểm ngay trên màn hình khoản treo |
| Bộ phận xác minh hồ sơ người bệnh | Xác nhận định danh hoặc quan hệ theo quyền; cung cấp mã kết luận | Tự phân bổ tiền chỉ vì xác nhận được người |
| Nhân viên tiếp nhận dịch vụ | Xem trạng thái thanh toán tối thiểu cho lượt được phép | Tra danh sách khoản đến hoặc bảng kê của người khác để dò người nộp |
| Người đối chiếu/kiểm tra | Xem tổng hợp, các dòng phân bổ và lịch sử theo nhiệm vụ | Sửa đè lịch sử hoặc lấy dữ liệu lâm sàng ngoài nhu cầu |
| Quản trị kỹ thuật | Duy trì hệ thống theo quyền kỹ thuật | Có quyền phê duyệt nghiệp vụ chỉ vì là quản trị |

Mô hình giả định người lập và người duyệt là hai người khác nhau. Nếu cách tổ chức thực tế khác, BA ghi nhận điểm cần xác nhận; không âm thầm bỏ kiểm tra độc lập.

Dấu vết tối thiểu gồm mã sự kiện, người thực hiện và vai trò, thời điểm ghi nhận, đối tượng và phiên bản, hành động, lý do, quyết định, liên kết chứng cứ và số trước/sau. Nhật ký truy cập dữ liệu nhạy cảm được giới hạn quyền riêng, không sao chép toàn bộ chứng cứ vào mọi dòng ghi chú. Bản tổng hợp cho tiếp nhận không được lộ danh sách người bệnh đang bị xem xét như ứng viên.

## 8. Các nhánh ngoại lệ cần mô tả rõ

Các nhánh dưới đây độc lập, không cộng dồn vào kết quả chính ở mục 6.

### 8.1. Đã rõ người bệnh nhưng có hai bảng kê đang mở

Giữ trạng thái “rõ người, chưa rõ bảng kê”. Yêu cầu xác nhận mục đích và phần trách nhiệm theo quy trình được phép. Không tự chọn bảng kê mới nhất, lớn nhất hoặc gần thời điểm nộp nhất. Nếu mới xác minh được một phần mục đích, chỉ đưa phần đó vào đề nghị.

### 8.2. Hai người cùng đề nghị nhận một khoản

Gắn các yêu cầu vào cùng hồ sơ xử lý và đánh dấu mâu thuẫn. Chưa phân bổ phần tranh chấp; chuyển người có thẩm quyền giải quyết. Mỗi người yêu cầu chỉ được thấy thông tin thuộc quyền của mình, không nhận danh tính hoặc bảng kê của người còn lại.

### 8.3. Bảng kê đã được trả từ nguồn khác trong lúc chờ duyệt

Hệ thống phát hiện số còn mở hoặc phiên bản đã thay đổi và trả đề nghị về xác minh lại. Phần giữ chỗ của đề nghị cũ được xử lý theo trạng thái mới, tránh treo vô thời hạn. Không tự chuyển số đề nghị sang một bảng kê khác của cùng người.

### 8.4. Gán nhầm đã được phát hiện sau khi ghi hiệu lực

Không sửa `patient_id` hoặc `statement_id` của dòng cũ cho “đúng lại”. Tạo yêu cầu điều chỉnh có căn cứ, phê duyệt và bản ghi đảo hiệu lực liên kết với dòng gốc; sau đó mới lập phân bổ thay thế theo số khả dụng. Lịch sử phải dựng lại được cả lần sai và lần sửa.

Ví dụ độc lập: đảo hiệu lực dòng B trị giá 300.000 trong ca chính, chưa có phân bổ thay thế và chưa có hoàn thực tế. Khi đó tổng phân bổ hiệu lực còn 500.000, số chưa phân bổ là 340.000 và khoản đến gốc vẫn là 840.000. Không ghi nhận thêm một khoản đến 300.000. Việc nghĩa vụ B còn mở bao nhiêu phụ thuộc phiên bản bảng kê hợp lệ đang có; không suy ra chỉ từ thao tác đảo phân bổ.

### 8.5. Dịch vụ bị hủy sau khi đã thu

Hủy dịch vụ không tự xóa khoản đến hoặc biến tiền đã phân bổ thành tiền đã hoàn. Quy trình viện phí xác nhận phiên bản điều chỉnh nghĩa vụ; quy trình điều chỉnh phân bổ ghi nhận tác động và phê duyệt; nếu có nhu cầu hoàn, tạo hồ sơ chờ quy trình hoàn được ủy quyền. Bài này dừng ở ghi nhận nhu cầu và liên kết trạng thái, không thực hiện hay hướng dẫn giao dịch hoàn tiền.

### 8.6. Hồ sơ người bệnh trùng được gộp

Việc gộp phải thuộc quy trình riêng có người phê duyệt và lưu vết. Hồ sơ khoản đến không có quyền tự gộp người bệnh. Sau gộp, vẫn truy lại được mã trước gộp, mã hiện hành và bảng kê gốc; không cộng thêm khoản đến hoặc tạo bản sao phân bổ chỉ vì đổi mã tham chiếu. Nếu còn hai lịch hẹn trùng, xử lý lịch hẹn riêng, không tự hủy bảng kê theo suy đoán.

### 8.7. Có phiên bản điều chỉnh kết quả

Phiên bản kết quả mới phải giữ quan hệ với bản trước theo quy trình quản lý kết quả. Sự kiện này không tự xác nhận khoản thu thuộc người nào và không tự thay đổi phần tiền các bên chịu. Chỉ phiên bản điều chỉnh viện phí được phê duyệt mới là căn cứ xem xét lại phân bổ; người xử lý khoản thu không cần đọc nội dung kết quả.

## 9. Màn hình và báo cáo nên giúp người vận hành tránh nhầm

### Màn hình hồ sơ xử lý

Cần tách các khối: khoản đến đã xác nhận; mức độ xác minh; các ứng viên chưa được chấp nhận; đề nghị đang chờ; phân bổ hiệu lực; số còn chưa phân bổ; người phụ trách; dấu vết. Không dùng một nhãn “đã xử lý” cho tất cả các mức độ này.

Thông điệp minh họa:

- “Đã ghi nhận khoản đến 840.000 đồng. Chưa xác định bảng kê. Chưa ghi nhận thanh toán cho người bệnh.”
- “Đã phân bổ 800.000 đồng theo quyết định DUYET-SIM-01. Còn 40.000 đồng chờ xác minh mục đích.”
- “Không thể chấp thuận: phiên bản bảng kê đã thay đổi. Đề nghị cần được kiểm tra lại.”

Trong màn hình người dùng bị giới hạn quyền, thông báo lỗi không tiết lộ người bệnh hoặc bảng kê khác đang sử dụng số khả dụng. Cung cấp mã hồ sơ để người có quyền xử lý tiếp.

### Đối chiếu cuối ca

Đối chiếu cùng phạm vi cơ sở, cùng mốc dữ liệu và cùng đơn vị tiền:

1. Nguồn giả lập có bao nhiêu khoản đã xác nhận; có khoản nào chưa vào danh sách theo dõi không?
2. Tổng khoản đến có bằng tổng phân bổ hiệu lực cộng số chưa phân bổ không?
3. Có đề nghị giữ chỗ quá mốc rà soát mà chưa ai xử lý không?
4. Từng bảng kê và từng bên chịu có khớp các dòng phân bổ chi tiết không?
5. Có dòng đảo hiệu lực nào thiếu dòng gốc hoặc thiếu quyết định không?
6. Các khoản chưa xác định có người phụ trách, lý do, lần xử lý gần nhất và bước tiếp theo không?

Khi xem số đầu ca và cuối ca, phải tính cả việc phân bổ, đảo hiệu lực phân bổ và tiếp nhận khoản mới. Không gộp tổng giá trị đề nghị chưa duyệt vào tổng phân bổ hiệu lực. Nếu báo cáo mở rộng sang hoàn hoặc điều chỉnh nguồn thu, phải bổ sung các biến động đó vào mô hình đối chiếu trước khi sử dụng, không áp dụng nguyên công thức giản lược của bài.

Các chỉ số hữu ích gồm số lượng và giá trị chưa phân bổ, tuổi hồ sơ tính từ lúc xác nhận khoản đến, tỷ lệ có người phụ trách, số đề nghị phải xác minh lại và số phân bổ phải điều chỉnh. Tuổi hồ sơ là tín hiệu ưu tiên rà soát, không phải căn cứ tự gán đích.

## 10. Các câu hỏi BA cần chốt với đơn vị vận hành

- Nguồn nào được phép xác nhận khoản đến và ai chịu trách nhiệm khi nguồn chưa rõ trạng thái?
- Căn cứ tối thiểu nào đủ xác minh người nộp, quan hệ với người bệnh và mục đích thanh toán? Ai được đưa ra kết luận?
- Có cho một khoản trả nhiều bảng kê hoặc nhiều người bệnh không; phạm vi chứng cứ và phê duyệt khác nhau thế nào?
- Khi đã rõ người nhưng chưa có bảng kê, có quy trình tạm ứng được duyệt riêng hay vẫn phải chờ? Không tự coi hai quy trình là một.
- Ai được giữ chỗ số khả dụng, bao lâu phải rà soát, ai giải phóng khi đề nghị mất hiệu lực?
- Phiên bản nào của nghĩa vụ được dùng tại thời điểm phê duyệt? Khi có người khác phân bổ đồng thời, ai được báo và bước tiếp theo là gì?
- Đảo hiệu lực, hủy dịch vụ, gộp hồ sơ hoặc điều chỉnh kết quả bàn giao qua quy trình nào, giữ liên kết gì?
- Người bệnh hoặc người đại diện được nhận thông báo đến mức nào? Mốc nhắc việc nội bộ là gì? Không thu thập thêm dữ liệu chỉ vì tiện dò tìm.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chọn ngay C vì còn phải thu đúng 840.000 | Dùng tiêu chí tìm kiếm làm kết luận; có thể thanh toán nhầm người và để người đúng vẫn còn nợ | Giữ C là ứng viên; yêu cầu căn cứ về quan hệ, mục đích và đúng bảng kê trước khi lập đề nghị hợp lệ |
| Coi đã xác minh người nộp là đã rõ đích thanh toán | Bỏ qua quyền yêu cầu và mục đích; đặc biệt dễ sai khi một người trả cho nhiều người bệnh | Tách ba kết luận ở bước 3; chỉ đưa các dòng có căn cứ riêng vào đề nghị |
| Dùng 40.000 dư để giảm phần bảo hiểm | Đồng nhất nguồn nộp với mọi bên chịu; báo cáo bảo hiểm giảm sai, phần chưa rõ đích bị che | Giữ 40.000 chưa phân bổ; A/B chỉ giảm phần người bệnh 800.000, bảo hiểm còn phải thu 1.300.000 |
| Cộng tiền giữ chỗ vào phân bổ hiệu lực hoặc trừ giữ chỗ hai lần | Không phân biệt đề nghị với kết quả đã duyệt; tổng đối chiếu sai dù chưa có khoản mới | E02 vẫn chưa phân bổ 840.000, khả dụng cho đề nghị khác 40.000; chỉ sau E03 mới phân bổ 800.000 và kết thúc giữ chỗ tương ứng |
| Duyệt theo phiên bản đã xem từ đầu ca | Không kiểm tra lại dữ liệu thay đổi; có thể phân bổ quá nghĩa vụ còn mở hoặc quá số khả dụng | Kiểm tra lại khoản đến, giữ chỗ, bảng kê, bên chịu và căn cứ ngay lúc duyệt; đưa đề nghị cũ về xác minh lại nếu có thay đổi |
| Sửa đè đích của dòng đã hiệu lực hoặc gọi đảo hiệu lực là đã hoàn | Mất lịch sử sai/sửa và nhầm biến động nội bộ với giao dịch thực | Lập điều chỉnh có phê duyệt, liên kết dòng đảo với dòng gốc; cập nhật số khả dụng, theo dõi nhu cầu hoàn riêng nếu có |
| Đóng hồ sơ khi đã phân bổ được 800.000 hoặc mở rộng quyền xem để tìm nốt 40.000 | Dùng một nhãn “đã xử lý” cho nhiều trạng thái; bỏ quên số dư hoặc làm lộ dữ liệu không liên quan | Giữ hồ sơ mở với chủ thể xử lý và mốc rà soát; chỉ xác minh bằng dữ liệu tối thiểu được phép, không dò nội dung kết quả chuyên môn |

## Bài thực hành

Dùng mã giả lập; không nhập thông tin người bệnh hoặc chứng từ tài chính thật. Mỗi bài là một ca riêng, không cộng vào ca A/B/C ở mục 6. Trừ khi đề nêu khác, khoản đến đã được nguồn giả lập xác nhận, chưa có phân bổ hoặc giữ chỗ trước đó; các nghĩa vụ là của phiên bản bảng kê còn hiệu lực.

1. Khoản đến `KHOAN-SIM-X` là 650.000 đồng. Bảng kê `BK-SIM-X/v1` có người bệnh chịu 400.000 và bảo hiểm chịu 250.000. Căn cứ chỉ xác nhận khoản nộp nhằm trả phần người bệnh. Hãy nêu số tối đa có thể đưa vào đề nghị, số còn chờ và số còn phải thu của từng bên sau khi đề nghị hợp lệ được duyệt. Trình bày vì sao tổng bảng kê bằng khoản đến vẫn chưa đủ để trả hết hai phần.
2. Khoản đến `KHOAN-SIM-Y` là 300.000 đồng. Người bệnh có hai bảng kê cùng còn mở 300.000 đồng, chưa có xác nhận mục đích. Giả định quan hệ giữa khoản đến và người bệnh đã được xác minh hợp lệ. Hãy xác định trạng thái từng chiều, người phụ trách và căn cứ còn thiếu; không chọn đích theo thời gian.
3. Khoản đến `KHOAN-SIM-Z` là 900.000 đồng, đã phân bổ hiệu lực 600.000 và chưa phân bổ 300.000. Một đề nghị mới muốn dùng 400.000; đồng thời có thông tin bảng kê đích vừa chuyển phiên bản. Hãy mô tả quyết định ở bước duyệt và những dữ liệu cần kiểm tra lại, không tự lấy thêm 100.000 từ khoản khác.
4. Khoản `KHOAN-SIM-T` là 720.000 đồng, đã phân bổ hiệu lực 430.000, còn 290.000 chưa phân bổ, không có giữ chỗ. Trong 430.000 có dòng `PB-SIM-SAI` 130.000 cần đảo theo quyết định điều chỉnh hợp lệ; các dòng khác giữ nguyên. Chưa có hoàn hoặc thay đổi nguồn thu. Sau khi đảo, chứng cứ hợp lệ cho phép lập đề nghị mới 180.000 vào phần người bệnh của `BK-SIM-D/v2`; bảng kê D hiện có phần người bệnh còn mở 250.000, bảo hiểm còn mở 400.000. Thiết kế bảng lịch sử trước đảo, sau đảo, sau phân bổ mới; tính nghĩa vụ D còn mở từng bên và viết ba tiêu chí Given–When–Then về quyền duyệt, lịch sử và số tiền. Nêu điều gì phải xảy ra nếu D lại đổi phiên bản trước lúc duyệt đề nghị mới.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Tối đa 400.000 được đề nghị vào phần người bệnh; sau chấp thuận hợp lệ, chưa phân bổ 250.000, người bệnh còn phải thu 0, bảo hiểm còn phải thu 250.000. Kiểm tra: 650.000 = 400.000 + 250.000. Căn cứ chỉ cho phép trả phần người bệnh nên không thể tự dùng phần dư để giảm nghĩa vụ bảo hiểm, dù tổng bảng kê bằng khoản đến.

**Bài 2.** Ba chiều lần lượt là `DA_XAC_NHAN`, `RO_NGUOI_CHUA_RO_BANG_KE`, `CHUA_PHAN_BO`. Chưa phân bổ vẫn là 300.000, cả hai bảng kê chưa thay đổi. Giao nhân viên xác minh trong phạm vi được quyền, có mốc rà soát nội bộ; còn thiếu kết luận mục đích cho đúng bảng kê, phiên bản, bên chịu và số tiền. Biết người bệnh chưa đủ để chọn một trong hai đích.

**Bài 3.** Không chấp thuận đề nghị 400.000: vượt mức tối đa 300.000 chưa phân bổ ngay cả khi không có giữ chỗ khác; phiên bản bảng kê cũng không còn khớp. Đưa đề nghị về `CAN_XAC_MINH_LAI`, kiểm tra lại trạng thái nguồn, phân bổ hiện có, giữ chỗ nếu có, phiên bản và nghĩa vụ đúng bên, căn cứ và quyền duyệt. Nếu cần, lập phiên bản đề nghị mới theo căn cứ hiện hành, không tự duyệt 300.000 của đề nghị cũ. Khi chưa có quyết định mới, phân bổ hiệu lực vẫn 600.000, chưa phân bổ 300.000; 900.000 = 600.000 + 300.000.

**Bài 4.** Bảng số dư mong đợi:

| Mốc riêng của bài 4 | Khoản đến | Tổng phân bổ hiệu lực | Chưa phân bổ | Bằng chứng liên kết |
|---|---:|---:|---:|---|
| Trước đảo | 720.000 | 430.000 | 290.000 | Các dòng gốc, gồm `PB-SIM-SAI` 130.000 |
| Sau đảo được duyệt | 720.000 | 300.000 | 420.000 | Bản ghi đảo 130.000 liên kết `PB-SIM-SAI`, quyết định và lý do |
| Sau phân bổ mới hợp lệ | 720.000 | 480.000 | 240.000 | Dòng mới 180.000 liên kết D/v2, căn cứ và quyết định mới |

Sau phân bổ mới, D còn phải thu người bệnh 70.000 = 250.000 − 180.000; bảo hiểm còn 400.000. Giữ 240.000 chưa phân bổ với người phụ trách vì chưa có căn cứ cho phần này. Ba tiêu chí mẫu:

- **Given** người lập đề nghị mới cũng là người yêu cầu duyệt hoặc người duyệt ngoài phạm vi, **When** yêu cầu chấp thuận, **Then** không ghi hiệu lực 180.000, không thay số dư. Phân tách quyền phải được kiểm tra, không suy ra từ chức danh kỹ thuật.
- **Given** đảo 130.000 đã được duyệt và ghi nhận, **When** dựng lại lịch sử, **Then** thấy dòng gốc, lý do, người duyệt, bản ghi đảo và số trước/sau; khoản đến vẫn 720.000. Đảo phân bổ không tạo khoản đến hoặc chứng minh đã hoàn tiền.
- **Given** D/v2 còn hợp lệ, có căn cứ 180.000 đúng phần người bệnh và khả dụng 420.000, **When** người có quyền duyệt và ghi hiệu lực đề nghị mới, **Then** tổng phân bổ là 480.000, chưa phân bổ 240.000, phần bảo hiểm D không đổi. Mọi số đều khớp bất biến bảo toàn.

Nếu D đổi phiên bản trước lúc duyệt đề nghị mới, đề nghị cần xác minh lại; chưa ghi 180.000. Số dư lúc đó vẫn ở mốc sau đảo: 300.000 phân bổ hiệu lực và 420.000 chưa phân bổ. Không phục hồi dòng sai chỉ để khớp một đích mới bị từ chối.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một kết quả tìm kiếm duy nhất, trùng số tiền hoàn toàn, vẫn chưa đủ cho chấp thuận phân bổ?
2. Phân biệt hồ sơ người bệnh, lượt khám và bảng kê trong việc xác định đích của khoản đến. Hai lịch hẹn trùng nhau có làm phát sinh hai nghĩa vụ không?
3. Khi đề nghị đang giữ chỗ, số giữ chỗ thuộc “chưa phân bổ” hay “phân bổ hiệu lực”? Vì sao cần hiển thị cả số khả dụng?
4. Vì sao quản trị kỹ thuật không mặc nhiên được phê duyệt phân bổ và người tiếp nhận không được xem toàn bộ ứng viên?
5. Điều chỉnh kết quả chuyên môn có tự làm giảm phần bảo hiểm hoặc chứng minh khoản đến thuộc người bệnh đó không?
6. Nhật ký truy cập, lịch sử quyết định phân bổ và liên kết phiên bản/chứng cứ có thể thay thế hoàn toàn cho nhau không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Kết quả tìm kiếm chỉ thỏa một tiêu chí kỹ thuật, chưa xác nhận quan hệ người nộp với người bệnh, mục đích, phiên bản bảng kê hay phần bên chịu. Phải đủ các căn cứ này và qua phê duyệt đúng quyền mới ghi hiệu lực, không suy ra từ số lượng ứng viên.
2. Hồ sơ xác định chủ thể; lượt khám là một lần tiếp nhận; bảng kê ghi nghĩa vụ của các bên theo phiên bản. Đích phân bổ cần đúng chủ thể, bảng kê và bên chịu chứ không chỉ một lượt gần thời điểm nộp. Lịch hẹn trùng là vấn đề kế hoạch tiếp nhận, không tự chứng minh có thêm nghĩa vụ hoặc khoản thu.
3. Giữ chỗ còn nằm trong chưa phân bổ vì chưa có dòng hiệu lực. Số khả dụng loại trừ giữ chỗ của đề nghị còn hiệu lực khác để tránh hai đề nghị dùng chung một phần tiền; cộng giữ chỗ vào phân bổ sẽ làm đếm hai lần hoặc báo thanh toán quá sớm.
4. Quyền kỹ thuật phục vụ vận hành hệ thống, không thay quyết định nghiệp vụ. Người tiếp nhận chỉ cần trạng thái tối thiểu của lượt được phép; danh sách ứng viên có thể lộ thông tin của các chủ thể không liên quan. Từng thao tác phải được giới hạn theo nhiệm vụ và phạm vi.
5. Không. Phiên bản kết quả giữ quan hệ với bản trước trong quy trình kết quả; điều chỉnh nghĩa vụ cần căn cứ viện phí được phê duyệt riêng. Người xử lý khoản đến không cần đọc nội dung kết quả để đoán người hoặc suy ra nghĩa vụ mới.
6. Không. Nhật ký truy cập giúp biết ai đã xem hoặc tác động; lịch sử phân bổ giải thích số tiền và quyết định; liên kết phiên bản/chứng cứ giải thích dữ liệu nào được dùng làm căn cứ. Cần phối hợp các lớp này và giới hạn quyền xem, không coi một dòng nhật ký bảo mật là quyết định phân bổ hợp lệ.

</details>

## Checklist trước khi xuất bản

- [ ] Chỉ khoản được nguồn giả lập xác nhận mới tham gia đối chiếu; nhận lặp cùng sự kiện không tăng tổng khoản đến.
- [ ] Phân biệt rõ người nộp, hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định, kết quả và bảng kê, không dùng chúng thay thế nhau.
- [ ] Mỗi dòng phân bổ có đúng người bệnh, phiên bản bảng kê, bên chịu, chứng cứ và quyết định duyệt trong phạm vi.
- [ ] Tính riêng khoản đến, phân bổ hiệu lực, chưa phân bổ, giữ chỗ và số khả dụng; không đếm giữ chỗ hai lần.
- [ ] Kiểm tra lại phiên bản, số còn mở và quyền tại thời điểm duyệt; đề nghị cũ không tự có hiệu lực sau thay đổi.
- [ ] Nghiệm thu ca chính đúng 840.000 = 800.000 + 40.000; người bệnh A/B còn 0, bảo hiểm A/B còn 1.300.000 và C không đổi.
- [ ] Giữ hồ sơ có 40.000 chưa phân bổ ở trạng thái mở với người phụ trách, lý do và mốc rà soát; không xóa theo tuổi hồ sơ.
- [ ] Bản ghi đảo liên kết dòng gốc, quyết định và số trước/sau; không sửa đè, không coi đảo phân bổ là khoản đến mới hay đã hoàn tiền.
- [ ] Thử quyền người lập, người duyệt và người tiếp nhận; thông báo lỗi hoặc xác nhận không lộ bảng kê hay chứng cứ ngoài phạm vi.
- [ ] Các nhánh hủy dịch vụ, gộp hồ sơ và điều chỉnh kết quả giữ lịch sử, bàn giao đúng quy trình riêng; không tự đổi phần bên chịu.
- [ ] Bài tập độc lập có đáp án khớp dữ kiện; không cộng các nhánh ngoại lệ vào ca chính hoặc sử dụng dữ liệu, giao dịch thật.

## Tài liệu tham khảo

- [HL7 FHIR R4: PaymentReconciliation](https://hl7.org/fhir/R4/paymentreconciliation.html) mô tả chi tiết khoản thanh toán và các phần được phân bổ, chủ yếu trong bối cảnh đối chiếu khoản bên chi trả thanh toán cho cơ sở. Tài liệu giúp tham khảo cách tách khoản tổng và chi tiết; không phải quy định phân bổ khoản nộp của người bệnh trong bài này và không áp đặt các trạng thái giả lập ở trên.
- [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html) mô tả bản ghi sự kiện phục vụ nhật ký kiểm tra an ninh, gồm tác nhân, thời điểm, hành động và kết quả. Đây là tham khảo về truy vết, không thay thế các dòng phân bổ hoặc lịch sử điều chỉnh nghiệp vụ.
- [HL7 FHIR R4: Provenance](https://hl7.org/fhir/R4/provenance.html) dùng để tra cứu nguồn gốc, tác nhân và hoạt động tạo hoặc sửa một phiên bản dữ liệu. Tham khảo khi mô tả liên kết căn cứ, phiên bản đề nghị và dòng điều chỉnh; không đồng nhất Provenance với nhật ký truy cập hoặc một phê duyệt nghiệp vụ.

Các liên kết là bản R4 được chỉ rõ phiên bản để đối chiếu khái niệm. Bộ mã trạng thái, phân vai, công thức trong phạm vi giản lược và hạn rà soát cuối ca là thiết kế giả định của bài học, không tuyên bố là chuẩn FHIR hay quy định áp dụng tại mọi cơ sở.
