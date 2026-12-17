# Thực hành dựng quan hệ định danh cho đơn nhiều kiện giao nhiều lần

> **Trọng tâm bài học:** Dựng bộ quan hệ từ dòng đơn đến kiện, vận đơn, từng lần giao và chứng cứ để trả lời đúng phần hàng nào đã hoàn tất tại một mốc chốt. **Nguyên tắc cốt lõi:** Định danh phải bền qua đổi nhãn và đồng bộ lại; không để số bản tin, trạng thái tổng hoặc COD kế hoạch thay cho kết quả thực tế đúng phạm vi.

## Mục tiêu học tập

- Dựng bảng liên kết đủ để truy từ một đơn nhiều kho xuất đến từng kiện và vận đơn.
- Tính riêng số lần giao, số chi tiết lần giao–kiện và kết quả từng kiện từ cùng một nhật ký.
- Phân giải mã có bên cấp, tài khoản và hiệu lực, giữ dấu vết khi nhãn thay đổi.
- Xử lý bản tin trùng, xung đột hoặc đến muộn mà không nhân bản hàng, lần giao và tiền.
- Lập báo cáo hàng–POD–COD tại mốc chốt và tiêu chí nghiệm thu cho phần việc còn mở.

Một khách hỏi “đơn của tôi đã giao chưa?” nhưng nhật ký chỉ có các dòng quét của từng kiện, nhiều mã vận đơn và vài lần nhân viên đến giao. Bài thực hành này yêu cầu dựng một bộ quan hệ đủ rõ để trả lời câu hỏi đó mà không đánh dấu hoàn tất phần hàng chưa giao, không đếm lại bản tin do mất mạng và không ghi thu COD hai lần.

Các mã, tổ chức, thời điểm, số tiền và chính sách dưới đây là dữ liệu học tập giả định. Mục tiêu là tạo được **bộ bảng định danh, bảng kết quả theo thời điểm và quy tắc nghiệm thu** có thể đối chiếu với nhật ký quét, POD và bảng kê nộp tiền. Đây không phải quy trình pháp lý hay điều kiện dịch vụ chung của mọi hãng vận chuyển.

## 1. Đề bài và ranh giới phải giữ

Cửa hàng `CH-17` tạo đơn `DH-0620` cho người nhận `NN-08`. Hàng được xuất từ hai kho và đi theo hai vận đơn trong cùng một dịch vụ giao có thu hộ. Cửa hàng cho phép giao một phần **theo kiện nguyên vẹn**; nhân viên giao không được mở kiện để chia món. Phí vận chuyển do cửa hàng thanh toán riêng, không thuộc số tiền COD của bài.

Đơn có ba dòng hàng:

| Dòng đơn | Mã hàng nội bộ | Số lượng | Đơn giá dùng tính COD | Thành tiền |
|---|---|---:|---:|---:|
| `D1` | `SP-A` | 2 chiếc | 150.000 đồng/chiếc | 300.000 đồng |
| `D2` | `SP-B` | 1 chiếc | 250.000 đồng/chiếc | 250.000 đồng |
| `D3` | `SP-C` | 2 chiếc | 100.000 đồng/chiếc | 200.000 đồng |
| **Tổng** | Ba loại hàng | **5 chiếc** | Không cộng đơn giá | **750.000 đồng** |

Kho `WH-HN` đóng `K-01` chứa toàn bộ D1 và `K-02` chứa toàn bộ D2. Kho `WH-BN` đóng `K-03` chứa toàn bộ D3. Trong tình huống này không có hàng thay thế, chiết khấu, trả trước, phụ phí thu từ khách hoặc thay đổi nội dung kiện. Cấu hình đã được chủ hàng chấp nhận phân bổ COD cho K-01 là 300.000 đồng, K-02 là 250.000 đồng, K-03 là 200.000 đồng.

Đơn vị vận chuyển `VC-A` quản lý hai vận đơn nội bộ:

- `VD-01`: nhận K-01 và K-02 tại WH-HN.
- `VD-02`: nhận K-03 tại WH-BN; nhà thầu `NT-B` thực hiện chặng giao cuối theo nhiệm vụ được VC-A giao.

Việc giao nhiệm vụ cho NT-B chưa chứng minh NT-B đã nhận giữ K-03. Cần một xác nhận bàn giao vật lý riêng. Đơn `DH-0620` là yêu cầu thương mại; các vận đơn xác định phạm vi dịch vụ vận chuyển; kiện là đối tượng vật lý; lần giao là lượt thực hiện có phạm vi kiện cụ thể. Không dùng bốn tên gọi này thay cho nhau.

**Mốc chốt báo cáo:** 17:10 ngày 16/04/2026, múi giờ UTC+07:00. Báo cáo chỉ dùng sự kiện đã được hệ thống tiếp nhận đến mốc này và phải phân biệt với kết quả biết được về sau. Ngày 15/04 gọi là ngày 1, ngày 16/04 là ngày 2, ngày 17/04 là ngày 3 trong các bảng tiếp theo.

## 2. Đầu ra người học phải dựng

Hãy dựng một bộ hồ sơ gồm các phần sau, không chỉ một hình sơ đồ:

1. **Danh mục đối tượng và mã:** phân biệt khóa nội bộ với mã do khách hàng, đối tác và thiết bị phát hành; ghi rõ phạm vi duy nhất.
2. **Quan hệ nội dung hàng:** từ dòng đơn đến lượng trong từng kiện, kho xuất và phạm vi vận đơn.
3. **Quan hệ lần giao–kiện:** mỗi dòng chỉ ra một kiện thuộc một lần giao, kết quả và căn cứ của kết quả đó.
4. **Chuỗi bàn giao và tiền:** xác định bên nhận giữ theo bằng chứng, khoản thu thực tế và khoản nộp đối chiếu được.
5. **Bảng kết quả tại mốc chốt:** ở cấp kiện, vận đơn và đơn; chỉ rõ những phần việc còn mở.
6. **Các điều kiện nghiệm thu:** dựa trên dữ kiện trùng, muộn, giao một phần, đổi nhãn và thiếu nộp tiền.

Chưa cần thiết kế giao diện, API hay cơ sở dữ liệu vật lý. Có thể dùng bảng tính hoặc giấy, miễn mỗi kết luận lần ngược được về đúng đối tượng và bằng chứng. Các bảng lời giải bên dưới là mô hình phân tích khả dụng cho chính tình huống, không phải schema bắt buộc của ngành.

## 3. Tập dữ kiện để tự giải

### 3.1. Mã hiển thị không đồng nhất với đối tượng

Khách hàng gửi tham chiếu đơn là `000620` trong phạm vi tài khoản CH-17. Mã nội bộ của đơn vẫn là DH-0620. VC-A cấp mã hiển thị `A-701` cho VD-01 và `A-702` cho VD-02. NT-B cấp mã đối tác `00083` cho phần công việc tương ứng VD-02 trong tài khoản tích hợp của VC-A tại NT-B.

