# Thực hành hủy dịch vụ giả lập đã thu đủ và đối chiếu số dư sau hoàn

> **Trọng tâm bài học:** đối chiếu một dịch vụ hành chính đã thu đủ qua từng mốc hủy và hoàn, đến mức từng bên chi trả và từng lần hoàn. **Nguyên tắc cốt lõi:** chỉ tính kết quả thành công duy nhất có liên kết đúng nguồn, tách trạng thái hủy khỏi trạng thái hoàn và chỉ đóng đối chiếu khi từng bên đều khớp, không chỉ khớp tổng.

## Mục tiêu học tập

- Truy vết một dòng dịch vụ từ yêu cầu, khoản thu gốc, chấp thuận hủy đến từng bản ghi hoàn giả lập.
- Tách trạng thái hủy dịch vụ khỏi trạng thái thực hiện hoàn và trạng thái đối chiếu.
- Tính phần phí được giữ, phần phải hoàn và số dư còn lại cho từng bên.
- Nhận biết chênh lệch tổng khớp nhưng phân bổ sai bên.
- Lập bằng chứng kiểm thử cho trường hợp hoàn một phần, trạng thái chưa rõ và thông báo lặp.

**Giới hạn mô phỏng:** Bài thực hành thuộc phạm vi vận hành nghiệp vụ cơ sở y tế. Toàn bộ mã định danh, bên thanh toán, chứng từ và số tiền dưới đây là dữ liệu mô phỏng. Dịch vụ được xét là **bản sao hành chính tùy chọn**, không phải hoạt động chăm sóc. Quyết định hủy, phân bổ phí giữ lại và người được nhận hoàn đã được cung cấp sẵn; bài học không xác định quyền được hủy, không phê duyệt hoàn và không thực hiện giao dịch thật.

## 1. Bối cảnh của bài thực hành

Một dịch vụ đã thu đủ có thể không còn khoản phải thu nhưng vẫn phát sinh khoản phải hoàn khi nhận được quyết định hủy hợp lệ trong bộ dữ liệu bài tập. Nếu chỉ nhìn nhãn “đã thanh toán” hoặc “đã hủy”, người phân tích sẽ bỏ sót nghĩa vụ hoàn còn mở, đặc biệt khi nhiều bên cùng chi trả.

Bài tập không nhắc lại phương pháp BA cơ bản. Trọng tâm là ranh giới đối tượng y tế, dấu vết chứng từ và số dư của đúng dịch vụ được hủy.

## 2. Phạm vi và quy ước của ca giả lập

### 2.1. Đối tượng nào đang được hủy?

Cơ sở giả lập có một yêu cầu cung cấp thêm bản sao hành chính. Bộ bài tập chỉ lưu mã gói bản sao, không chứa hồ sơ hoặc nội dung bản sao.

| Đối tượng | Mã giả lập | Ý nghĩa trong ca | Khi hủy dịch vụ bản sao |
|---|---|---|---|
| Hồ sơ người bệnh | NB-DEMO-011 | Mã chủ thể dùng liên kết dữ liệu | Giữ nguyên; không xóa hoặc gộp |
| Lịch hẹn | LH-DEMO-011 | Bản ghi lịch hẹn có sẵn trong dữ liệu | Không tự đổi trạng thái |
| Lượt khám | LK-DEMO-011 | Bản ghi lượt khám dùng làm ngữ cảnh liên kết | Không tự đóng hoặc hủy |
| Yêu cầu/chỉ định dịch vụ hành chính | DV-HC-011 | Đúng dòng bản sao tùy chọn được xét | Chuyển sang đã hủy theo đầu vào chấp thuận |
| Kết quả chuyên môn | Không có trong ca | Không phải đầu ra của dịch vụ này | Không tạo, sửa, phát hành hay xóa |
| Gói bản sao hành chính | BS-DEMO-011 | Đầu ra hành chính chưa bàn giao | Ghi nhận không bàn giao theo phạm vi hủy |

Từ “chỉ định” trong bài chỉ thể hiện dòng yêu cầu dịch vụ trên hệ thống giả lập, không phải chỉ định chuyên môn. Hủy DV-HC-011 không cho phép suy ra thay đổi nào đối với chăm sóc, hồ sơ, lịch hẹn, lượt khám hoặc kết quả.

### 2.2. Quy ước tiền và nguồn quyết định

- Đơn vị là **ĐVGL: đơn vị giá trị giả lập**, không quy đổi thành tiền thật.
- Giá ban đầu của DV-HC-011 là 900.000 ĐVGL, đã thu đủ.
- Có ba bên chi trả hư cấu: NB-A, QUY-B và TC-C. Đây chỉ là các nhãn kiểm thử; QUY-B không đại diện cho bảo hiểm hoặc một quyền lợi thật.
- Đầu vào CH-HUY-011 đã ở trạng thái được chấp thuận. Nó xác định đúng dòng hủy, phí giữ lại, phần hoàn từng bên và mã người nhận hoàn giả lập.
- Tổng phí giữ lại sau hủy là 90.000 ĐVGL; tổng phải hoàn là 810.000 ĐVGL.
- Không có thuế, giảm giá, đặt cọc, làm tròn, phí chuyển tiền, bù trừ dịch vụ khác hoặc thay đổi phân bổ trong ca này.
- Không có khoản hoàn nào trước mốc bắt đầu. Mọi khoản thu gốc đã được bộ dữ liệu đánh dấu thành công.
- Mọi tỷ lệ và số tiền là dữ kiện thiết kế bài tập, không phải chính sách phí hoặc hướng dẫn kế toán, pháp lý hay tài chính.

Người học **không tự suy ra** phí giữ lại từ lý do hủy. Không tính lại phần chia theo một quy tắc ngoài bộ đề. Nếu một dữ kiện đầu vào bị thiếu hoặc mâu thuẫn, kết quả đúng là ghi nhận chưa đủ căn cứ để đối chiếu, không tự bổ sung quyết định.

## 3. Bộ dữ liệu đầu vào

### 3.1. Khoản thu gốc và phân bổ sau hủy

Phiên bản phân bổ được cấp cho bài tập là PB-011-v1. Chỉ dùng phiên bản này.

| Bên chi trả | Mã khoản thu gốc | Đã thu P | Phí giữ lại F | Phải hoàn theo chấp thuận E = P − F | Người nhận hoàn giả lập |
|---|---|---:|---:|---:|---|
| NB-A | THU-011-A | 450.000 | 45.000 | 405.000 | NHAN-A |
| QUY-B | THU-011-B | 270.000 | 27.000 | 243.000 | NHAN-B |
| TC-C | THU-011-C | 180.000 | 18.000 | 162.000 | NHAN-C |
| **Tổng** | | **900.000** | **90.000** | **810.000** | |

Các mã NHAN-A, NHAN-B, NHAN-C là mã đích giả, không phải tài khoản, địa chỉ hay thông tin liên hệ. Không thu thập hoặc điền thông tin thanh toán thật.

Các phép kiểm tra đầu vào bắt buộc:

```text
450.000 + 270.000 + 180.000 = 900.000
405.000 + 243.000 + 162.000 = 810.000
900.000 − 810.000 = 90.000
```

Tỷ lệ thu của ba bên trong ca là 50% / 30% / 20%, nhưng đó không phải căn cứ để tự suy rộng sang ca khác. Số phân bổ tại PB-011-v1 là nguồn đối chiếu trực tiếp.

### 3.2. Dấu vết tối thiểu cần đọc

| Bản ghi | Nội dung cần cho bài tập |
|---|---|
| Dòng dịch vụ DV-HC-011 | Mã dịch vụ, phạm vi bản sao tùy chọn, trạng thái trước/sau hủy |
| Chấp thuận CH-HUY-011 | Mã dòng dịch vụ, trạng thái chấp thuận có sẵn, phiên bản phân bổ |
| Phân bổ PB-011-v1 | P, F, E của từng bên và mã người nhận giả lập |
| Khoản thu THU-011-* | Bên chi trả, số đã thu, trạng thái thành công, liên kết dòng dịch vụ |
| Yêu cầu hoàn HT-011-* | Bên được hoàn, số yêu cầu, khoản thu gốc, chấp thuận liên quan |
| Sự kiện mô phỏng | Mã sự kiện, mã lần hoàn, trạng thái, số đã xác nhận thành công |
| Biên bản đối chiếu | Mốc dữ liệu, số dư từng bên, chênh lệch và kết luận |

Không đọc nội dung hồ sơ người bệnh để giải thích việc hoàn. Mọi phép tính cần thiết đều nằm trong các bản ghi giả lập trên.

## 4. Đường đi nghiệp vụ cần mô hình hóa

```mermaid
flowchart TD
    A["Dòng hành chính đã thu đủ"] --> B["Nhận CH-HUY-011 đã chấp thuận"]
    B --> C{"Khớp mã dịch vụ và PB-011-v1?"}
    C -- "Không" --> X["Ghi ngoại lệ, chưa kết luận đối chiếu"]
    C -- "Có" --> D["Ghi trạng thái dịch vụ đã hủy"]
    D --> E["Ghi nhận phải hoàn theo từng bên"]
    E --> F["Đọc kết quả hoàn mô phỏng"]
    F --> G{"Có xác nhận thành công duy nhất?"}
    G -- "Chưa rõ hoặc chưa có" --> H["Giữ khoản phải hoàn còn mở"]
    G -- "Có" --> I["Cộng số đã hoàn đúng bên"]
    H --> J["Đối chiếu theo bên và tổng"]
    I --> J
    J --> K{"Tất cả số dư bằng 0 và đủ dấu vết?"}
    K -- "Không" --> L["Chưa hoàn tất đối chiếu"]
    K -- "Có" --> M["Hoàn tất đối chiếu của ca"]
```

Sơ đồ mô tả cách đọc và phân tích dữ liệu kiểm thử, không phải lệnh gửi hoàn. Chấp thuận hủy là đầu vào có sẵn, không phải bước người học tự thực hiện.

### 4.1. Ba trạng thái độc lập

| Trục trạng thái | Giá trị minh họa | Câu hỏi được trả lời |
|---|---|---|
| Dịch vụ | Chưa hủy / Đã hủy | Dòng dịch vụ có còn được cung cấp không? |
| Hoàn theo bên | Chưa xác nhận / Một phần / Đủ | Đã xác nhận trả lại bao nhiêu cho từng bên? |
| Đối chiếu | Chưa khớp / Đang chờ / Đã khớp | Số tiền và liên kết chứng từ có đầy đủ, nhất quán không? |

Một dòng có thể đồng thời là “Đã hủy”, “Hoàn một phần” và “Đang chờ đối chiếu”. Không dùng một nhãn “Hoàn tất” chung cho cả ba trục.

“Đã thu đủ” mô tả khoản thu trước hủy, không thay thế trạng thái cung cấp dịch vụ. Các nhãn trong bảng là quy ước riêng của mô hình bài tập, không phải bộ mã trạng thái của một chuẩn tích hợp.