Lúc 09:00 ngày 2, nhãn A-702 trên K-03 bị mờ. Sau khi đối chiếu mã kiện và biên bản, người có quyền duyệt cho in thay nhãn `A-702-R`. Đây là **đổi nhãn của cùng phạm vi vận đơn VD-02**, không tạo kiện mới, vận đơn mới hay nghĩa vụ thu mới. Nhãn cũ không còn là nhãn để tiếp tục điều phối, nhưng phải tra cứu được lịch sử. Chính sách bài không cho phép cấp hai mã nhãn này cho một vận đơn khác.

Mọi mã chứa số 0 đầu được giữ dưới dạng chuỗi. Chưa có bằng chứng cho phép coi `00083`, `83` hay tham chiếu `000620` là cùng một mã ở các hệ thống khác nhau. Không dùng phép bỏ số 0, đoán theo vài ký tự cuối hoặc khớp gần đúng để đổi trạng thái hàng.

### 3.2. Bàn giao và phạm vi lần giao

| Mã hồ sơ | Thời điểm nghiệp vụ | Nội dung xác nhận |
|---|---|---|
| `BG-01` | Ngày 1, 08:00 | WH-HN và nhân viên lấy của VC-A xác nhận nhận đủ K-01, K-02 |
| `BG-02` | Ngày 1, 08:20 | WH-BN và nhân viên lấy của VC-A xác nhận nhận K-03 |
| `BG-03` | Ngày 1, 11:30 | Điểm phát HN của VC-A nhận đủ K-01, K-02 |
| `BG-04` | Ngày 1, 12:00 | NT-B xác nhận nhận giữ K-03 từ VC-A, không có bảo lưu tình trạng |
| `LG-01` | Ngày 1, 13:00 mở lần | VC-A thực hiện một lượt đến NN-08, phạm vi K-01 và K-02 |
| `LG-02` | Ngày 2, 10:00 mở lần | VC-A giao lại K-02 theo hẹn đã được chấp nhận |
| `LG-03` | Ngày 1, 15:00 mở lần | NT-B thực hiện một lượt đến NN-08, chỉ K-03 |
| `LG-04` | Ngày 2, 14:00 mở lần | NT-B giao lại K-03, không ghép thêm kiện khác |

Trong quy ước tình huống, một lần giao là một lượt thực hiện đã được giao việc và có thể gồm nhiều kiện. Một lượt thất bại vẫn là một lần giao có kết quả. Việc gửi lại thông điệp không phải mở một lượt mới. Mã lần giao phải được thống nhất với đơn vị thực hiện; không lấy số lượt quét hoặc số kiện làm số lần giao.

### 3.3. Nhật ký kết quả và đồng bộ

Các cột “xảy ra” và “tiếp nhận” đều theo UTC+07:00. Một dòng có thể đến sau dòng xảy ra muộn hơn. Cột bên phát hành là phạm vi cần dùng cùng mã sự kiện trong bài.

| Bên phát hành / mã sự kiện | Xảy ra | Hệ thống tiếp nhận | Dữ kiện nghiệp vụ |
|---|---|---|---|
| `VC-A / EV-01` | Ngày 1, 13:00 | Ngày 1, 16:10 | Mở LG-01, phạm vi K-01 và K-02; thiết bị mất mạng khi bắt đầu |
| `VC-A / EV-02` | Ngày 1, 13:30 | Ngày 1, 16:00 | LG-01: NN-08 nhận K-01, POD-01 hợp lệ; thu THU-01 là 300.000 đồng |
| `VC-A / EV-03` | Ngày 1, 13:35 | Ngày 1, 16:01 | LG-01: chưa giao K-02 do khách chưa bố trí nhận; không thu tiền cho K-02 |
| `VC-A / EV-02` gửi lại | Ngày 1, 13:30 | Ngày 1, 16:05 | Nội dung giống hệt EV-02; cùng bên phát hành, cùng mã sự kiện |
| `NT-B / EV-01` | Ngày 1, 15:30 | Ngày 1, 15:35 | LG-03: K-03 chưa giao vì người nhận vắng; không có khoản thu |
| `VC-A / EV-04` | Ngày 2, 10:30 | Ngày 2, 10:32 | LG-02: NN-08 nhận K-02, POD-02 hợp lệ; thu THU-02 là 250.000 đồng |
| `NT-B / EV-02` | Ngày 2, 14:30 | Ngày 2, 14:31 | LG-04: NN-08 từ chối K-03; không nhận hàng, không trả tiền |
| `VC-A / EV-05` | Ngày 2, 15:00 | Ngày 2, 15:01 | Chủ hàng duyệt yêu cầu hoàn RH-01 cho K-03; NT-B còn giữ kiện |
| `NT-B / EV-03` | Ngày 2, 16:00 | Ngày 2, 16:02 | NT-B bàn giao K-03 vào chặng hoàn, có BG-H01; chưa có xác nhận chủ hàng nhận hoàn |
| `QUY-HN / EV-01` | Ngày 2, 17:00 | Ngày 2, 17:02 | Quỹ thực nhận bảng kê BK-01: 540.000 đồng cho THU-01 và THU-02 |
| `VC-A / EV-06` | Ngày 2, 10:00 | Ngày 2, 17:05 | Bản ghi mở LG-02 tới muộn; không phải một lần giao khác |
| `KHO-HOAN / EV-01` | Ngày 3, 09:00 | Ngày 3, 09:05 | Chủ hàng nhận hoàn K-03 theo POD-H01, đúng kiện và tình trạng đã ghi |
| `QUY-HN / EV-02` | Ngày 3, 10:00 | Ngày 3, 10:01 | Quỹ nhận bổ sung BK-02 là 10.000 đồng, liên kết chênh lệch của BK-01 |

Nhật ký là tập dữ kiện đã được chấp nhận cho bài tập. Không được suy rằng một bản tin từ NT-B mang EV-01 là bản gửi lại EV-01 của VC-A. Trong thực tế, phạm vi duy nhất của mã sự kiện phải được xác nhận qua hợp đồng tích hợp; quy ước ghép bên phát hành với mã ở đây không thay thế mọi chuẩn sự kiện bên ngoài.

POD-01 chỉ chứng minh nhận K-01 trong LG-01. POD-02 chỉ chứng minh nhận K-02 trong LG-02. Không có POD giao thành công cho K-03. RH-01 là quyết định hoàn, BG-H01 là bàn giao chặng hoàn và POD-H01 là xác nhận nhận hoàn: ba chứng cứ khác nhau, không thể thay thế nhau.

## 4. Sản phẩm mẫu: bộ hồ sơ định danh và quan hệ

### 4.1. Chọn khóa cho đúng loại đối tượng

Có thể dùng chính các mã nội bộ đã nêu làm khóa của mô hình bài tập, với điều kiện ghi rõ rằng từng loại có không gian mã riêng. Trong hệ thống thực, khóa ổn định có thể là mã kỹ thuật khác với chuỗi người vận hành nhìn thấy. Điều quan trọng là không thay một đối tượng chỉ vì thay nhãn hiển thị.

| Đối tượng | Khóa trong bài | Phạm vi và quan hệ cần lưu | Không được dùng thay |
|---|---|---|---|
| Đơn hàng | DH-0620 | Thuộc CH-17; tham chiếu khách là chuỗi 000620 | Vận đơn A-701, số điện thoại người nhận |
| Dòng đơn | DH-0620 + D1/D2/D3 | Mỗi dòng có mã hàng, lượng và đơn vị tính | Mã kiện hoặc một lượt đọc mã |
| Kiện | K-01/K-02/K-03 | Đơn vị vật lý; liên kết lượng dòng hàng đã đóng | Đơn hàng, lần giao, nhãn vận đơn |
| Vận đơn | VD-01/VD-02 | Nhóm phạm vi dịch vụ gắn đúng tập kiện theo hiệu lực | Một kiện hoặc một lần đến giao |
| Lần giao | LG-01 đến LG-04 | Có bên thực hiện, thời điểm, phạm vi kiện | Mã sự kiện, số bản gửi hoặc lịch hẹn chưa thực hiện |
| Chi tiết lần giao | Lần giao + kiện | Kết quả riêng của từng kiện trong lượt | Trạng thái chung của cả vận đơn |
| Chứng cứ | POD-01/POD-02, BG-01 và các mã tương ứng | Loại chứng cứ, người xác nhận, phạm vi đối tượng và lần việc | Câu ghi chú không có phạm vi |
| Khoản thu | THU-01/THU-02 | Số tiền thực thu, người thu, kiện và lần giao tạo khoản | COD dự kiến hoặc tiền quỹ đã nhận |
| Bảng kê nộp | BK-01/BK-02 | Phạm vi đối chiếu khoản thu, số tiền giao/nhận và xác nhận quỹ | Kết quả đã giao hoặc tiền đã chuyển chủ hàng |
| Yêu cầu hoàn | RH-01 | Quyết định và phạm vi K-03; nối chứng cứ chặng/nhận hoàn | POD giao khách hoặc một lần giao thứ năm |

Một mã có thể có nhiều lần in hoặc nhiều bản tin liên quan nhưng vẫn chỉ một đối tượng. Ngược lại, hai tổ chức có thể cùng phát hành chuỗi `EV-01` mà không cùng chỉ một sự kiện. Trong màn hình tra cứu và file bàn giao, cần truyền cả loại đối tượng và phạm vi cấp mã, thay vì một cột mơ hồ “mã liên quan”.

### 4.2. Nối dòng hàng, kho và kiện

| Dòng đơn | Lượng thuộc dòng | Kho xuất | Kiện thực hiện | Lượng trong kiện | Vận đơn | COD phân bổ |
|---|---:|---|---|---:|---|---:|
| D1 | 2 chiếc A | WH-HN | K-01 | 2 chiếc A | VD-01 | 300.000 đồng |
| D2 | 1 chiếc B | WH-HN | K-02 | 1 chiếc B | VD-01 | 250.000 đồng |
| D3 | 2 chiếc C | WH-BN | K-03 | 2 chiếc C | VD-02 | 200.000 đồng |

Các phép kiểm phải giữ đúng đơn vị:

- Lượng được phân bổ cho D1: 2 chiếc A, bằng lượng yêu cầu D1; tương tự D2 là 1 chiếc B, D3 là 2 chiếc C.
- Số kiện vật lý của đơn: 3; không phải 5. Năm là số chiếc sản phẩm, không phải số kiện.
- Phạm vi VD-01 là K-01 và K-02 với COD kế hoạch 550.000 đồng. VD-02 là K-03 với COD kế hoạch 200.000 đồng.
- Tổng COD được phân bổ: 300.000 + 250.000 + 200.000 = 750.000 đồng. Không nhân tổng đơn 750.000 đồng cho từng vận đơn hoặc mỗi lần giao.

Một mô hình tổng quát cần bảng chi tiết lượng giữa dòng đơn và kiện vì một dòng có thể chia nhiều kiện, một kiện có thể chứa nhiều dòng. Tình huống này chọn một dòng trọn trong một kiện để tập trung vào nhận diện nhiều vận đơn và lần giao; không được từ đó kết luận quan hệ dòng–kiện luôn một–một.

### 4.3. Bảng ánh xạ mã bên ngoài

| Hệ thống/bên cấp | Phạm vi tài khoản | Loại mã | Giá trị giữ nguyên | Đối tượng nội bộ | Hiệu lực sử dụng |
|---|---|---|---|---|---|
| Khách hàng CH-17 | Tài khoản CH-17 | Tham chiếu đơn | `000620` | DH-0620 | Tra cứu yêu cầu thương mại |
| VC-A | Không gian mã vận đơn của VC-A | Nhãn ban đầu | `A-701` | VD-01 | Tiếp tục dùng theo bài |
| VC-A | Không gian mã vận đơn của VC-A | Nhãn ban đầu | `A-702` | VD-02 | Dừng điều phối từ 09:00 ngày 2; giữ tra cứu lịch sử |
| VC-A | Không gian mã vận đơn của VC-A | Nhãn thay | `A-702-R` | VD-02 | Dùng từ 09:00 ngày 2, tham chiếu nhãn cũ |
| NT-B | Tài khoản VC-A tại NT-B | Tham chiếu đối tác | `00083` | VD-02, phần chặng được giao | Không tự suy là phạm vi mọi chặng của đơn |

Cần lưu người duyệt đổi nhãn, thời điểm hiệu lực, lý do và bằng chứng đối chiếu K-03. Ánh xạ NT-B/00083 chỉ được sử dụng trong phạm vi đã thống nhất. Một mã ở tài khoản khác không được tự động nối vào VD-02 chỉ vì cùng chuỗi.

Nếu thiết bị tải lên bản quét nhãn A-702 sau 09:00 ngày 2, hệ thống vẫn có thể xác định nó liên quan lịch sử VD-02. Tuy nhiên, **tra cứu được đối tượng không đồng nghĩa thao tác điều phối mới được chấp nhận**. Phải kiểm tra lúc sự việc xảy ra, loại thao tác và quyền của nhãn cũ. Không dùng việc đổi nhãn để xóa lịch sử giao thất bại LG-03 hoặc tạo thêm COD 200.000 đồng.

### 4.4. Sơ đồ quan hệ để đối chiếu bảng

```mermaid
flowchart TD
    O["Đơn DH-0620"] --> L1["Dòng D1: 2 chiếc A"]
    O --> L2["Dòng D2: 1 chiếc B"]
    O --> L3["Dòng D3: 2 chiếc C"]
    L1 --> K1["Kiện K-01"]
    L2 --> K2["Kiện K-02"]
    L3 --> K3["Kiện K-03"]
    V1["Vận đơn VD-01"] --> K1
    V1 --> K2
    V2["Vận đơn VD-02: nhãn thay, cùng khóa"] --> K3
    G1["LG-01: giao A, chưa giao B"] --> K1
    G1 --> K2
    G2["LG-02: giao lại B"] --> K2
    G3["LG-03: vắng người nhận"] --> K3
    G4["LG-04: từ chối nhận"] --> K3
    K3 --> R["RH-01: theo dõi luồng hoàn riêng"]
```