## 5. Công thức đối chiếu theo từng bên

Tại một mốc dữ liệu, đặt:

- **P**: tổng đã thu thành công trước hủy của bên đó.
- **F**: phí giữ lại của bên đó theo PB-011-v1.
- **E**: phần phải hoàn đã được chấp thuận, E = P − F.
- **R**: tổng các lần hoàn đã xác nhận thành công, duy nhất, hợp lệ của bên đó.
- **N**: giá trị còn giữ sau các lần hoàn, N = P − R.
- **B**: số dư có dấu, B = F − N.

Cách đọc B trong bài:

| Giá trị B | Diễn giải trong ca |
|---|---|
| B < 0 | Còn giữ nhiều hơn phí được giữ; còn phải hoàn giá trị tuyệt đối của B |
| B = 0 | Phần giá trị còn giữ đúng bằng phí giữ lại của bên |
| B > 0 | Số còn giữ thấp hơn phí được giữ; phải kiểm tra chênh lệch, không tự thu thêm |

Để người dùng nghiệp vụ không phải đọc số âm, báo cáo có thể tách:

```text
Còn phải hoàn = max(N − F, 0)
Chênh thiếu so với phí giữ lại = max(F − N, 0)
```

Trong ca này không có khoản phải thu mới được chấp thuận. Vì vậy, B dương là **ngoại lệ đối chiếu**, không tự trở thành một yêu cầu thu tiền.

Các bất biến dùng kiểm thử:

```text
0 ≤ R ≤ E
P = F + E
P − R = F + (E − R)
Tổng số dư các bên = số dư toàn dịch vụ
```

Bất biến 0 ≤ R ≤ E là điều kiện dữ liệu hợp lệ của ca. Nếu bộ kiểm thử cố ý cung cấp dữ liệu vượt E, hệ thống phải nêu ngoại lệ thay vì che giấu bằng cách cắt số về E.

## 6. Sản phẩm mẫu: đối chiếu đầu-cuối theo các mốc dữ liệu

### 6.1. Mốc M0: đã thu đủ, chưa nhận đầu vào hủy

Tổng giá dịch vụ là 900.000 ĐVGL và tổng thu gốc là 900.000 ĐVGL. Khoản phải thu đối với giá trước hủy bằng 0. Chưa có CH-HUY-011 được đưa vào luồng phân tích nên chưa ghi nhận khoản phải hoàn của ca.

Không dùng phí giữ lại 90.000 ĐVGL để tính ngược M0. Mỗi mốc cần đúng dữ kiện có hiệu lực tại mốc đó.

### 6.2. Mốc M1: chấp thuận hủy đã có hiệu lực, chưa xác nhận hoàn

Sau khi tiếp nhận CH-HUY-011 và PB-011-v1:

- DV-HC-011 được ghi nhận đã hủy trong bộ dữ liệu.
- Phí giữ lại được xác định là 90.000 ĐVGL.
- Tổng R vẫn bằng 0.
- Tổng còn phải hoàn là 810.000 ĐVGL.
- Hồ sơ, lịch hẹn và lượt khám không bị đổi trạng thái theo.

| Bên | P | F | R | N = P − R | B = F − N | Còn phải hoàn |
|---|---:|---:|---:|---:|---:|---:|
| NB-A | 450.000 | 45.000 | 0 | 450.000 | −405.000 | 405.000 |
| QUY-B | 270.000 | 27.000 | 0 | 270.000 | −243.000 | 243.000 |
| TC-C | 180.000 | 18.000 | 0 | 180.000 | −162.000 | 162.000 |
| **Tổng** | **900.000** | **90.000** | **0** | **900.000** | **−810.000** | **810.000** |

“Đã thu đủ” ở M0 không làm mất nghĩa vụ hoàn vừa phát sinh ở M1.

### 6.3. Mốc M2: một bên đủ, một bên một phần, một bên chưa rõ

Bộ dữ liệu cung cấp các sự kiện sau. Chúng là kết quả mô phỏng để đọc, không phải yêu cầu thực hiện giao dịch.

| Mã sự kiện | Mã lần hoàn | Bên | Số tiền | Trạng thái tại M2 | Cách tính vào R |
|---|---|---|---:|---|---|
| EV-A-01 | HT-011-A1 | NB-A | 405.000 | Xác nhận thành công | Tính 405.000 |
| EV-B-01 | HT-011-B1 | QUY-B | 200.000 | Xác nhận thành công | Tính 200.000 |
| EV-C-01 | HT-011-C1 | TC-C | 162.000 | Đã ghi nhận yêu cầu, chưa có kết quả chắc chắn | Chưa tính |

Kết quả chưa rõ của HT-011-C1 không chứng minh tiền đã hoàn hoặc chưa hoàn trong một hệ thống thật. Trong mô hình bài tập, nó có nghĩa **chưa đủ bằng chứng để cộng vào R**; không kết luận thất bại và không sinh thêm lần hoàn.

| Bên | P | F | R được xác nhận | N = P − R | B = F − N | Còn phải hoàn |
|---|---:|---:|---:|---:|---:|---:|
| NB-A | 450.000 | 45.000 | 405.000 | 45.000 | 0 | 0 |
| QUY-B | 270.000 | 27.000 | 200.000 | 70.000 | −43.000 | 43.000 |
| TC-C | 180.000 | 18.000 | 0 | 180.000 | −162.000 | 162.000 |
| **Tổng** | **900.000** | **90.000** | **605.000** | **295.000** | **−205.000** | **205.000** |