Các mũi tên biểu diễn phạm vi liên kết, không khẳng định toàn bộ bảng nằm trong một hệ thống. Nhãn thay được lưu ở bảng ánh xạ, không vẽ thành một kiện thứ tư. Cần đọc sơ đồ cùng bảng lượng và bảng chi tiết kết quả, vì một cạnh LG-01 → K-02 không tự nói K-02 đã giao thành công.

### 4.5. Vì sao chọn bộ quan hệ này

**Thứ nhất, định danh gắn đúng đối tượng.** Kiện giữ khóa ổn định qua hai lần giao và thay nhãn. Một bản quét không biến thành một kiện mới. Vận đơn nối phạm vi dịch vụ, không được dùng như thể một vật thể duy nhất đã được người nhận nhận đủ.

**Thứ hai, chi tiết lần giao–kiện giữ được kết quả hỗn hợp.** LG-01 có một kết quả thành công và một kết quả chưa giao. Nếu chỉ một cột trên LG-01, hoặc phải gọi cả hai thành công sai, hoặc làm mất việc K-01 thực sự đã giao. Dòng chi tiết giải quyết trực tiếp sự khác nhau đó.

**Thứ ba, ánh xạ bên ngoài có không gian mã.** NT-B/00083 hỗ trợ đối chiếu chặng nhà thầu nhưng không bị nhầm với mã khách hàng hay một đối tác khác. Giữ nhãn cũ để tra lịch sử đồng thời ngăn nó tiếp tục điều phối tránh việc “không tra được” và việc “thực hiện kép”.

**Thứ tư, tiền được mô hình hóa bằng giao dịch thực.** COD dự kiến theo kiện, tiền đã thu và tiền quỹ đã nhận được nối nhưng không gộp. Do đó phần 200.000 đồng chưa từng thu không bị báo thành thất thoát, còn 10.000 đồng thiếu nộp có đúng phạm vi tra soát.

**Thứ năm, thời điểm và nguồn bằng chứng được giữ riêng.** Bản tin cũ có chỗ trong lịch sử nhưng không làm lùi kết quả mới hơn đã có căn cứ. Cùng một truy vấn có thể trả lời “đang biết gì vào ngày 2” khác với “kết quả cuối ngày 3”, mà không phải xóa dữ kiện đã chấp nhận.

## 5. Lời giải phần lần giao, sự kiện và bằng chứng

### 5.1. Tạo bảng chi tiết, không một cột kết quả chung

| Lần giao | Bên thực hiện | Kiện trong phạm vi | Kết quả được xác nhận | Chứng cứ hoặc căn cứ | Khoản thu phát sinh |
|---|---|---|---|---|---:|
| LG-01 | VC-A | K-01 | Đã giao | EV-02, POD-01 | THU-01: 300.000 đồng |
| LG-01 | VC-A | K-02 | Chưa giao, cần hẹn lại | EV-03 | Không |
| LG-02 | VC-A | K-02 | Đã giao | EV-04, POD-02 | THU-02: 250.000 đồng |
| LG-03 | NT-B | K-03 | Chưa giao, người nhận vắng | NT-B/EV-01 | Không |
| LG-04 | NT-B | K-03 | Chưa giao, từ chối nhận | NT-B/EV-02 | Không |

Có **4 lần giao khác nhau**, nhưng **5 dòng chi tiết lần giao–kiện**. K-01 tham gia 1 lần; K-02 tham gia 2 lần; K-03 tham gia 2 lần. Tổng số lần tham gia theo kiện bằng 5 không phải số lượt thực hiện riêng của mạng. Khi báo KPI phải ghi rõ đang đếm khóa lần giao hay dòng chi tiết theo kiện, không trộn hai thước đo.

Không có lần giao mới nào được tạo từ bản gửi lại EV-02 hoặc bản mở LG-02 đến lúc 17:05. Chứng từ nhận hoàn ở ngày 3 cũng không tự là lần giao khách thứ năm. Nếu doanh nghiệp quản lý chặng hoàn bằng một loại nhiệm vụ riêng, nó phải được phân loại và báo cáo riêng với các lần giao khách của bài.

### 5.2. Quy tắc chống nhân bản có phạm vi

Để kiểm tra bản gửi lại trong tập dữ kiện này, dùng cặp **bên phát hành + mã sự kiện** và đối chiếu nội dung nghiệp vụ. Cặp VC-A/EV-02 xuất hiện hai lần nhưng cùng xác nhận K-01, LG-01, POD-01 và THU-01. Một bản ghi nghiệp vụ có hiệu lực; các lần nhận thông điệp vẫn có thể được lưu để vận hành tra soát.

Cần tách hai việc:

- **Nhận lại đúng cùng sự kiện:** không tạo thêm lần giao, kết quả giao hoặc khoản thu. Có thể ghi nhận đây là lần tiếp nhận lại của sự kiện cũ.
- **Cùng định danh nhưng nội dung xung đột:** không áp quy tắc “bỏ bản thứ hai” một cách im lặng. Chặn tác động mới, lưu nội dung xung đột, giao người xác minh và liên kết sửa sai theo quy trình đã duyệt. Ví dụ cùng VC-A/EV-02 nhưng đổi số tiền thành 350.000 đồng là bất nhất cần xử lý, không phải khoản thu bổ sung 50.000 đồng đã được chứng minh.

Ngược lại, VC-A/EV-01 và NT-B/EV-01 là hai sự kiện khác trong quy ước bài. Không loại sự kiện NT-B chỉ vì mã trần EV-01 đã xuất hiện ở VC-A. Điều này tránh làm mất kết quả thất bại của LG-03.

### 5.3. Sự kiện tới muộn không được làm lùi kết quả

EV-01 của VC-A xảy ra 13:00 nhưng tới 16:10 sau kết quả giao K-01. EV-06 tới 17:05 ngày 2 sau POD-02. Đây là dữ kiện về việc mở các lần giao đã được biết, không phải bằng chứng rằng hàng hiện đang quay lại “đang giao”.

Cách xử lý hợp lý cho bài:

1. Tra đúng khóa lần giao và phạm vi kiện.
2. Giữ riêng thời điểm sự việc xảy ra với thời điểm nhận dữ liệu.
3. Nối sự kiện mở lần vào lịch sử LG-01 hoặc LG-02 đã có, không tạo thêm khóa.
4. Kiểm tra quan hệ nhân quả và bằng chứng kết quả; không ghi đè giao thành công chỉ vì bản mở lần tới sau.
5. Nếu mốc giờ hoặc phạm vi thực sự xung đột, mở hồ sơ kiểm tra thay vì tự sửa lịch sử cho đẹp.