Phép đối chiếu cần trình bày:

```text
Đã hoàn được xác nhận: 405.000 + 200.000 = 605.000
Còn phải hoàn: 43.000 + 162.000 = 205.000
Phải hoàn theo chấp thuận: 605.000 + 205.000 = 810.000
Giá trị còn giữ: 900.000 − 605.000 = 295.000
Giá trị còn giữ: 90.000 phí giữ lại + 205.000 còn phải hoàn = 295.000
```

295.000 ĐVGL không phải toàn bộ là phí được giữ. Tại M2, 205.000 ĐVGL trong số đó vẫn thuộc khoản phải hoàn đang mở.

### 6.4. Mốc M3: dữ liệu xác nhận hoàn đầy đủ

Bộ dữ liệu tiếp tục cung cấp:

| Mã sự kiện | Mã lần hoàn | Bên | Số tiền | Ý nghĩa |
|---|---|---|---:|---|
| EV-B-02 | HT-011-B2 | QUY-B | 43.000 | Một lần hoàn bổ sung riêng, xác nhận thành công |
| EV-C-02 | HT-011-C1 | TC-C | 162.000 | Xác nhận thành công cho đúng yêu cầu đang chờ ở M2 |
| EV-A-02 | HT-011-A1 | NB-A | 405.000 | Thông báo lặp của lần đã thành công, không phải khoản hoàn mới |

EV-C-01 và EV-C-02 là hai sự kiện của cùng một lần hoàn HT-011-C1. EV-A-01 và EV-A-02 cũng trỏ cùng HT-011-A1. Đếm theo thông báo sẽ làm sai số tiền; cần phân biệt **mã sự kiện** và **mã lần hoàn**.

| Bên | Phải hoàn E | Đã hoàn R | Giá trị còn giữ N | Phí giữ lại F | B | Còn phải hoàn |
|---|---:|---:|---:|---:|---:|---:|
| NB-A | 405.000 | 405.000 | 45.000 | 45.000 | 0 | 0 |
| QUY-B | 243.000 | 243.000 | 27.000 | 27.000 | 0 | 0 |
| TC-C | 162.000 | 162.000 | 18.000 | 18.000 | 0 | 0 |
| **Tổng** | **810.000** | **810.000** | **90.000** | **90.000** | **0** | **0** |

Kết luận M3: dịch vụ đã hủy; mỗi bên đã được xác nhận hoàn đủ theo bộ dữ liệu; giá trị còn giữ khớp phí giữ lại; khoản phải hoàn của ca bằng 0. Không diễn giải kết luận này thành xác nhận ngân hàng, nghĩa vụ thuế hoặc quyền lợi thật.

### 6.5. Lý do thiết kế và bộ tiêu chí nghiệm thu mẫu

Ba lựa chọn thiết kế giải thích bộ bảng M0–M3:

1. **Tách thu gốc khỏi phân bổ sau hủy:** giữ P nguyên vẹn và tham chiếu PB-011-v1 để tính F, E. Nhờ đó giải thích được vì sao khoản phải thu trước hủy bằng 0 nhưng sau hủy phát sinh khoản phải hoàn; không ghi đè lịch sử thu thành phí giữ lại.
2. **Tổng hợp theo lần hoàn, không theo số thông báo:** mã lần hoàn xác định một giá trị được tính, mã sự kiện giữ chứng cứ tiếp nhận và cập nhật trạng thái. Vì vậy hai sự kiện của HT-011-C1 bổ sung bằng chứng, còn EV-A-02 không tạo thêm 405.000 ĐVGL.
3. **Khóa đối chiếu theo dòng dịch vụ, bên và phiên bản phân bổ:** một tổng cân bằng không cho phép bù chéo số dư các bên. Mốc chốt ghi rõ tập sự kiện đã đọc để người kiểm tra tái lập cùng kết quả mà không cần xem nội dung hồ sơ.

Bộ tiêu chí dưới đây cùng các bảng M1–M3 và dòng dấu vết ở mục 7 tạo thành sản phẩm mẫu có thể kiểm thử; không phải cấu hình thực hiện hoàn:

| Mã | Given: dữ kiện có sẵn | When: thao tác phân tích | Then: đầu ra phải chứng minh |
|---|---|---|---|
| AC-01 | Đầu vào M1 khớp DV-HC-011, CH-HUY-011 và PB-011-v1; chưa có kết quả hoàn | Lập số dư theo bên | R tổng = 0; còn phải hoàn = 810.000; B tổng = −810.000; không đổi hồ sơ, lịch hẹn, lượt khám |
| AC-02 | Chỉ có EV-A-01, EV-B-01, EV-C-01 ở M2 | Chọn lần hoàn có xác nhận thành công | R tổng = 605.000; N tổng = 295.000; tách 90.000 phí giữ lại và 205.000 còn phải hoàn |
| AC-03 | Đã tính HT-011-A1 thành công tại M2 | Đọc EV-A-02 tại M3 | Giữ sự kiện mới trong dấu vết; R của NB-A vẫn 405.000, không cộng lần hai |
| AC-04 | HT-011-C1 ở M2 chưa có kết quả chắc chắn | Đọc EV-C-02 xác nhận cùng lần hoàn ở M3 | R của TC-C tăng từ 0 lên 162.000 đúng một lần; không tạo yêu cầu thay thế |
| AC-05 | Có toàn bộ sự kiện chuẩn M3 và liên kết nguồn hợp lệ | Kiểm tra từng bên trước tổng | R = E và B = 0 cho cả ba bên; R tổng = 810.000, N tổng = F tổng = 90.000; đối chiếu của ca khớp |
| AC-06 | Thiếu PB-011-v1, sai bên, sai mã dịch vụ hoặc hai xác nhận cùng mã lần hoàn có số tiền mâu thuẫn | Thử kết luận đối chiếu | Ghi ngoại lệ và nguồn cần kiểm tra, chưa đóng ca; không tự chọn số thuận lợi, sửa phí hoặc bù chéo |