Sắp theo giờ thiết bị đơn thuần cũng chưa đủ trong hệ thống thực, vì đồng hồ có thể sai và các hệ thống có cách ghi thời điểm khác nhau. Bài đã cho các thời điểm nhất quán để tập trung vào định danh; ngoài bài cần tiêu chí xác minh đồng hồ, mốc nghiệp vụ và chứng cứ liên quan.

## 6. Lời giải phần tiền và kết quả tại mốc chốt

### 6.1. Liên kết khoản thu với đúng kết quả giao

| Khoản thu | Người/bên thực thu theo nhật ký | Kiện | Lần giao | Bằng chứng kết quả | Số tiền thực thu |
|---|---|---|---|---|---:|
| THU-01 | Nhân viên VC-A | K-01 | LG-01 | POD-01 | 300.000 đồng |
| THU-02 | Nhân viên VC-A | K-02 | LG-02 | POD-02 | 250.000 đồng |
| Không phát sinh | NT-B không ghi nhận thu | K-03 | LG-03, LG-04 | Không có POD giao thành công | 0 đồng |

POD và khoản thu có liên kết nhưng vẫn là hai bằng chứng nghiệp vụ khác nhau. Kết quả khách đã nhận không tự chứng minh quỹ đã nhận tiền. Trong bài, số thực thu được cho trực tiếp trong nhật ký; không suy ra khoản thu chỉ từ giá trị trên vận đơn.

Tại mốc 17:10 ngày 2:

- **COD kế hoạch của cả đơn:** 750.000 đồng.
- **Tiền thực thu khách được xác nhận:** 300.000 + 250.000 = 550.000 đồng.
- **Quỹ thực nhận cho hai khoản thu:** BK-01 là 540.000 đồng.
- **Chênh lệch cần xử lý:** 550.000 − 540.000 = 10.000 đồng.
- **COD kế hoạch gắn K-03 chưa thu:** 200.000 đồng; không phải tiền nhân viên đã thu rồi nộp thiếu.

BK-01 đối chiếu hai khoản thu theo phạm vi bảng kê. Dữ liệu bài không chỉ ra 10.000 đồng thuộc riêng THU-01 hay THU-02, nên không tự gán thiếu 5.000 đồng mỗi khoản hoặc quy về nhân viên xử lý K-03. Hồ sơ chênh lệch liên kết BK-01 và các khoản thuộc phạm vi của nó; việc phân bổ trách nhiệm cần thêm chứng cứ. Không có dữ liệu về chuyển tiền cho chủ hàng, vì vậy chưa thể báo “chủ hàng đã nhận 540.000 đồng”.

### 6.2. Bảng trạng thái theo đối tượng

| Phạm vi tại mốc chốt | Kết quả hàng được phép ghi | Kết quả tiền được phép ghi | Phần việc còn mở |
|---|---|---|---|
| K-01 | Đã giao trong LG-01 | Thực thu 300.000 đồng; thuộc BK-01 | Cùng tham gia hồ sơ đối soát BK-01 |
| K-02 | Đã giao trong LG-02; giữ lịch sử LG-01 chưa giao | Thực thu 250.000 đồng; thuộc BK-01 | Cùng tham gia hồ sơ đối soát BK-01 |
| K-03 | Đang chặng hoàn sau RH-01, có BG-H01 | Chưa thu 200.000 đồng kế hoạch | Chờ chủ hàng nhận hoàn, xác nhận tình trạng và xử lý thương mại |
| VD-01 | Hai kiện trong phạm vi đã giao | Thực thu 550.000 đồng, quỹ nhận 540.000 đồng | Chênh lệch BK-01 là 10.000 đồng |
| VD-02 | Hai lần giao chưa thành công, đang hoàn | Thực thu 0 đồng | Luồng hoàn chưa có chứng cứ kết thúc tại mốc chốt |
| DH-0620 | Đã giao 3 chiếc trong K-01/K-02; 2 chiếc trong K-03 đang hoàn | Thực thu 550.000 đồng; 200.000 đồng kế hoạch chưa thu; chênh lệch nộp 10.000 đồng | Kết thúc hoàn, quyết định thương mại và đối soát tiền |

Không nên nén bảng này thành một trạng thái duy nhất như “đơn hoàn tất” hoặc “đơn thất bại”. Nếu màn hình buộc có nhãn tổng hợp, có thể dùng “giao một phần, phần còn lại đang hoàn” theo chính sách đã chốt, nhưng phải giữ số lượng và đường dẫn tới phần việc mở. VD-01 đã giao đủ không có nghĩa DH-0620 đã giao đủ; tiền chưa đối soát không làm K-01 quay lại chưa giao.

### 6.3. Đọc kết quả ngày 3 mà không sửa quá khứ

POD-H01 vào 09:05 ngày 3 đủ để chuyển K-03 từ đang hoàn sang đã nhận hoàn theo quy tắc bài. BK-02 vào 10:01 ngày 3 bổ sung 10.000 đồng, nối hồ sơ chênh lệch BK-01. Sau khi đối chiếu hợp lệ, tổng quỹ nhận là 540.000 + 10.000 = 550.000 đồng, bằng tổng thực thu khách; chênh lệch của phạm vi này bằng 0.

Điều đó không cho phép sửa số BK-01 thành 550.000 đồng hoặc báo rằng tiền đã khớp tại 17:10 ngày 2. Báo cáo tại mốc chốt cũ vẫn phải thể hiện những gì hệ thống đã biết khi ấy. Lịch sử bổ sung giải thích cách hồ sơ được giải quyết ở ngày 3, không xóa lúc từng tồn tại chênh lệch.

K-03 nhận hoàn cũng không tự xác lập việc hoàn tiền cho khách vì chưa có khoản COD nào đã thu cho K-03. Chủ hàng còn quyết định kết quả thương mại của hai chiếc C theo thỏa thuận. “Đã nhận hoàn” là kết quả logistics của kiện, không thay cho quyết định hủy dòng đơn hoặc điều chỉnh công nợ.

## 7. Quy tắc nghiệm thu và phản ví dụ

Các điều kiện dưới đây là sản phẩm phân tích cho đội vận hành hoặc kiểm thử. Mỗi điều kiện phải tìm được dữ kiện đầu vào và kết quả mong đợi trong bộ bảng, không chỉ được ghi thành khẩu hiệu.