**Nhánh ngoại lệ:** tại M2, trạng thái chưa rõ của C1 giữ phần TC-C mở, không suy thành thất bại. Nếu dữ liệu mới mâu thuẫn với một xác nhận cũ, giữ cả hai sự kiện, đánh dấu lần hoàn chưa đủ căn cứ để kết luận, bảo toàn mốc đối chiếu cũ và lập mốc kiểm tra mới. Không xóa sự kiện cũ, không âm thầm cộng hoặc chọn một giá trị để làm khớp.

## 7. Cấu trúc dấu vết để giải thích được số dư

Một báo cáo chỉ có ba tổng “thu 900.000, hoàn 810.000, còn 90.000” vẫn chưa đủ. Người đọc cần biết số tiền gắn với ai và với dòng nào.

Ví dụ một dòng đối chiếu ở M3:

```text
Mốc dữ liệu: M3
Dịch vụ: DV-HC-011
Chấp thuận đầu vào: CH-HUY-011
Phiên bản phân bổ: PB-011-v1
Bên: QUY-B
Khoản thu gốc: THU-011-B
Người nhận hoàn giả lập: NHAN-B
Phần phải hoàn: 243.000 ĐVGL
Các lần hoàn thành công:
  HT-011-B1: 200.000 ĐVGL
  HT-011-B2: 43.000 ĐVGL
Tổng đã hoàn: 243.000 ĐVGL
Giá trị còn giữ: 27.000 ĐVGL
Phí giữ lại: 27.000 ĐVGL
Số dư: 0
Kết luận: khớp trong phạm vi bộ dữ liệu
```

Các quan hệ cần truy ngược được:

1. Mỗi lần hoàn gắn với khoản thu gốc và đúng bên.
2. Khoản thu gốc và chấp thuận cùng trỏ DV-HC-011.
3. Phần phải hoàn lấy từ PB-011-v1, không lấy từ một bảng chưa rõ phiên bản.
4. Số đã hoàn chỉ gồm lần hoàn có xác nhận thành công duy nhất.
5. Mốc đối chiếu ghi rõ sự kiện nào đã được đưa vào.

Giữ lịch sử trước và sau hủy để giải thích chuyển động số dư. Không thay số thu gốc từ 900.000 xuống 90.000 để làm báo cáo khớp; cách đó xóa dấu vết 810.000 phải hoàn.

## 8. Quyền truy cập trong bài tập

Phân tách quyền là một phần của mô hình vận hành, kể cả khi mọi dữ liệu đều giả.

| Vai trò giả lập | Dữ liệu cần xem | Giới hạn trong bài |
|---|---|---|
| Nhân sự hành chính | Mã dòng dịch vụ, trạng thái hủy, tình trạng bàn giao bản sao | Không cần xem số phân bổ chi tiết bên khác hoặc kết quả chuyên môn |
| Nhân sự đối chiếu | Khoản thu, phân bổ từng bên, sự kiện hoàn, chấp thuận đầu vào | Không sửa chấp thuận hoặc nội dung hồ sơ |
| Người kiểm tra độc lập | Dấu vết liên kết, mốc chốt, bảng chênh lệch | Chỉ đọc; không tạo hoàn, không xác lập phí |
| Đại diện một bên giả lập | Phần thu, hoàn và số dư thuộc bên được phép xem | Không xem số tiền hoặc chứng từ của hai bên còn lại |

Đây là thiết kế quyền cho ca mô phỏng, không phải khẳng định cơ cấu bắt buộc của mọi cơ sở. Không cần đưa thông tin cá nhân thật vào ảnh chụp hoặc tệp minh chứng.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả | Cách sửa cụ thể |
|---|---|---|
| Đã hủy nên đánh dấu đã hoàn đủ | Nhầm trạng thái dịch vụ với chứng cứ hoàn, làm mất khoản còn mở | Tách ba trục trạng thái; giữ khoản phải hoàn mở cho đến khi đủ xác nhận |
| Lấy 295.000 ở M2 làm phí giữ lại | Trộn phí 90.000 với khoản phải hoàn 205.000 | Tách hai cấu phần, giữ bảng theo bên |
| Cộng EV-A-02 thêm lần nữa | Đếm thông báo thay vì lần hoàn; hai thông báo cùng HT-011-A1 gây nhân đôi R | Giữ cả hai sự kiện; tính HT-011-A1 một lần, R của NB-A vẫn là 405.000 |
| Xem EV-C-01 là thành công | Chỉ có trạng thái chờ; cộng vào R sẽ làm khoản còn mở biến mất sớm | Ghi rõ trạng thái chờ bằng chứng; R của TC-C tại M2 bằng 0 theo chứng cứ hiện có |
| Tạo một lần hoàn mới chỉ vì chưa rõ kết quả C1 | Có thể làm trùng nghĩa vụ đang được theo dõi | Ghi ngoại lệ chờ làm rõ trong môi trường mô phỏng |
| Hoàn đúng tổng nhưng sai bên | Tổng 810.000 che được chênh lệch giữa các bên | Không đóng đối chiếu nếu bất kỳ bên nào chưa khớp |
| Xóa khoản thu gốc sau hủy | Không còn cơ sở giải thích P, R và N | Giữ khoản thu gốc và liên kết lịch sử |
| Hủy cả lịch hẹn hoặc lượt khám | Mở rộng ngoài đúng dòng hành chính được chấp thuận | Báo lỗi phạm vi, không lan truyền thay đổi |
| Tự đổi phí giữ lại theo lý do hủy | Không có căn cứ trong đầu vào của bài | Giữ nguyên PB-011-v1 hoặc ghi thiếu/mâu thuẫn dữ liệu |
| Thấy B dương rồi tự thu bổ sung | Chưa có quyết định tạo khoản thu mới | Ghi chênh lệch, không phát sinh thu thật |