| Mã | Điều kiện trước và tác động | Kết quả mong đợi | Kết quả phải bị ngăn |
|---|---|---|---|
| AC-01 | Đã có DH-0620, hai vận đơn và ba kiện | Truy đơn thấy đủ cả ba kiện, đúng kho xuất và lượng từng dòng | Mất K-03 vì chỉ một cột mã vận đơn |
| AC-02 | LG-01 xác nhận nhận K-01 nhưng chưa nhận K-02 | K-01 giao; K-02 còn mở; VD-01 chưa giao đủ | POD-01 đóng toàn bộ VD-01 hoặc DH-0620 |
| AC-03 | Gửi lại nguyên VC-A/EV-02 | Giữ một kết quả và THU-01 300.000 đồng | Tổng tiền thực thu tăng lên 600.000 đồng chỉ từ bản lặp |
| AC-04 | Nhận NT-B/EV-01 khi đã có VC-A/EV-01 | Lưu hai sự kiện riêng, LG-03 vẫn có kết quả vắng người nhận | Loại bản NT-B vì trùng mã trần |
| AC-05 | EV-06 mở LG-02 tới sau POD-02 | Bổ sung lịch sử, K-02 vẫn đã giao | Tạo LG-05 hoặc đưa K-02 về đang giao |
| AC-06 | Thay A-702 bằng A-702-R theo phê duyệt | Cùng VD-02 và K-03; giữ lịch sử LG-03 | Thêm một kiện, một vận đơn hoặc COD 200.000 đồng nữa |
| AC-07 | Tra NT-B/00083 trong tài khoản không được ánh xạ | Yêu cầu đối chiếu phạm vi, không đổi trạng thái tự động | Khớp nhầm chỉ vì cùng chuỗi |
| AC-08 | BK-01 quỹ nhận 540.000 đồng cho thực thu 550.000 đồng | Mở chênh lệch 10.000 đồng ở phạm vi BK-01 | Sửa thực thu thành 540.000 hoặc gọi 200.000 chưa thu là thiếu nộp |
| AC-09 | RH-01 được duyệt nhưng chưa có POD-H01 | K-03 chờ/đang thực hiện hoàn theo chứng cứ chặng | Đánh dấu chủ hàng đã nhận hoàn chỉ từ lệnh hoàn |
| AC-10 | POD-H01 và BK-02 tới ngày 3 | Bổ sung kết quả ngày 3, giữ báo cáo mốc ngày 2 | Ghi lùi kết quả ngày 3 vào báo cáo đã chốt ngày 2 |

Một phản ví dụ quan trọng: nếu một sự kiện có cùng khóa VC-A/EV-02 nhưng chỉ ra K-02 thay cho K-01, cả việc tự đổi khóa lẫn tự bỏ dòng đều che giấu bất nhất. Yêu cầu đúng là giữ dấu vết, chặn tác động chưa được xác minh và chuyển hồ sơ tới người có quyền sửa sai. Cơ chế chống lặp không được biến thành cơ chế làm mất bằng chứng xung đột.

## Lỗi thường gặp và cách sửa

| Cách dựng sai | Dấu hiệu hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Một dòng đơn hàng có một ô “vận đơn hiện tại” | VD-02 ghi đè VD-01; không truy đủ K-01/K-02 | Lưu danh sách phạm vi vận đơn và bảng liên kết với kiện, không ghi đè lịch sử |
| Dùng nhãn A-702 làm khóa kiện | In A-702-R sinh kiện thứ tư hoặc bỏ lịch sử cũ | Khóa K-03 ổn định, bảng nhãn nối cùng đối tượng và có hiệu lực |
| Một cột “đã giao” cho LG-01 | Không biểu diễn được K-01 nhận còn K-02 chưa nhận | Lưu kết quả ở chi tiết lần giao–kiện; tổng hợp theo chính sách |
| Đếm số dòng nhật ký thành số lần giao | Bản lặp làm tăng KPI, một lượt nhiều kiện bị đếm nhiều lượt | Đếm khóa lần giao phân biệt với số chi tiết và số bản tin |
| Xóa số 0 đầu để tiện tìm | 00083 thành 83, trùng hoặc sai mã đối tác | Giữ nguyên chuỗi và phạm vi cấp mã; chuẩn hóa chỉ khi có quy tắc đã xác nhận |
| “Bản tin nhận cuối cùng thắng” | K-02 đã giao bị đưa về đang giao lúc 17:05 | Đối chiếu loại sự kiện, phạm vi và bằng chứng; giữ hai mốc thời gian |
| COD của cả đơn được chép vào mọi lần giao | Thu và đối soát trùng cho phần hàng đã hoàn tất | Gắn COD đã phê duyệt với phạm vi hàng; khoản thu riêng gắn lần thực hiện |
| Nhận nhiệm vụ hoặc duyệt hoàn là đã chuyển nhận giữ | Không biết bên nào còn giữ K-03 | Nối bàn giao thực tế và xác nhận nhận; lệnh việc không thay chứng từ |

## Bài thực hành

Các bài dưới đây là biến thể riêng, **không cộng vào nhật ký và số tiền của tình huống chính**. Hãy tạo bảng đầu ra trước khi đọc gợi ý. Không giả định dữ liệu thiếu đã có chỉ vì tình huống chính có đủ.

### Bài 1 — Một lần giao, hai kết quả

Đơn `DH-X` có K-X1 với COD 180.000 đồng và K-X2 với COD 70.000 đồng, cùng VD-X. LG-X1 có hai kiện: người nhận nhận K-X1, có POD-X1 và đã trả 180.000 đồng; từ chối K-X2, chưa thu tiền. Sau đó LG-X2 giao K-X2, có POD-X2 và thu 70.000 đồng.

Yêu cầu dựng bảng chi tiết lần giao–kiện; tính số lần giao, số dòng chi tiết, số lần tham gia theo từng kiện và tổng thực thu. Nêu trạng thái VD-X ngay sau LG-X1 và sau LG-X2, cùng chứng cứ được dùng. Không thêm dữ liệu quỹ nhận tiền nếu đề chưa cho.

### Bài 2 — Đổi nhãn và bản tin trùng

K-Y thuộc VD-Y với nhãn ban đầu `OLD-07`. Hồ sơ đổi nhãn được duyệt lúc 09:00, nhãn mới `NEW-07`, cùng phạm vi và nội dung kiện. Bên A gửi sự kiện A/E-9 lúc 09:30 báo đã giao K-Y, khoản thu `T-Y` là 120.000 đồng. Cùng bản này được gửi lại hai lần. Bên B cũng có B/E-9 báo nhận nhiệm vụ của một chặng khác, chưa có bàn giao vật lý.

Yêu cầu lập bảng ánh xạ nhãn và phân loại các bản gửi. Nêu bao nhiêu kiện, khoản thu và sự kiện nghiệp vụ phân biệt có căn cứ trong đề. Giải thích bản B/E-9 có đủ để thay bên nhận giữ của K-Y hay không.

### Bài 3 — Mốc chốt và chênh lệch tiền

K-Z1 giao thành công, thực thu 220.000 đồng. K-Z2 đã được duyệt hoàn nhưng chưa thu COD kế hoạch 80.000 đồng. Tại 18:00, bảng kê nộp của khoản thu K-Z1 được quỹ xác nhận 210.000 đồng. Hôm sau quỹ nhận bổ sung 10.000 đồng có liên kết hồ sơ cũ; cùng ngày chủ hàng nhận hoàn K-Z2.

Yêu cầu lập hai ảnh chụp nghiệp vụ: lúc 18:00 và sau hai xác nhận hôm sau. Mỗi ảnh tách hàng đã giao/đang hoàn/đã nhận hoàn, tiền thực thu, tiền quỹ nhận và chênh lệch. Chỉ ra điều không được kết luận về 80.000 đồng và việc chuyển trả tiền cho chủ hàng.