Mỗi ca lỗi là biến thể độc lập. Không cộng các biến thể lỗi vào sổ chuẩn M0–M3.

## Bài thực hành

Giải riêng từng bài dưới đây, không cộng dữ liệu giữa các bài hoặc vào sổ chuẩn M0–M3. Mọi giá trị vẫn là ĐVGL; quyết định hủy, phí giữ lại và người nhận đều là đầu vào giả lập có sẵn, không phải quyết định của người học.

### Bài 1: Dựng một dòng số dư

Một bộ kiểm thử độc lập chỉ xét QUY-B của DV-HC-011: P = 270.000 đã thu đủ phần trước hủy; CH-HUY-011 và PB-011-v1 xác định F = 27.000, người nhận NHAN-B. Tại mốc đang xét chỉ có HT-011-B1 thành công 200.000; không có lần hoàn khác.

Lập một dòng gồm bên, P, F, E, R, N, B và còn phải hoàn. Kết luận đã khớp theo bên hay còn mở, kèm một câu giải thích vì sao đã thu đủ trước hủy không đồng nghĩa đã đối chiếu xong sau hủy.

### Bài 2: Đọc sự kiện lặp

Trong bộ kiểm thử độc lập này, NB-A có P = 450.000, F = 45.000, E = 405.000 và người nhận NHAN-A theo chấp thuận giả lập. Chỉ có EV-A-01 và EV-A-02, đều xác nhận thành công 405.000 cho cùng mã lần hoàn HT-011-A1, khoản thu THU-011-A và DV-HC-011. Hãy xác định:

1. R của NB-A có tăng khi nhận sự kiện thứ hai không? Tính N và B hợp lệ.
2. Cần giữ hai sự kiện trong dấu vết như thế nào để không mất lịch sử?
3. Điều kiện nào trong bảng số dư bị vi phạm nếu cộng thêm 405.000?

Không đề xuất sửa hoặc xóa khoản thu gốc.

### Bài 3: Tổng khớp nhưng sai bên

Một biến thể độc lập có cùng phân bổ đã chấp thuận: NB-A có P/F/E = 450.000/45.000/405.000, QUY-B = 270.000/27.000/243.000, TC-C = 180.000/18.000/162.000; các mã nhận tương ứng là NHAN-A/B/C. Báo cáo cuối đưa ra:

| Bên | R bị ghi nhận trong biến thể |
|---|---:|
| NB-A | 415.000 |
| QUY-B | 233.000 |
| TC-C | 162.000 |
| **Tổng** | **810.000** |

Tính B của từng bên. Giải thích vì sao chưa được kết luận đối chiếu xong dù tổng đã hoàn bằng 810.000. Không tự chuyển 10.000 giữa các bên hoặc tự thu bổ sung.

### Bài 4: Thiếu nguồn phân bổ

Một bộ kiểm thử chỉ còn “DV-HC-011 đã hủy, đã thu 900.000, đã hoàn 810.000” nhưng thiếu PB-011-v1 và các mã lần hoàn. Hãy nêu các kết luận chưa thể chứng minh và thiết kế danh sách trường tối thiểu cần được cung cấp lại từ bộ giả lập, không lấy dữ liệu thật. Viết ba tiêu chí Given–When–Then để kiểm tra thiếu phân bổ, đủ bằng chứng theo bên và quyền xem báo cáo của đại diện một bên. Không lấy số ở ca chuẩn để tự điền nguồn còn thiếu.

## Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4 sau khi tự giải</summary>

**Bài 1**

| Bên | P | F | E = P − F | R | N = P − R | B = F − N | Còn phải hoàn |
|---|---:|---:|---:|---:|---:|---:|---:|
| QUY-B | 270.000 | 27.000 | 243.000 | 200.000 | 70.000 | −43.000 | 43.000 |

Khoản theo bên còn mở 43.000 vì chỉ có chứng cứ hoàn 200.000 trên phần phải hoàn 243.000. Trước hủy, số thu bằng phần giá dịch vụ của QUY-B; sau hủy, nguồn đã chấp thuận chỉ cho giữ 27.000, nên phần còn giữ vượt mức này phải được theo dõi là khoản phải hoàn, không phải phí mới.

**Bài 2**

- R của NB-A không tăng: vẫn 405.000; N = 45.000, B = 0 vì chỉ có một lần hoàn thành công duy nhất.
- Giữ cả hai sự kiện với quan hệ cùng trỏ HT-011-A1; tổng hợp giá trị thành công của lần hoàn đúng một lần.
- Nếu cộng thêm 405.000 thì R của NB-A thành 810.000, lớn hơn E = 405.000. N của NB-A thành −360.000 và B thành 405.000. Đây là dữ liệu sai/đếm lặp, không phải căn cứ yêu cầu bên đó nộp thêm tiền.

**Bài 3**

- NB-A: N = 450.000 − 415.000 = 35.000; B = 45.000 − 35.000 = 10.000. Số hoàn vượt E của bên này 10.000.
- QUY-B: N = 270.000 − 233.000 = 37.000; B = 27.000 − 37.000 = −10.000. Còn phải hoàn theo phân bổ 10.000.
- TC-C: N = 18.000; B = 0.
- Tổng B bằng 0 nhưng hai bên chưa khớp. Phải ghi nhận hai chênh lệch và kiểm tra dữ liệu giả lập; không được bù chéo để đánh dấu hoàn tất.

**Bài 4**

Chưa chứng minh được phần mỗi bên chịu, phí giữ lại có căn cứ, người nhận tương ứng, tính duy nhất của từng lần hoàn hoặc việc hoàn có đúng dòng dịch vụ không. Ba tổng chỉ đủ kiểm tra một phép trừ tổng quát, chưa đủ đối chiếu theo bên.

Danh sách cần cấp lại: mã dòng dịch vụ; mã và trạng thái chấp thuận hủy; phiên bản phân bổ; từng bên, P, F, E và mã người nhận giả lập; mã thu gốc cùng trạng thái; mã lần hoàn, số tiền và trạng thái; mã sự kiện kèm mốc tiếp nhận; tập sự kiện thuộc mốc đối chiếu; phạm vi quyền của người đọc. Đây là yêu cầu phục hồi bộ dữ liệu, không phải suy đoán giá trị thiếu.

- **GWT-1:** Given thiếu phân bổ đã chấp thuận; When lập báo cáo từ ba tổng; Then kết luận chưa đủ căn cứ theo bên và chỉ rõ phiên bản cần cấp lại. Không suy ra F của từng bên từ tổng 90.000.
- **GWT-2:** Given đã cấp đủ liên kết nguồn và các lần hoàn thành công duy nhất; When kiểm tra từng bên; Then chỉ đánh dấu khớp nếu từng R = E, B = 0 và toàn bộ liên kết hợp lệ. Tổng khớp riêng lẻ chưa đủ.
- **GWT-3:** Given đại diện chỉ được xem QUY-B; When mở báo cáo; Then chỉ hiện chứng từ, số dư của QUY-B và không hiện số liệu NB-A, TC-C hoặc tổng cho phép suy ngược phần của bên khác. Phạm vi quyền quyết định dữ liệu hiển thị, không phải vai trò đọc báo cáo nói chung.

</details>

## Câu hỏi tự kiểm tra

1. Hồ sơ người bệnh, lịch hẹn, lượt khám, yêu cầu dịch vụ và kết quả có cùng vòng đời khi hủy DV-HC-011 không? Vì sao?
2. E, R và N trả lời ba câu hỏi khác nhau nào? Vì sao N không luôn bằng phí giữ lại?
3. Một mã sự kiện mới có luôn biểu thị một khoản hoàn mới không? Khóa tổng hợp có vai trò gì?
4. Vì sao kết quả hoàn chưa rõ không được tự coi là thành công hoặc thất bại?
5. Khi tổng B bằng 0 nhưng một bên B dương và bên khác B âm, điều kiện đóng đối chiếu nào còn thiếu?
6. Ai được xem phần viện phí giả lập của cả ba bên để đối chiếu, và ai chỉ được xem phần của mình? Có cần mở nội dung hồ sơ để tính số dư không?

<details>
<summary>Mở đáp án câu hỏi tự kiểm tra 1–6</summary>

1. **Không.** Chấp thuận chỉ trỏ đến dòng bản sao hành chính tùy chọn DV-HC-011. Các đối tượng liên kết là ngữ cảnh, không phải đối tượng bị hủy; kết quả chuyên môn không có trong ca và không được tạo hay sửa.
2. **E là phần phải hoàn đã chấp thuận, R là phần đã có chứng cứ thành công duy nhất, N là giá trị còn giữ P − R.** Khi hoàn chưa đủ, N chứa cả F và phần E − R còn mở; ở M2, N tổng 295.000 gồm 90.000 và 205.000 nên không thể gọi toàn bộ là phí giữ lại.
3. **Không.** Mã sự kiện phân biệt các thông báo, còn khóa tổng hợp trong ca gắn mã lần hoàn với đúng thu gốc, dịch vụ và bên. EV-A-02 vẫn thuộc HT-011-A1, nên giữ dấu vết nhưng không tăng R; nếu cùng khóa mà dữ liệu mâu thuẫn thì ghi ngoại lệ thay vì chọn tùy ý.
4. **Vì thiếu chứng cứ kết quả.** Mô hình chỉ cho cộng vào R sau xác nhận thành công; chưa rõ không chứng minh thất bại để sinh yêu cầu khác. Giữ khoản đang chờ và liên kết đúng yêu cầu cũ để tránh đếm hoặc theo dõi trùng.
5. **Thiếu điều kiện khớp từng bên.** B dương và B âm có thể triệt tiêu ở tổng nhưng che chênh lệch phân bổ; cần ghi riêng từng ngoại lệ và kiểm tra nguồn, không tự bù chéo, thu thêm hoặc tạo hoàn.
6. **Nhân sự đối chiếu và người kiểm tra độc lập có phạm vi đọc phù hợp mới xem phần cần thiết của cả ba bên.** Người kiểm tra chỉ đọc; đại diện một bên chỉ thấy phần thuộc bên được phép xem. Phép tính dùng thu, phân bổ và sự kiện giả lập, không cần nội dung hồ sơ hoặc kết quả chuyên môn.