### Bài 4 — Sửa ánh xạ sai mà không viết lại lịch sử

Đây là ca độc lập. K-T1 và K-T2 thuộc VD-T, COD kế hoạch lần lượt 160.000 và 90.000 đồng, được phép giao từng kiện. NT-C được giao K-T2; hồ sơ bàn giao BG-T2 xác nhận K-T2 mang mã đối tác `0042` trong tài khoản của VC-T tại NT-C. Do nhập sai, bảng ánh xạ lại nối `0042` với K-T1. Lúc 14:00, thông điệp C/EV-8 đến, báo người nhận đã nhận K-T2 ở lần LG-T2, kèm POD-T2 đúng K-T2 và khoản thu THU-T2 là 90.000 đồng; nội dung hiển thị mã `0042`. Quy trình kiểm soát phát hiện xung đột giữa bảng ánh xạ và bằng chứng, nên giữ bản tin chờ xác minh, chưa áp kết quả.

Lúc 14:05, nhận lại cùng C/EV-8 nhưng số tiền thành 190.000 đồng; chưa có bằng chứng thu thêm. Đến 15:00, người có quyền đối chiếu BG-T2/POD-T2 và duyệt sửa liên kết mã sang K-T2, ghi rõ nguyên nhân và nối hai phiên bản ánh xạ. Bản 90.000 đồng được xác nhận là đúng; bản 190.000 đồng bị bác, giữ dấu vết. Lúc 15:10, hệ thống áp lại đúng bản đã xác nhận. K-T1 chưa có kết quả giao, chưa thu tiền; chưa có bảng kê nộp quỹ.

Yêu cầu lập: (a) bảng quyết định tại 14:10 và 15:15 cho hai kiện và khoản thu; (b) các trường tối thiểu của hồ sơ sửa ánh xạ; (c) ba tiêu chí nghiệm thu chặn giao nhầm, thu trùng và sửa báo cáo quá khứ. Không tự gán kết quả cho K-T1 hoặc thêm lần giao từ thao tác áp lại.

<details>
<summary>Đáp án bài thực hành 1–4</summary>

1. **Bài 1.** Có hai khóa lần giao LG-X1/LG-X2 nhưng ba chi tiết theo các cặp `(LG-X1, K-X1)`, `(LG-X1, K-X2)`, `(LG-X2, K-X2)`. K-X1 tham gia một lần, K-X2 hai lần; tổng thực thu 250.000 đồng. Sau LG-X1, VD-X giao một phần; sau LG-X2 giao đủ hai kiện, chưa suy ra quỹ đã nhận 250.000 đồng.

| Lần giao | Kiện | Kết quả và căn cứ | Thực thu |
|---|---|---|---:|
| LG-X1 | K-X1 | Đã nhận, POD-X1 | 180.000 đồng |
| LG-X1 | K-X2 | Từ chối, chưa có POD nhận | 0 đồng |
| LG-X2 | K-X2 | Đã nhận, POD-X2 | 70.000 đồng |

2. **Bài 2.** Một K-Y và một VD-Y; hai nhãn nối cùng phạm vi, nhãn cũ giữ lịch sử. A/E-9 có một hiệu lực nghiệp vụ, không phải ba; T-Y chỉ một khoản 120.000 đồng. B/E-9 là sự kiện riêng vì bên phát hành khác trong quy ước đề, nên tổng có hai sự kiện nghiệp vụ phân biệt. Sự kiện nhận nhiệm vụ của chặng khác không chứng minh bên B đã nhận giữ K-Y; phải xác minh phạm vi và bàn giao trước khi thay bên giữ.

| Nhãn | Phạm vi được ánh xạ | Cách sử dụng theo hồ sơ đổi nhãn |
|---|---|---|
| OLD-07 | VD-Y, K-Y | Giữ để tra lịch sử; không tạo thêm kiện |
| NEW-07 | Cùng VD-Y, K-Y | Nhãn mới theo đổi nhãn duyệt lúc 09:00; không tạo COD mới |

Trong bốn bản thông điệp, ba bản A/E-9 có cùng nội dung nên quy về một sự kiện; B/E-9 là một sự kiện riêng, không làm tăng khoản T-Y. Điều kiện quyền sử dụng nhãn được lấy từ hồ sơ thay nhãn, không suy từ việc chuỗi mã có hình thức mới.

3. **Bài 3.** Lúc 18:00: K-Z1 đã giao, K-Z2 chờ/đang thực hiện hoàn tùy chứng cứ chặng được cung cấp; tiền thực thu 220.000, quỹ nhận 210.000, chênh lệch 10.000 đồng. Đề chỉ cho quyết định hoàn, nên không tự khẳng định kiện đã lên chặng hoàn. Hôm sau K-Z2 đã nhận hoàn; quỹ tổng nhận 220.000, chênh lệch bằng 0 khi đối chiếu hợp lệ. 80.000 đồng chưa từng thu không phải thiếu nộp; chưa có dữ liệu chứng minh quỹ đã chuyển tiền cho chủ hàng.

| Ảnh chụp | K-Z1 | K-Z2 | Thực thu | Quỹ nhận | Chênh lệch nộp |
|---|---|---|---:|---:|---:|
| 18:00 | Đã giao | Đã duyệt hoàn; chưa đủ dữ kiện khẳng định đã lên chặng | 220.000 | 210.000 | 10.000 |
| Sau hai xác nhận hôm sau | Đã giao | Chủ hàng đã nhận hoàn | 220.000 | 220.000 | 0 |

Đơn vị tiền trong bảng là đồng. Ảnh chụp sau không ghi đè ảnh trước vì thời điểm biết kết quả khác nhau; cả hai đều chưa chứng minh việc chuyển tiền cho chủ hàng.

4. **Bài 4.** Tại 14:10, chỉ có hồ sơ chờ xác minh: chưa đủ căn cứ áp kết quả hoặc tiền cho bất kỳ kiện nào từ hai bản C/EV-8. Không kết luận khách chưa trả; chỉ nói hệ thống chưa chấp nhận kết quả vì nhận diện đang xung đột. Tại 15:15, K-T2 đã giao trong LG-T2 với POD-T2, THU-T2 chỉ một khoản 90.000 đồng; K-T1 vẫn chưa có kết quả, COD kế hoạch 160.000 đồng chưa thu. Quỹ nhận vẫn chưa biết vì đề không có bảng kê.

| Mốc chốt | K-T1 | K-T2 | Khoản thu được chấp nhận | Việc mở |
|---|---|---|---:|---|
| 14:10 | Chưa có kết quả | Chờ xác minh bản tin | Chưa áp khoản thu từ EV-8 | Đối chiếu ánh xạ và hai nội dung xung đột |
| 15:15 | Không thay đổi | Đã giao, đúng LG-T2/POD-T2 | THU-T2: 90.000 đồng duy nhất | Đối chiếu nộp quỹ khi có chứng cứ |