</details>

## Sản phẩm cần nộp và điều kiện kết thúc ca

Người học nộp:

1. Bảng đầu vào có mã dòng dịch vụ, chấp thuận và phiên bản phân bổ.
2. Bảng số dư M1, M2, M3 cho từng bên và toàn dịch vụ.
3. Danh sách lần hoàn được tính vào R cùng các sự kiện làm bằng chứng.
4. Một báo cáo biến thể sai bên với kết luận không khớp.
5. Ghi chú quyền xem dữ liệu và các đối tượng nằm ngoài phạm vi hủy.

Ca chuẩn chỉ được kết luận hoàn tất khi **đồng thời**:

- Dịch vụ hành chính đúng phạm vi đã được ghi nhận hủy theo đầu vào có sẵn.
- Phí giữ lại của từng bên khớp PB-011-v1.
- R của từng bên bằng E, không chỉ khớp tổng.
- Mọi B đều bằng 0; không còn khoản phải hoàn chưa xác nhận.
- Không có thông báo lặp bị tính thành một lần hoàn mới.
- Các liên kết thu gốc, chấp thuận, phân bổ và hoàn đều truy được.
- Hồ sơ, lịch hẹn, lượt khám và kết quả chuyên môn không bị thay đổi ngoài phạm vi.

Kết quả của bài là một bộ bằng chứng đối chiếu **trong môi trường học tập**, không phải lệnh hủy, phê duyệt phí, yêu cầu thanh toán hay chứng nhận đã hoàn tiền ngoài đời.

## Checklist nghiệm thu

- [ ] Xác nhận dòng bị hủy chỉ là bản sao hành chính tùy chọn DV-HC-011; không có thao tác chăm sóc hoặc thay đổi đối tượng liên kết.
- [ ] Đối chiếu đủ CH-HUY-011, PB-011-v1, thu gốc và mã người nhận giả lập của đúng từng bên; thiếu hoặc mâu thuẫn thì ghi ngoại lệ.
- [ ] Kiểm tra đầu vào tổng P = 900.000, F = 90.000, E = 810.000 và P = F + E cho từng bên, không suy thêm phí hay quyền lợi ngoài đề.
- [ ] Giữ riêng ba trục dịch vụ, hoàn theo bên và đối chiếu; không dùng nhãn “đã hủy” làm chứng cứ hoàn.
- [ ] Tái lập M2 với R = 605.000, N = 295.000 và còn phải hoàn 205.000; tách đúng phí giữ lại 90.000.
- [ ] Giữ EV-A-01 và EV-A-02 nhưng chỉ tính HT-011-A1 một lần; trạng thái chưa rõ của C1 không được cộng trước xác nhận.
- [ ] Kiểm tra M3 có R = E và B = 0 cho từng bên, tổng R = 810.000 và N = 90.000; không chỉ so tổng.
- [ ] Chạy biến thể sai bên và thiếu nguồn: phải có kết luận chưa khớp hoặc chưa đủ căn cứ, không tự bù chéo hay điền nguồn thiếu.
- [ ] Ghi mốc chốt, tập sự kiện, liên kết thu gốc–chấp thuận–phân bổ–lần hoàn; bảo toàn lịch sử trước/sau hủy và sự kiện mâu thuẫn.
- [ ] Kiểm thử quyền đọc: đại diện một bên không thấy chứng từ hoặc số liệu suy ngược bên khác; sản phẩm chỉ chứa mã và ĐVGL, không có tài khoản hay hồ sơ thật.

## Tài liệu tham khảo

Các nguồn dưới đây được dùng để tra cứu mô hình thông tin và dấu vết vận hành, không xác lập quyền hủy, phí giữ lại hay người nhận hoàn. Bài dùng mô hình nghiệp vụ riêng; không tuyên bố các mã và trạng thái giả lập tuân thủ FHIR, cũng không ánh xạ việc hủy dịch vụ thành hủy hóa đơn hoặc hoàn thành giao dịch.

1. [HL7 FHIR R4, Invoice: Scope and Usage; Boundaries and Relationships](https://hl7.org/fhir/R4/invoice.html): Tra cứu cấu trúc hóa đơn với các dòng hàng/dịch vụ và quan hệ đến dữ liệu tính phí; dùng khi kiểm tra liên kết dòng dịch vụ với chứng từ, không dùng để tự xác định phí sau hủy.
2. [HL7 FHIR R4, PaymentReconciliation: Scope and Usage; Resource Content](https://hl7.org/fhir/R4/paymentreconciliation.html): Tra cứu cách liên kết khoản thanh toán với các chi tiết phân bổ và mã tham chiếu phục vụ đối chiếu. Phạm vi nguồn chủ yếu là thanh toán tổng hợp của bên chi trả, không phải đặc tả quy trình hoàn đa bên của bài tập.
3. [HL7 FHIR R4, AuditEvent: Background and Context](https://hl7.org/fhir/R4/auditevent.html): Tra cứu dấu vết sự kiện, chủ thể, thời điểm ghi và giới hạn truy cập nhật ký; hỗ trợ phân biệt nhiều bản ghi sự kiện với một hành động nghiệp vụ. Nguồn về nhật ký an toàn thông tin này không thay thế chứng từ hoặc bằng chứng thành công của từng lần hoàn.