Hồ sơ sửa cần bên cấp/tài khoản/loại mã/giá trị nguyên văn, liên kết trước–sau, đối tượng đúng, căn cứ BG-T2/POD-T2, người duyệt, thời điểm ghi nhận, thời điểm và phạm vi hiệu lực được phê duyệt, lý do sửa và liên kết các bản tin được xử lý lại. Không xóa phiên bản sai: nó giải thích vì sao báo cáo 14:10 từng chờ xác minh. Ba tiêu chí: **AC-T1**, chỉ áp bản đã duyệt cho K-T2, không đổi K-T1; **AC-T2**, tiếp nhận lại/áp lại cùng bản không thêm THU-T2 hoặc LG-T2 và bản 190.000 đồng không phát sinh thêm 100.000 đồng; **AC-T3**, báo cáo 14:10 vẫn chờ xác minh, báo cáo 15:15 hiển thị kết quả mới cùng hồ sơ sửa. Các điều kiện này tách danh tính đúng khỏi hiệu lực nghiệp vụ thay vì coi sửa mã là quyền sửa mọi lịch sử.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao bốn khóa lần giao trong tình huống chính lại tạo năm chi tiết lần giao–kiện?
2. Bản mở LG-02 đến sau POD-02 có đủ căn cứ tạo một lần giao mới không?
3. Khi tra được nhãn cũ A-702, có mặc nhiên được dùng nó để điều phối mới không?
4. Tại mốc chốt ngày 2, vì sao 200.000 đồng của K-03 không nằm trong chênh lệch nộp 10.000 đồng?
5. Nếu cùng bên phát hành và cùng mã sự kiện nhưng khác kiện, vì sao không được tự bỏ bản sau như một bản lặp?
6. POD-H01 đến ngày 3 có cho phép sửa ảnh chụp báo cáo ngày 2 thành đã nhận hoàn không?

<details>
<summary>Đáp án câu hỏi tự kiểm tra</summary>

1. LG-01 chứa hai kiện nên có hai dòng chi tiết; LG-02, LG-03, LG-04 mỗi lần một kiện nên tổng là 2 + 1 + 1 + 1 = 5. Số chi tiết đo phạm vi tham gia của kiện, không phải số lượt thực hiện riêng.
2. Không. Bản tin vẫn tham chiếu LG-02 với phạm vi K-02, nên chỉ bổ sung lịch sử mở lần nếu hợp lệ; nó không thay POD đã xác nhận hoặc sinh thêm khóa lần giao.
3. Không. Khả năng tra lịch sử khác với quyền thực hiện; phải xét thời điểm, loại thao tác và hiệu lực nhãn đã duyệt để tránh điều phối kép.
4. 200.000 đồng là COD kế hoạch chưa thu, còn 10.000 đồng là phần thực thu 550.000 đồng chưa được quỹ đối chiếu nhận trong 540.000 đồng. Hai đại lượng thuộc hai nghĩa vụ khác nhau nên không cộng thành thiếu nộp 210.000 đồng.
5. Vì định danh đang xung đột nội dung, không phải gửi lại nguyên sự kiện. Phải chặn tác động chưa xác minh, giữ cả hai bản và giao người xử lý để không mất chứng cứ hoặc gắn nhầm kết quả.
6. Không. Ảnh chụp ngày 2 phản ánh dữ kiện đã tiếp nhận đến mốc chốt; xác nhận ngày 3 chỉ bổ sung kết quả mới có dấu thời gian. Giữ cả hai giúp giải thích diễn biến thay vì tạo một lịch sử chưa từng được biết.

</details>

## Checklist nghiệm thu

- [ ] Truy từ DH-0620 ra đủ ba kiện, hai vận đơn, đúng kho và lượng của từng dòng hàng.
- [ ] Đếm bốn lần giao và năm chi tiết bằng đúng đơn vị, không theo số dòng quét.
- [ ] LG-01 biểu diễn riêng K-01 đã giao và K-02 chưa giao, không áp một kết quả cho cả lượt.
- [ ] Mã 000620 và 00083 còn nguyên số 0 đầu cùng bên cấp, tài khoản và loại đối tượng.
- [ ] A-702 và A-702-R nối cùng VD-02/K-03 với lịch sử và quyền điều phối được phân biệt.
- [ ] Bản gửi lại VC-A/EV-02 không thêm lần giao, POD hoặc THU-01; bản xung đột có hồ sơ xử lý.
- [ ] Các sự kiện mở lần tới muộn không ghi lùi trạng thái đã giao có bằng chứng.
- [ ] Báo cáo ngày 2 tách 550.000 đồng thực thu, 540.000 đồng quỹ nhận và 200.000 đồng chưa thu.
- [ ] Chỉ chốt nhận hoàn K-03 từ POD-H01; không dùng duyệt RH-01 thay chứng cứ nhận.
- [ ] Sửa ánh xạ và bổ sung tiền ngày 3 có căn cứ, không sửa BK-01 hoặc ảnh chụp mốc chốt cũ.

## 8. Kết luận của bài thực hành

Một mô hình định danh tốt giúp đi từ câu hỏi tổng “đơn đã xong chưa?” xuống đúng phạm vi hàng, từng lượt thực hiện và chứng cứ tạo ra kết quả. Mỗi con số phải có đơn vị đếm; mỗi mã phải có loại đối tượng và bên cấp; mỗi thay đổi trạng thái phải chỉ ra bằng chứng nào cho phép thay đổi đó.

Trong tình huống chính có một đơn, ba kiện, hai vận đơn, bốn lần giao và năm chi tiết lần giao–kiện. Tại mốc chốt, hai kiện đã giao, một kiện đang hoàn, tiền thực thu 550.000 đồng và chênh lệch nộp 10.000 đồng. Đổi nhãn, gửi lại sự kiện và bổ sung kết quả ngày 3 không được làm phát sinh hàng, lần giao hay tiền thu giả, cũng không được xóa phần việc từng còn mở.

## Tài liệu tham khảo

- [GS1 — Which GS1 Identification Keys are used in T&L processes?](https://support.gs1.org/support/solutions/articles/43000734443-which-gs1-identification-keys-are-used-in-transport-logistics-processes-): đối chiếu việc dùng các khóa khác nhau cho đơn vị logistics, địa điểm, tài sản và nhóm hàng; các mã nội bộ trong bài không được tự coi là mã GS1 hợp chuẩn.
- [GS1 — The difference between the GINC and the GSIN](https://support.gs1.org/support/solutions/articles/43000734353-what-is-the-difference-between-the-ginc-and-the-gsin-): tra cứu cách phân biệt các nhóm đơn vị logistics theo góc nhìn shipment/consignment; không đồng nhất máy móc hai thuật ngữ này với mọi “vận đơn” nội bộ.
- [GS1 — EPCIS and CBV Linked Data Model: ObjectEvent](https://ref.gs1.org/epcis/ObjectEvent): tham khảo phạm vi mô tả sự kiện, thời điểm sự việc và thời điểm lưu nhận; bộ bảng, quy tắc chống lặp và COD của tình huống là thiết kế học tập, không phải bản triển khai schema EPCIS.
