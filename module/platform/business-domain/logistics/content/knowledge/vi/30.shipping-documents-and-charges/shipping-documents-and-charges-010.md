# Thực hành kiểm tra cước của đơn giao một phần rồi chuyển hoàn phần còn lại

> **Trọng tâm bài học:** Kiểm tra cước và COD của một vận đơn giao hai kiện, chuyển hoàn một kiện bằng cách nối từng khoản tiền với đúng kiện, mốc dịch vụ và chứng từ còn hiệu lực. **Nguyên tắc cốt lõi:** Kết quả giao nhận, cước được ghi nhận và tiền được phép thanh toán phải được kiểm chứng riêng; quét trùng, dữ liệu đến muộn hay sửa sai không tự tạo thêm nghĩa vụ thu phí.

## Mục tiêu học tập

- Tách kết quả của đơn hàng, kiện hàng, vận đơn và lần giao khi giao một phần.
- Đối chiếu bảng cước với phiên bản biểu phí, nhật ký quét mã, bằng chứng giao hàng và chứng từ hoàn.
- Kiểm chứng rằng quét trùng, cập nhật sai hoặc đồng bộ muộn không tạo thêm dịch vụ phát sinh.
- Tách tiền hàng COD khỏi cước dịch vụ, đồng thời phát hiện lệch giữa tiền khách đã trả và tiền nhân viên bàn giao.
- Viết tiêu chí nghiệm thu đủ rõ để kho, giao nhận, kế toán và đội phát triển cùng kiểm tra.

## 1. Bối cảnh và phạm vi tình huống

Một đơn có ba kiện: hai kiện giao thành công, kiện còn lại bị từ chối và được chuyển hoàn. Bảng cước đang tính nhầm cả sự kiện giao, khối lượng hoàn và tiền thu hộ. Nhiệm vụ của người phân tích nghiệp vụ là xác định khoản nào được tính, khoản nào phải loại, bằng chứng nào còn thiếu và điều kiện nào cho phép khóa đối soát.

Tất cả mã, đơn giá, chứng từ và ngày giờ dưới đây là giả định phục vụ học tập. Hàng là hàng tiêu dùng thông thường, không nguy hiểm. Các bên được phép xem các bản ghi dùng để đối soát trong tình huống. Đơn vị tiền là đồng Việt Nam, khối lượng là kg, kích thước là cm. Bài tập bỏ qua thuế, không trình bày quy định về hóa đơn hay đưa ra báo giá thực tế. Toàn bộ thời gian dùng UTC+7.

## 2. Nhận diện đúng đối tượng trước khi tính cước

| Đối tượng | Mã trong bài | Ý nghĩa và giới hạn |
|---|---|---|
| Đơn hàng | DH-101 | Yêu cầu mua ba phần hàng; không đồng nghĩa với một kiện vật lý |
| Vận đơn chiều đi | VD-101 | Hồ sơ vận chuyển từ người gửi tới người nhận, gồm ba kiện |
| Kiện hàng | K01, K02, K03 | Ba đơn vị đóng gói có mã quét riêng; mỗi kiện chứa trọn một phần hàng trong bài |
| Lần giao | LG-01, LG-02, LG-03 | Ba kết quả xử lý tại địa chỉ nhận, mỗi lần gắn một kiện trong dữ liệu này |
| Hồ sơ/vận đơn hoàn | VH-101 | Theo dõi riêng hành trình hoàn K03, liên kết với VD-101 |
| Bảng kê thu hộ | BK-COD-101 | Đối chiếu tiền khách đã trả với tiền nhân viên bàn giao và tiền phải trả người gửi |
| Bảng kê cước nháp | BK-CUOC-101 | Các khoản dịch vụ đang chờ kiểm tra, chưa phải kết quả được duyệt |

Trong tình huống này, người gửi đã cho phép người nhận nhận từng kiện và trả tiền riêng cho phần nhận. Không mở kiện, không giao một phần hàng bên trong cùng một kiện. Nếu hệ thống chỉ có một trường “COD của đơn” mà không phân bổ tới kiện hoặc phần hàng được nhận, nó không đủ dữ liệu để xử lý ca này một cách tin cậy.

Không kết luận “đơn đã giao đủ” khi K01 được giao. Cũng không kết luận “đơn đã hoàn” khi K03 bắt đầu chuyển hoàn. K01 và K02 vẫn đã giao, K03 mới là phần hoàn. Một lần giao thất bại không tự động chứng minh hàng đã trở về người gửi.

## 3. Hồ sơ đầu vào

### 3.1. Hàng nhận vận chuyển và tiền phải thu theo phần hàng

Ngày 09/09/2026, kho nhận đủ ba kiện và xác nhận các số đo sau. Không có thay đổi khối lượng hợp lệ trong hành trình hoàn.

| Kiện | Khối lượng thực | Kích thước dài × rộng × cao | Tiền hàng COD của kiện | Kết quả cuối kỳ |
|---|---:|---|---:|---|
| K01 | 1,7 | 20 × 20 × 20 | 400.000 | Giao thành công |
| K02 | 1,2 | 25 × 20 × 10 | 300.000 | Giao thành công |
| K03 | 2,1 | 30 × 20 × 20 | 300.000 | Đã hoàn tới người gửi |
| Tổng | 5,0 | Không cộng kích thước các kiện | 1.000.000 | Giao hai kiện, hoàn một kiện |

Tiền COD trên chứng từ tạo đơn là 1.000.000 đồng. Đây là số dự kiến nếu nhận đủ, không phải số mặc định phải chuyển cho người gửi khi khách chỉ nhận K01 và K02.

### 3.2. Thỏa thuận cước giả định: phiên bản BG-09

BG-09 có hiệu lực với lô được nhận ngày 09/09/2026. Người gửi chịu toàn bộ cước; khách nhận chỉ trả tiền hàng của các kiện thực nhận. Không có tiền vận chuyển thu thêm từ người nhận.

| Quy tắc | Nội dung được áp dụng trong bài |
|---|---|
| Q-KL: khối lượng tính cước | Mỗi kiện lấy số lớn hơn giữa khối lượng thực và khối lượng quy đổi `dài × rộng × cao / 5.000`; sau đó làm tròn lên bội số 0,5 kg cho từng kiện |
| Q-DI: cước chiều đi | Một lần cho VD-101: 30.000 đồng phí nền + 10.000 đồng × tổng kg tính cước của các kiện đã nhận tại kho |
| Mốc ghi nhận chiều đi | Kho xác nhận nhận đủ hàng và vận chuyển được thực hiện; kiện giao thất bại rồi hoàn không làm mất cước chiều đi đã phát sinh |
| Q-HOAN: cước hoàn | Với mỗi kiện được hoàn thành công tới người gửi: 20.000 đồng + 5.000 đồng × kg tính cước của chính kiện đó |
| Mốc ghi nhận hoàn | Có xác nhận người gửi nhận lại kiện. Quyết định hoàn hoặc quét nhập kho hoàn chưa đủ để ghi nhận cước hoàn theo BG-09 |
| Q-COD: phí dịch vụ thu hộ | `max(5.000; 1% × tiền COD thực thu hợp lệ)`; tính một lần trên tổng COD thực thu hợp lệ của VD-101 trong bảng kê này |
| COD thực thu hợp lệ | Số khách đã trả cho các kiện giao thành công, có bằng chứng được xác nhận. Không bao gồm phần chưa nhận, bản ghi trùng hoặc bản ghi đã bị hủy bằng điều chỉnh hợp lệ |
| Không có trong thỏa thuận | Phí giao thất bại, phí quét mã, phí đồng bộ lại, phí tạo mã hoàn, phí lưu kho và phụ phí khác đều không được tự thêm |
| Bù trừ cước với COD | Được phép khi cước đã duyệt và COD đã đối soát xong; không được chốt lệnh trả tiền khi còn lệch tiền chưa xử lý |

VH-101 là hồ sơ hoàn của K03, không phải một đơn gửi mới để tính lại phí nền chiều đi. Bài chỉ có một đợt chốt cho VD-101, không có tranh chấp do biểu phí đổi giữa chừng, không có giảm giá hay phụ phí khác. Mức tối thiểu COD được áp dụng sau khi cộng COD của hai kiện, không áp dụng riêng cho từng kiện hoặc từng lần giao.

### 3.3. Nhật ký giao nhận và đồng bộ

Các bản ghi giữ cả thời điểm nghiệp vụ trên thiết bị và thời điểm hệ thống nhận dữ liệu. Một bản ghi điều chỉnh không xóa lịch sử cũ.

| Bản ghi | Thời điểm nghiệp vụ | Thời điểm hệ thống nhận | Đối tượng, sự kiện và bằng chứng |
|---|---|---|---|
| E01 | 09/09 08:00 | 09/09 08:01 | Kho nhận K01, K02, K03 vào VD-101; đủ cân, đo và bàn giao |
| E10 | 10/09 10:00 | 10/09 10:01 | LG-01: giao K01, khách trả 400.000; POD-01 xác nhận nhận hàng và số tiền |
| E11 | 10/09 10:12 | 10/09 11:05 | LG-02: giao K02 khi thiết bị mất mạng; khách trả 300.000; POD-02 hợp lệ, mã sự kiện thiết bị `DEV-202` |
| E12 | 10/09 10:15 | 10/09 10:16 | LG-03: khách từ chối K03; không giao, không thu tiền; có lý do và biên bản BG-03 |
| E13 | 10/09 10:17 | 10/09 10:18 | Nhân viên nhập nhầm “giao thành công K03, thu 300.000”; không có POD hợp lệ |
| E14 | 10/09 10:30 | 10/09 10:31 | Điều chỉnh được phê duyệt, tham chiếu E13: hủy hiệu lực kết quả giao và số COD của E13; giữ kết quả thất bại theo E12 |
| E15 | 10/09 10:45 | 10/09 10:46 | Người gửi chấp thuận hoàn K03; tạo VH-101 và bảng kê bàn giao hoàn BH-101 |
| E16 | 10/09 10:12 | 10/09 11:06 | Gửi lại từ thiết bị, cùng `DEV-202`, cùng LG-02 và POD-02 như E11; không phải một lần giao nữa |
| E17 | 10/09 16:00 | 10/09 16:01 | Kho hoàn nhận K03, đối chiếu BH-101; chưa giao lại cho người gửi |
| E18 | 11/09 15:00 | 11/09 15:02 | Người gửi nhận lại K03; phiếu hoàn PH-101 ghi đúng mã kiện và có xác nhận hợp lệ |

Thời điểm chốt dữ liệu kiểm tra là 11/09/2026 lúc 18:00. E18 đã nằm trong kỳ. POD là bằng chứng giao hàng; ở đây POD-01 và POD-02 đã được kiểm tra hợp lệ, không chỉ là một nhãn trạng thái trên màn hình.

**Các hệ quả cần giữ nguyên:**

- E11 đến sau E15 nhưng việc giao K02 thực tế xảy ra trước quyết định hoàn K03. Dữ liệu đồng bộ muộn không biến K02 thành kiện hoàn.
- E16 là bản gửi lại của E11. Không tăng số kiện giao, số lần thu tiền hoặc số lần tính phí.
- E13 còn trong nhật ký để truy vết nhưng không còn hiệu lực nghiệp vụ sau E14. Không cộng COD từ E13.
- E15 chỉ mở quá trình hoàn; E17 chỉ xác nhận bàn giao tại kho hoàn. Với BG-09, phải đến E18 mới đủ mốc tính phí hoàn.
- Không lấy bản ghi đến máy chủ sau cùng để ghi đè trạng thái toàn bộ đơn. Phải xét đối tượng, quan hệ điều chỉnh, bằng chứng và chuỗi bàn giao của từng kiện.

### 3.4. Bảng kê tiền nhân viên bàn giao

Đến 11/09 lúc 17:00, kế toán nhận bảng kê tiền sau, có chứng từ bàn giao tiền tương ứng:

| Nguồn | COD theo POD hợp lệ | Tiền đã bàn giao và được xác nhận nhận | Chênh lệch thiếu |
|---|---:|---:|---:|
| K01, POD-01 | 400.000 | 400.000 | 0 |
| K02, POD-02 | 300.000 | 290.000 | 10.000 |
| K03 | 0 | 0 | 0 |
| Tổng | 700.000 | 690.000 | 10.000 |

Bằng chứng khách trả 300.000 cho K02 đã được xác nhận. Bài không cung cấp chứng từ nộp bổ sung 10.000 đồng, khoản bồi hoàn hay quyết định xử lý thiếu tiền. Vì vậy, không được tự giả định khoản thiếu đã được thu hồi, được miễn hoặc được trừ vào tiền người gửi.

### 3.5. Bảng cước nháp đang cần kiểm tra

| Dòng | Nội dung hệ thống đang ghi | Số tiền nháp |
|---|---|---:|
| C01 | Cước chiều đi VD-101: 30.000 + 10.000 × 6,0 kg | 90.000 |
| C02 | Phí giao thất bại K03 | 15.000 |
| C03 | Cước hoàn K03: 20.000 + 10.000 × 2,5 kg | 45.000 |
| C04 | Phí nền chiều đi mới khi tạo VH-101 | 30.000 |
| C05 | Phí COD: 1% × COD tạo đơn 1.000.000 | 10.000 |
| C06 | Phí COD tối thiểu bổ sung vì nhận lại sự kiện DEV-202 | 5.000 |
| Tổng nháp | | 195.000 |

Đây là bảng kê cần kiểm tra, không phải chỉ thị phải thu đủ các dòng trên.

## 4. Sản phẩm mẫu: kiểm tra đầu-cuối VD-101

Sản phẩm hoàn chỉnh là hồ sơ kiểm tra cước và COD cho toàn bộ tình huống ở mục 3, từ xác thực sự kiện đến đề nghị duyệt cước và quyết định giữ khóa thanh toán. Các yêu cầu sau được giải trọn vẹn ngay trong sản phẩm mẫu; phần Bài thực hành ở cuối bài dùng các ca độc lập để tự giải.

### 4.1. Yêu cầu xử lý

#### Yêu cầu 1. Chốt kết quả vận hành

Lập bảng cho K01, K02, K03 với các cột: kết quả giao, kết quả hoàn, COD hợp lệ, bằng chứng quyết định. Sau đó mô tả kết quả của DH-101, VD-101 và VH-101 mà không dùng một trạng thái chung sai cho cả ba kiện.

#### Yêu cầu 2. Kiểm tra khối lượng và cước

1. Tính khối lượng quy đổi và khối lượng tính cước của từng kiện theo Q-KL.
2. Tính cước chiều đi, cước hoàn và phí COD đúng theo BG-09.
3. Đánh dấu từng dòng C01–C06 là giữ, sửa hay loại; ghi quy tắc và bằng chứng đi kèm.
4. Tính tổng cước đúng và mức chênh so với bảng nháp.

#### Yêu cầu 3. Đối soát tiền

Phân biệt bốn đại lượng: COD dự kiến ban đầu, COD khách thực trả hợp lệ, tiền thực nhận từ nhân viên và tiền ròng dự kiến trả người gửi sau bù trừ cước. Chỉ ra phần nào đã xác định được, phần nào chưa đủ điều kiện chốt. Không lấy số dự kiến để che khoản thiếu tiền thực tế.

#### Yêu cầu 4. Thiết kế điểm kiểm soát

Viết ít nhất một quy tắc cho mỗi rủi ro: đồng bộ trùng, đến sai thứ tự, cập nhật nhầm kết quả giao, ghi nhận hoàn quá sớm và thiếu tiền COD. Với mỗi quy tắc, nêu đầu vào, quyết định của hệ thống và bằng chứng cần giữ.

#### Yêu cầu 5. Soạn kết luận kiểm tra ngắn

Kết luận cần cho biết tổng cước đề nghị duyệt, các khoản phải sửa, số COD còn lệch, chủ thể cần xử lý tiếp và điều kiện mở khóa đối soát. Không kết luận “đã thanh toán xong” khi chỉ mới tính xong cước.

---

### 4.2. Kết quả và lập luận

#### 4.2.1. Kết quả theo từng cấp đối tượng

| Đối tượng | Kết quả có thể xác nhận tại giờ chốt | Căn cứ |
|---|---|---|
| K01 | Đã giao, COD 400.000 | E10, POD-01 |
| K02 | Đã giao, COD 300.000; thiếu bàn giao tiền 10.000 là vấn đề đối soát riêng | E11 hợp lệ, POD-02; E16 bị nhận diện là bản gửi lại |
| K03 | Giao thất bại, sau đó hoàn thành hoàn; COD bằng 0 | E12, điều chỉnh E14, PH-101 tại E18 |
| DH-101 | Kết thúc xử lý vận chuyển với kết quả giao một phần, phần còn lại đã hoàn | Hai kiện giao và một kiện hoàn đã có kết quả cuối |
| VD-101 | Đã kết thúc hành trình liên quan, kết quả hỗn hợp: giao K01/K02, hoàn K03 | Không gộp thành “giao đủ” hay “hoàn toàn bộ” |
| VH-101 | Hoàn K03 thành công | E18 và PH-101; vẫn liên kết VD-101 |
| BK-COD-101 | Chưa đối soát xong, còn thiếu 10.000 | POD hợp lệ 700.000, bàn giao tiền 690.000 |

Các tên trạng thái trên là mô tả nghiệp vụ, không bắt buộc là mã trạng thái của một sản phẩm phần mềm. Điều quan trọng là không để việc đóng hành trình vận chuyển tự động đóng công nợ hoặc che khoản thiếu COD.

#### 4.2.2. Khối lượng tính cước

Áp dụng riêng từng kiện:

```text
Khối lượng quy đổi = dài × rộng × cao / 5.000
Khối lượng trước làm tròn = max(khối lượng thực; khối lượng quy đổi)
Khối lượng tính cước = làm tròn lên bội số 0,5 kg
```

| Kiện | Quy đổi | Lớn hơn giữa thực và quy đổi | Sau làm tròn |
|---|---:|---:|---:|
| K01 | 20 × 20 × 20 / 5.000 = 1,6 | 1,7 | 2,0 |
| K02 | 25 × 20 × 10 / 5.000 = 1,0 | 1,2 | 1,5 |
| K03 | 30 × 20 × 20 / 5.000 = 2,4 | 2,4 | 2,5 |
| Tổng | | | 6,0 |

Không lấy tổng khối lượng thực 5,0 kg để tính chiều đi. Cũng không cộng khối lượng của các kiện rồi mới làm tròn, vì BG-09 yêu cầu làm tròn từng kiện. Chiều hoàn chỉ có K03 nên cơ sở tính cước hoàn là 2,5 kg, không phải 6,0 kg của cả vận đơn.

#### 4.2.3. Ba nhóm cước hợp lệ

**Cước chiều đi:**

```text
30.000 + 10.000 × (2,0 + 1,5 + 2,5)
= 30.000 + 60.000
= 90.000 đồng
```

Kho đã nhận và thực hiện vận chuyển cả ba kiện. Theo thỏa thuận của bài, cước chiều đi không chỉ tính trên hai kiện giao được. Không có điều khoản hoàn lại phần cước chiều đi của K03.

**Cước hoàn:**

```text
20.000 + 5.000 × 2,5
= 32.500 đồng
```

Chỉ K03 có hồ sơ hoàn và đã được người gửi xác nhận nhận lại. Nếu thời điểm chốt là 10/09 lúc 18:00, mới có E17, thì cước hoàn chưa đủ mốc ghi nhận theo BG-09. Không được suy rộng kết luận đó sang kỳ chốt 11/09 đã có E18.

**Phí thu hộ:**

```text
COD thực thu hợp lệ = 400.000 + 300.000 + 0 = 700.000
Phí COD = max(5.000; 1% × 700.000)
        = max(5.000; 7.000)
        = 7.000 đồng
```

Phí không tính trên 1.000.000 đồng ban đầu, cũng không tính trên 690.000 đồng đã bàn giao. Trong dữ kiện này, 700.000 là tiền khách thực trả có bằng chứng; 10.000 thiếu là khoản lệch trách nhiệm bàn giao tiền, không phải một lần giao hàng bị hủy. Đổi COD của K02 thành 290.000 chỉ để khớp sổ sẽ làm sai sự kiện đã được xác nhận.

**Tổng cước đúng:**

```text
90.000 + 32.500 + 7.000 = 129.500 đồng
```

#### 4.2.4. Quyết định với từng dòng bảng kê nháp

| Dòng | Quyết định | Số tiền đúng | Chênh so với nháp | Lý do |
|---|---|---:|---:|---|
| C01 | Giữ | 90.000 | 0 | Đúng Q-DI và tổng 6,0 kg đã kiểm tra |
| C02 | Loại | 0 | -15.000 | BG-09 không có phí giao thất bại; một sự kiện thất bại không tự tạo quyền thu phí |
| C03 | Sửa | 32.500 | -12.500 | Đúng kiện và mốc hoàn nhưng áp sai đơn giá; phải là 5.000/kg |
| C04 | Loại | 0 | -30.000 | Mã hoàn liên kết không phải đơn gửi mới; BG-09 không cho thu thêm phí nền này |
| C05 | Sửa | 7.000 | -3.000 | Chỉ tính trên 700.000 COD hợp lệ, áp tối thiểu một lần |
| C06 | Loại | 0 | -5.000 | E16 chỉ gửi lại E11; không phải lần thu hộ mới và không có phí đồng bộ lại |
| Tổng | | 129.500 | -65.500 | 195.000 − 65.500 = 129.500 |

Khi bảng mới chỉ là nháp, sửa theo luồng duyệt nháp và giữ dấu vết thay đổi. Nếu một chứng từ đã được khóa hoặc phát hành trong hệ thống thật, phải dùng cơ chế điều chỉnh được phê duyệt của hệ thống, không sửa lùi lịch sử như thể bảng sai chưa từng tồn tại.

#### 4.2.5. Đối soát COD và điều kiện thanh toán

| Đại lượng | Giá trị | Cách hiểu |
|---|---:|---|
| COD dự kiến khi tạo đơn | 1.000.000 | Gồm cả 300.000 của K03 mà khách không nhận |
| COD thực thu hợp lệ | 700.000 | Theo POD-01 và POD-02, đã loại E13 và E16 |
| Tiền đã nhận từ nhân viên | 690.000 | Theo chứng từ bàn giao tiền, không suy ra từ trạng thái giao |
| Thiếu tiền phải làm rõ | 10.000 | 700.000 − 690.000 |
| Cước đề nghị duyệt | 129.500 | Chi phí dịch vụ của người gửi, tách khỏi tiền hàng |
| Tiền ròng dự kiến cho người gửi | 570.500 | 700.000 − 129.500, chỉ là số dự kiến khi đủ điều kiện bù trừ |

Hai phép đối chiếu độc lập:

```text
Tiền khách đã trả hợp lệ − tiền nhân viên đã bàn giao
= 700.000 − 690.000 = 10.000 thiếu

COD phải trả người gửi − cước được phép bù trừ
= 700.000 − 129.500 = 570.500 dự kiến trả ròng
```

Có thể kết thúc kiểm tra phần cước với số đề nghị duyệt 129.500 đồng vì các mốc dịch vụ đã đủ. Không được vì vậy đánh dấu BK-COD-101 “đã khớp” hoặc phát lệnh thanh toán cuối cùng. Theo thỏa thuận của bài, bù trừ cuối bị giữ lại đến khi chênh lệch COD được xử lý hợp lệ.

Số `690.000 − 129.500 = 560.500` chỉ phản ánh tiền hiện có sau khi trừ cước nếu nhìn theo tiền thực nhận. Nó không tự trở thành số thanh toán đủ cho người gửi và không làm biến mất nghĩa vụ xử lý 10.000 thiếu. Bài không cho phép tự chọn thanh toán một phần hoặc chuyển phần thiếu cho người gửi chịu.

Nếu có chứng từ bổ sung 10.000 hợp lệ và được đối soát sau đó, tiền bàn giao tăng thành 700.000, lệch bằng 0. Khi cước đã được duyệt và các điều kiện bù trừ khác của bảng kê đã đạt, số đề nghị thanh toán ròng là 570.500. Đây là nhánh giả định để kiểm thử, không phải sự kiện đã xảy ra trong hồ sơ đầu vào.

### 4.3. Vì sao chọn các điểm thiết kế này?

| Điểm phân tích thiết kế | Lựa chọn và lý do | Cách kiểm chứng trong sản phẩm |
|---|---|---|
| Đơn vị theo dõi kết quả | Theo từng kiện và lần giao, rồi tổng hợp về vận đơn; nếu chỉ giữ một trạng thái đơn sẽ mất kết quả giao một phần | K01/K02 đã giao, K03 đã hoàn nhưng COD K03 vẫn bằng 0 |
| Hiệu lực sự kiện và nguồn tính tiền | Tách bản ghi được nhận khỏi nghiệp vụ có hiệu lực, giữ liên kết E13/E14 và nhận diện E11/E16 là cùng sự kiện | Chạy lại nhật ký không đổi số kiện giao, tổng COD 700.000 hoặc tổng cước 129.500 |
| Phí dựa trên mốc dịch vụ và BG-09 | Chỉ ghi phí được thỏa thuận, đúng phiên bản và đúng mốc; tạo mã hoàn không đồng nghĩa với cung cấp một dịch vụ chiều đi mới | C02/C04/C06 bị loại, C03 chỉ ghi 32.500 sau PH-101 |
| Tách khóa cước và khóa tiền | Có thể đề nghị duyệt cước khi đủ chứng từ dịch vụ nhưng giữ khóa thanh toán khi tiền bàn giao còn thiếu | Cước 129.500 đã xác định; 10.000 thiếu vẫn mở và 570.500 chỉ là tiền ròng dự kiến |

Nhánh biên của sản phẩm có hai điểm dừng rõ ràng: trước E18 chưa đủ mốc tính phí hoàn, sau E18 đã đủ mốc nhưng vẫn chưa được chốt tiền vì COD chưa khớp. Nếu có chứng từ bổ sung 10.000 hợp lệ thì chỉ thay đổi trạng thái đối soát tiền; không tạo thêm POD, COD khách trả hay phí COD. Các bảng quy tắc, tiêu chí nghiệm thu và mẫu kết luận ở mục 5–7 là phần bàn giao tiếp theo của cùng hồ sơ này.

## 5. Dữ liệu và điểm kiểm soát cần có

Không cần thiết kế lại toàn bộ hệ thống. Chỉ cần mô tả đủ dữ liệu phục vụ vận hành và đối soát ca này.

### 5.1. Liên kết chứng từ tối thiểu

```mermaid
flowchart TD
    A["DH-101: đơn hàng ba phần"] --> B["VD-101: vận đơn chiều đi"]
    B --> C["K01 - LG-01 - POD-01: giao, COD 400.000"]
    B --> D["K02 - LG-02 - POD-02: giao, COD 300.000"]
    B --> E["K03 - LG-03: giao thất bại, COD 0"]
    E --> F["VH-101 - PH-101: người gửi nhận lại K03"]
    C --> I["Tổng COD hợp lệ theo POD: 700.000"]
    D --> I
    B --> G["Kiểm tra BG-09, cân đo và mốc dịch vụ"]
    F --> G
    I --> G
    G --> H["Bảng cước đề nghị duyệt: 129.500"]
    I --> J["Đối soát COD: còn thiếu 10.000"]
    K["Chứng từ bàn giao tiền: 690.000"] --> J
    H --> L{"Cước duyệt, COD khớp và có quyền bù trừ?"}
    J --> L
    L -->|Chưa đủ| M["Giữ khóa, xử lý lệch và giữ bằng chứng"]
    L -->|Đủ điều kiện| N["Đề nghị thanh toán ròng theo bảng kê đã duyệt"]
```

Mỗi dòng cước nên truy được tới: mã người chịu phí, vận đơn gốc, kiện nếu tính theo kiện, loại phí, phiên bản biểu phí, cơ sở tính, đơn vị, số lượng, đơn giá, mốc phát sinh và chứng từ nguồn. Dòng sửa phải giữ lý do và người phê duyệt theo phân quyền.

Mỗi dòng COD cần phân biệt số dự kiến, số thực thu có bằng chứng, số đã bàn giao và số đã trả người gửi. Không dùng một trường “đã thu” để lần lượt ghi đè cả bốn ý nghĩa.

### 5.2. Quy tắc xử lý ngoại lệ

| Rủi ro | Đầu vào phải xem | Quyết định nghiệp vụ | Dấu vết phải giữ |
|---|---|---|---|
| Quét/gửi lại trùng | Mã sự kiện thiết bị, kiện, lần giao, POD, nội dung nghiệp vụ | Nhận E16 như bản gửi lại của E11, không tạo kết quả giao hay phí mới | Liên kết bản nhận lại với sự kiện gốc, thời điểm nhận, kết quả chống trùng |
| Mất mạng, đến sai thứ tự | Thời điểm phát sinh, thời điểm nhận, chứng từ giao, quan hệ từng kiện | Chấp nhận E11 sau kiểm tra hợp lệ; không để trạng thái hoàn K03 ghi đè K02 | Cả hai thời điểm, thiết bị, lần giao và bằng chứng |
| Cập nhật sai trạng thái | E13, E14, E12, người duyệt, POD có/không | E13 mất hiệu lực; K03 không có COD hợp lệ | Bản sai, bản sửa, tham chiếu và lý do; không xóa bản sai |
| Hoàn chưa tới người gửi | Quyết định hoàn, nhập kho hoàn, xác nhận nhận lại | Không ghi cước hoàn tại E15/E17; ghi nhận một lần tại E18 theo BG-09 | Chuỗi bàn giao, mã K03, VH-101, PH-101 |
| Lệch tiền thu hộ | POD hợp lệ và chứng từ giao tiền | Mở chênh lệch 10.000, chuyển người phụ trách giao nhận và kế toán xử lý; giữ khóa đối soát cuối | Nguồn lệch K02, người bàn giao, số tiền, trạng thái xử lý và chứng từ bổ sung nếu có |

Không dùng quy tắc “một kiện chỉ được có một lần quét” để chống trùng: một kiện có thể được quét hợp lệ ở nhiều điểm bàn giao. Cũng không gom hai lần giao khác nhau chỉ vì cùng mã kiện. Chống trùng phải nhận diện cùng một nghiệp vụ được gửi lại, như cặp E11/E16 cùng `DEV-202` và LG-02.

Đối với phí, cần khóa nghiệp vụ riêng: Q-DI một lần cho vận đơn gốc; Q-HOAN một lần cho kiện trong hành trình hoàn này sau đúng mốc; Q-COD một kết quả tính trên tổng COD hợp lệ của vận đơn trong bảng kê này. Chạy lại tác vụ hoặc tạo lại bản in không được sinh thêm khoản thu. Khi dữ liệu nguồn được điều chỉnh hợp lệ, kết quả tính phải có phiên bản hoặc dòng chênh lệch, không cộng thêm nguyên khoản đã tính trước.

### 5.3. Ranh giới trách nhiệm

- Kho xác nhận hàng thực nhận, số đo và bàn giao hoàn; kho không tự sửa số tiền khách đã trả để khớp bảng tiền.
- Giao nhận cung cấp kết quả từng lần giao, POD, sự cố nhập sai và giải trình khoản bàn giao thiếu; việc nhập lại cần đúng quyền và có người duyệt theo quy trình.
- Bộ phận kiểm soát cước áp BG-09, kiểm tra chứng từ dịch vụ và loại phí không có căn cứ.
- Kế toán/đối soát xác nhận tiền đã nhận, theo dõi lệch 10.000 và chỉ mở khóa quyết toán khi có căn cứ xử lý. Chưa đủ dữ kiện để quy kết mất tiền hay gian lận.
- Người gửi nhận bảng kê đã phân tách phần hàng giao, phần hoàn, cước và COD. Không cần chia sẻ ảnh POD hoặc chi tiết cá nhân vượt quá phạm vi đối soát được phép.

## 6. Tiêu chí nghiệm thu cho ca này

| Mã | Điều kiện kiểm thử | Kết quả phải quan sát được |
|---|---|---|
| NT-01 | Nhập ba kiện và số đo ở mục 3.1, dùng BG-09 | Kg tính cước lần lượt 2,0; 1,5; 2,5; tổng 6,0; cước đi 90.000 |
| NT-02 | K01 giao, K02 chưa đồng bộ, K03 đang hoàn | Không đánh dấu cả đơn giao đủ hoặc cả đơn hoàn; hiển thị phần đang chờ bằng chứng theo kiện |
| NT-03 | E11 đồng bộ sau E15 | K02 được ghi giao đúng LG-02 sau xác thực; K03 vẫn là kiện hoàn; COD hợp lệ tổng 700.000 khi đủ dữ liệu |
| NT-04 | Nhận E16 cùng DEV-202 như E11 | Số kiện giao vẫn 2, COD vẫn 700.000, không sinh C06 hoặc một khoản phí COD mới |
| NT-05 | E13 tồn tại nhưng E14 đã được duyệt | K03 không tính là giao thành công; COD của E13 không tham gia tính phí hay công nợ; lịch sử E13/E14 còn xem được |
| NT-06 | Chỉ có E15 và E17, chưa có E18 | Cước hoàn chưa được ghi nhận theo BG-09; không dùng ngày tạo VH-101 làm bằng chứng hoàn tất |
| NT-07 | Bổ sung E18 và PH-101 hợp lệ trước giờ chốt | Cước hoàn K03 là 32.500 một lần; không tạo thêm phí nền 30.000 |
| NT-08 | Tính lại toàn bộ cước sau đồng bộ | Tổng vẫn 129.500; tối thiểu COD chỉ áp một lần trên tổng, không riêng cho mỗi kiện |
| NT-09 | POD hợp lệ 700.000, chứng từ bàn giao chỉ 690.000 | Lệch thiếu 10.000 được mở rõ nguồn K02; không giảm COD hợp lệ xuống 690.000; chưa khóa đối soát cuối |
| NT-10 | Người dùng cố chốt bù trừ khi lệch còn mở | Hệ thống từ chối chốt theo thỏa thuận, nêu khoản lệch; không chỉ hiện thông báo “lỗi dữ liệu” chung chung |
| NT-11 | Trong nhánh kiểm thử, có chứng từ nộp thêm 10.000 được xác nhận, cước đã duyệt | Lệch về 0, đề nghị trả ròng 570.500; không tăng COD khách trả hay tính lại phí COD thành hai lần |
| NT-12 | Chạy lại tác vụ tính phí/đối soát trên dữ liệu không đổi | Kết quả tiền và số dòng nghĩa vụ không tăng; có thể truy nguồn từng khoản và lịch sử lần chạy |

NT-11 là một nhánh riêng nối tiếp sau khi bổ sung chứng từ giả định, không được dùng để kết luận rằng dữ liệu gốc đã khớp. Tiêu chí nghiệm thu cần kiểm tra cả số tiền lẫn trạng thái và khả năng truy vết, không chỉ kiểm tra màn hình hiển thị tổng đúng.

## 7. Mẫu kết luận kiểm tra

> Đề nghị duyệt cước VD-101 là 129.500 đồng, gồm cước chiều đi 90.000, cước hoàn K03 32.500 và phí COD 7.000. Bảng nháp 195.000 đang cao hơn 65.500: loại C02, C04, C06; sửa C03 và C05. K01/K02 đã giao, K03 đã hoàn theo PH-101. COD khách thực trả hợp lệ là 700.000; tiền đã bàn giao được xác nhận là 690.000, còn thiếu 10.000 gắn với K02. Chuyển giao nhận và kế toán xử lý khoản lệch, chưa khóa đối soát hoặc phát lệnh thanh toán cuối. Tiền ròng dự kiến trả người gửi là 570.500 khi đủ điều kiện bù trừ và khoản lệch được xử lý hợp lệ.

Kết luận tốt cho phép người nhận hành động ngay: biết sửa dòng nào, giữ khoản nào, còn chờ chứng từ gì. Nó không đánh đồng “giao hàng xong”, “tính cước xong”, “đối soát xong” và “đã trả tiền”.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Lấy trạng thái đơn làm trạng thái của mọi kiện | Gộp sai cấp đối tượng, có thể thu cả COD của K03 hoặc xóa kết quả giao K01/K02 khi hoàn | Giữ kết quả từng kiện và lần giao; tổng hợp DH-101 thành giao một phần, phần còn lại đã hoàn |
| Chỉ dùng thời điểm máy chủ nhận dữ liệu để quyết định kết quả | Mất ngữ cảnh mất mạng; E11 đến muộn có thể bị diễn giải là giao sau khi toàn đơn đã hoàn | Đối chiếu cả thời điểm nghiệp vụ, thời điểm nhận, POD và mã kiện; E11 xác nhận K02 chứ không thay đổi K03 |
| Chỉ tính cước đi trên hai kiện giao được | Nhầm kết quả giao với phạm vi dịch vụ đã thực hiện, làm thiếu cước theo Q-DI | Áp BG-09 trên cả ba kiện kho đã nhận và vận chuyển: 6,0 kg, cước đi 90.000 |
| Thấy mã VH-101 mới liền tính thêm phí nền | Không nhận diện liên kết hoàn; tạo nghĩa vụ chiều đi lần hai dù không có trong thỏa thuận | Liên kết VH-101 với VD-101 và K03; loại C04, chỉ xét phí hoàn đúng mốc |
| Tính phí COD theo 1.000.000 tạo đơn hoặc 690.000 đã nộp | Trộn tiền dự kiến, tiền khách trả và tiền bàn giao; sai cả phí và trách nhiệm lệch tiền | Dùng COD có POD hợp lệ 700.000 cho Q-COD, ra 7.000; theo dõi riêng khoản thiếu 10.000 |
| Gộp phí dịch vụ thành tiền hàng đã thu | Cước và tiền giữ hộ có bản chất khác nhau; dễ báo đã trả đủ dù chưa được bù trừ | Tách cột cước 129.500, COD 700.000 và số ròng dự kiến 570.500; chỉ bù trừ khi đủ điều kiện |
| Sửa POD K02 từ 300.000 xuống 290.000 để hết lệch | Làm sai bằng chứng gốc, che thiếu bàn giao tiền và giảm nghĩa vụ với người gửi | Giữ POD-02 là 300.000, mở chênh 10.000; chỉ cập nhật việc xử lý lệch khi có chứng từ và phê duyệt hợp lệ |
| Mở khóa thanh toán ngay khi tổng cước đúng | Coi kiểm tra cước là đối soát tiền; khoản thiếu có thể bị chuyển sang người gửi chịu | Kiểm tra khóa COD độc lập; khi còn lệch 10.000 thì chặn chốt cuối, chỉ rõ người xử lý và bằng chứng cần bổ sung |

## Bài thực hành

Năm ca dưới đây độc lập với nhau và với VD-101; không cộng dồn tiền giữa các ca. Mọi mức phí đều giả định, hàng thông thường và các bản ghi đều được phép sử dụng để đối soát. Chỉ áp quy tắc ghi trong từng ca, không tự mang BG-09 sang ca khác.

### Bài 1. Kiểm tra cơ sở cước chiều đi

Vận đơn A có A1 nặng 0,9 kg, kích thước 20 × 10 × 10 cm; A2 nặng 1,1 kg, kích thước 30 × 20 × 10 cm. Quy đổi chia 5.000, lấy lớn hơn thực/quy đổi rồi làm tròn lên 0,5 kg cho mỗi kiện. Kho đã nhận và vận chuyển cả hai kiện; A1 giao thành công, A2 đang chuyển hoàn. Thỏa thuận tính chiều đi một lần: 20.000 + 8.000 × tổng kg tính cước đã nhận, không phụ thuộc giao thành công. Bảng nháp dùng 2,0 kg và ghi 36.000 đồng.

**Đầu ra:** Bảng thực/quy đổi/sau làm tròn của hai kiện, cước chiều đi đúng, chênh lệch với nháp và lý do không loại A2 khỏi cơ sở tính. Không tính cước hoàn hoặc COD vì ca không cung cấp quy tắc đó.

### Bài 2. Loại gửi lại và kết quả giao bị sửa

Vận đơn B có B1 giao tại LB1, POD-B1 xác nhận khách trả 250.000; sự kiện thiết bị DEV-B1 đến lúc 12:00 và gửi lại nguyên nội dung lúc 12:05 cùng mã, lần giao và POD. B2 có bản ghi nhập nhầm giao thành công 150.000, không có POD, sau đó có điều chỉnh được duyệt tham chiếu bản sai để giữ kết quả từ chối nhận, COD bằng 0. Phí thu hộ bằng max(5.000; 1% × tổng COD thực thu có bằng chứng), áp một lần cho B. Không có phí gửi lại dữ liệu.

**Đầu ra:** Danh sách nghiệp vụ được giữ/loại khỏi COD, tổng COD có hiệu lực, phí COD và một tiêu chí chống tính tiền hai lần khi chạy lại cùng dữ liệu.

### Bài 3. Xét mốc hoàn và dữ liệu mất mạng

Vận đơn hoàn C chỉ có C1 với khối lượng tính cước đã xác nhận là 2,0 kg. Phí hoàn là 18.000 + 4.000 × kg, chỉ phát sinh khi có xác nhận hợp lệ người gửi nhận lại. Đến giờ chốt 30/09 lúc 18:00, hệ thống chỉ có quét nhập kho hoàn lúc 15:00. Ngày 01/10 lúc 08:00 mới nhận bản ghi thiết bị: người gửi đã nhận C1 lúc 17:00 ngày 30/09, kèm phiếu hoàn hợp lệ. Quy trình yêu cầu kiểm tra chứng từ và phê duyệt mở lại kỳ trước khi bổ sung khoản phí vào kỳ đã khóa; chưa có phê duyệt mở lại trong dữ kiện.

**Đầu ra:** Quyết định có đủ căn cứ ghi phí tại lần chốt 18:00 hay chưa, số phí được tính khi xác nhận hoàn được kiểm tra, và cách xử lý kỳ đã khóa. Nêu hai mốc thời gian cần giữ; không giả định kỳ được tự mở lại.

### Bài 4. Tách nghĩa vụ COD khỏi tiền đang có

Vận đơn D có COD tạo đơn 1.200.000; phần hàng khách thực nhận có POD hợp lệ xác nhận trả 850.000; phần còn lại bị từ chối, không thu tiền. Chứng từ nộp tiền chỉ xác nhận 840.000; chưa có nộp bổ sung hay quyết định xử lý lệch. Cước đã duyệt là 75.000, người gửi chịu; được bù trừ nhưng chỉ chốt trả ròng sau khi COD khớp. Không có quyền trả một phần hoặc đẩy khoản thiếu sang người gửi.

**Đầu ra:** Năm số: COD dự kiến, COD hợp lệ, tiền đã nhận, thiếu tiền, tiền ròng dự kiến; trạng thái chốt thanh toán và bằng chứng cần có để gỡ chặn. Giải thích vì sao không chọn số ròng theo tiền hiện có làm số đã trả đủ.

### Bài 5. Lập bộ kiểm tra tổng hợp cho ca giao một phần

Vận đơn E gồm E-K1 tính cước 1,0 kg, E-K2 tính cước 2,0 kg; kho đã nhận và vận chuyển cả hai. E-K1 giao thành công, POD-E1 xác nhận thu 400.000; bản gửi lại cùng DEV-E1 có cùng nội dung. E-K2 bị từ chối phần COD 200.000; bản nhập nhầm giao thành công đã được điều chỉnh hợp lệ về từ chối. Kiện này mới vào kho hoàn, chưa có xác nhận người gửi nhận lại. Chứng từ tiền xác nhận đủ 400.000. Người gửi chịu cước; biểu phí chỉ có: chiều đi 25.000 + 7.000 × tổng kg đã nhận; hoàn 15.000 + 5.000 × kg kiện, chỉ sau khi người gửi nhận lại; COD max(4.000; 1% × COD hợp lệ), một lần/vận đơn. Không có phí thất bại, tạo mã hoàn hay đồng bộ. Chốt cuối chỉ khi mọi kiện có kết quả cuối, cước được duyệt và COD đã khớp.

**Đầu ra:** Bảng khoản được ghi nhận/chờ chứng từ/loại, tổng cước hiện đủ căn cứ đề nghị duyệt, số COD lệch, quyết định chốt cuối; ba tiêu chí Given–When–Then cho gửi lại dữ liệu, hoàn chưa đủ chứng từ và nhận đủ chứng từ hoàn trong nhánh tiếp nối riêng. Tính lại cước và tiền ròng dự kiến trong nhánh người gửi nhận E-K2 hợp lệ, không coi nhánh đó là dữ liệu gốc.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. **Bài 1:** A1 quy đổi 0,4 kg, max là 0,9 rồi làm tròn thành 1,0 kg; A2 quy đổi 1,2 kg, max là 1,2 rồi thành 1,5 kg. Tổng 2,5 kg; cước đi 20.000 + 8.000 × 2,5 = **40.000**, cao hơn nháp 4.000. A2 vẫn thuộc hàng đã nhận và vận chuyển nên không bị loại chỉ vì đang hoàn; nháp 2,0 kg không tuân thủ làm tròn từng kiện.
2. **Bài 2:** Giữ một nghiệp vụ B1/DEV-B1/POD-B1, loại bản gửi lại khỏi tổng hợp; bản sai của B2 còn trong lịch sử nhưng mất hiệu lực bởi điều chỉnh. COD hợp lệ **250.000**, phí **5.000** vì 1% chỉ bằng 2.500, thấp hơn tối thiểu. Tiêu chí: Given B đã tính phí, When nhận lại cùng DEV-B1 và chạy lại trên dữ liệu không đổi, Then COD vẫn 250.000 và chỉ có một nghĩa vụ phí 5.000. Không chặn mọi lần quét của B1 vì những lần bàn giao khác có thể hợp lệ.
3. **Bài 3:** Tại lần chốt 18:00 chưa đủ chứng từ nguồn để xác nhận hoàn thành nên **chưa được ghi nhận phí hoàn**, không lấy quét kho làm mốc thay thế. Sau khi kiểm tra phiếu đến muộn, số phí tính được là **26.000**. Giữ thời điểm nhận lại 30/09 17:00 và thời điểm máy chủ nhận 01/10 08:00; chuyển yêu cầu xử lý kỳ khóa theo quy trình. Khi chưa được duyệt mở lại, không tự chèn phí vào kỳ cũ. Nếu được duyệt thì bổ sung một điều chỉnh có dấu vết, không ghi hai lần vào cả hai kỳ. Đây là vấn đề bằng chứng đến muộn và quyền chỉnh kỳ, không phải hai lần hoàn.
4. **Bài 4:** COD dự kiến **1.200.000**; COD hợp lệ **850.000**; tiền đã nhận **840.000**; thiếu **10.000**; ròng dự kiến **775.000** = 850.000 − 75.000. Chặn chốt cuối vì COD chưa khớp. Giao nhận và kế toán đối chiếu chứng từ nộp bổ sung hoặc căn cứ xử lý lệch được duyệt theo thỏa thuận; không giảm POD. Số 765.000 = 840.000 − 75.000 chỉ là tiền hiện có sau cước, không chứng minh đã hoàn thành nghĩa vụ 775.000 với người gửi.
5. **Bài 5:**

   | Khoản | Quyết định hiện tại | Số tiền và lý do |
   |---|---|---|
   | Chiều đi | Đủ căn cứ đề nghị duyệt | 25.000 + 7.000 × 3,0 = **46.000** |
   | Hoàn E-K2 | Chờ chứng từ | Sẽ là **25.000** khi có xác nhận người gửi nhận lại; chưa ghi vào tổng hiện tại |
   | COD | Đủ căn cứ đề nghị duyệt một lần | max(4.000; 1% × 400.000) = **4.000** |
   | Phí thất bại/tạo mã/gửi lại | Loại | **0**, không được thỏa thuận |

   Tổng đủ căn cứ đề nghị duyệt hiện tại **50.000**. COD hợp lệ và tiền bàn giao cùng 400.000 nên lệch **0**, nhưng vẫn chặn chốt cuối vì E-K2 chưa có kết quả hoàn cuối và cước hoàn chưa đủ chứng từ. Ba tiêu chí:
   - Given DEV-E1 đã được chấp nhận, When gửi lại cùng sự kiện, Then COD vẫn 400.000 và phí COD vẫn một lần 4.000.
   - Given E-K2 mới vào kho hoàn, When kiểm tra cước, Then phí hoàn chờ chứng từ và chốt cuối bị chặn, dù COD đã khớp.
   - Given nhánh riêng bổ sung xác nhận người gửi nhận lại E-K2 hợp lệ, When kiểm tra và duyệt toàn bộ cước, Then phí hoàn là 25.000 một lần, tổng cước **75.000**, ròng dự kiến **325.000** = 400.000 − 75.000; chỉ đủ điều kiện chốt sau khi các kiểm soát còn lại đạt. Không đưa 200.000 bị từ chối vào COD.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một đơn giao một phần không thể được mô tả chính xác chỉ bằng một cờ “đã giao” cho mọi kiện?
2. Vì sao bằng chứng khách đã trả tiền không đồng nghĩa với bằng chứng công ty đã nhận tiền nhân viên bàn giao?
3. Cước chiều đi của kiện bị hoàn có luôn phải được miễn không? Cần xem căn cứ nào trước khi quyết định?
4. Có thể coi mọi lần quét cùng mã kiện là trùng lặp không? Đặc điểm nào làm E11/E16 khác với hai bàn giao hợp lệ?
5. Vì sao kho hoàn nhận kiện chưa đủ để kết luận người gửi đã nhận lại hàng, dù cả hai đều là “nhận hàng”?
6. Khi sửa một sự kiện giao sai, vì sao nên giữ liên kết điều chỉnh thay vì xóa bản sai và viết lại tổng tiền?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Không đủ cấp chi tiết.** Kết quả nhận hàng và thu tiền nằm ở từng kiện/phần hàng và từng lần giao. Một cờ chung có thể biến phần bị từ chối thành phần đã nhận; trạng thái đơn phải tổng hợp được kết quả hỗn hợp và phần còn chờ.
2. **Là hai lần bàn giao tiền khác nhau.** POD xác nhận nghĩa vụ khách đã thực hiện; chứng từ nộp tiền xác nhận tiền đã tới bên nhận bàn giao. Nếu chỉ dùng POD thay cho chứng từ tiền, sẽ bỏ sót khoản nhân viên còn phải làm rõ.
3. **Không có quy tắc miễn chung.** Phải xem phiên bản thỏa thuận, phạm vi dịch vụ và mốc ghi nhận. BG-09 thu theo hàng đã nhận và vận chuyển nên K03 vẫn nằm trong cước đi, dù sau đó phát sinh hành trình hoàn.
4. **Không.** Một kiện có nhiều sự kiện hợp lệ tại các nơi/lần bàn giao khác nhau. E11/E16 cùng mã thiết bị DEV-202, LG-02, POD-02 và nội dung nên là một nghiệp vụ gửi lại; chỉ cùng mã kiện thì chưa đủ kết luận trùng.
5. **Khác bên nhận trách nhiệm và khác điểm kết thúc hành trình.** Quét kho chỉ xác nhận hàng trong khâu hoàn; cần phiếu xác nhận đúng người gửi nhận đúng kiện để chứng minh dịch vụ hoàn đã đạt mốc của thỏa thuận.
6. **Để giải thích được số tiền và trách nhiệm qua lịch sử.** Liên kết bản sai/bản sửa/người duyệt cho phép xác định sự kiện nào còn hiệu lực và tính lại đúng mà không che mất nguồn sai hoặc tạo thêm khoản thu.

</details>

## Checklist nghiệm thu

- [ ] Đối chiếu DH-101, VD-101, K01–K03, LG-01–LG-03 và VH-101; không coi mã hoàn là một đơn chiều đi mới.
- [ ] Xác nhận quyền nhận từng kiện và phân bổ COD: K01 400.000, K02 300.000, K03 300.000 dự kiến nhưng không thực thu.
- [ ] Truy được số đo, quy đổi và làm tròn riêng từng kiện ra 2,0 / 1,5 / 2,5 kg; tổng cước đi dùng 6,0 kg.
- [ ] Truy được mỗi khoản cước tới BG-09, người chịu phí, mốc dịch vụ và chứng từ nguồn; không có dòng phí ngoài thỏa thuận.
- [ ] Xác minh E11/E16 chỉ đóng góp một lần giao và một lần thu COD; chạy lại dữ liệu không tăng số khoản phải thu.
- [ ] Giữ cả thời điểm nghiệp vụ và thời điểm nhận dữ liệu; E11 đến muộn không làm K02 thành kiện hoàn.
- [ ] Kiểm tra E14 hủy hiệu lực E13 nhưng không xóa lịch sử; COD của K03 bằng 0 và không tham gia phí COD.
- [ ] Kiểm tra chỉ PH-101 tại E18 cho phép ghi phí hoàn 32.500; E15/E17 riêng lẻ chưa đủ.
- [ ] Đối chiếu C01–C06 ra tổng 129.500, thấp hơn nháp 65.500; tối thiểu phí COD chỉ áp một lần trên 700.000.
- [ ] Hiển thị độc lập COD hợp lệ 700.000, tiền bàn giao 690.000 và lệch 10.000 của K02; chưa có chứng từ xử lý thì chặn chốt cuối.
- [ ] Ghi rõ 570.500 là ròng dự kiến, không phải tiền đã trả; nhánh nộp bổ sung có chứng từ không được ghi thành sự kiện gốc đã xảy ra.
- [ ] Phân quyền xem POD, bảng kê tiền và phê duyệt điều chỉnh theo nhiệm vụ; khi bàn giao kết quả chỉ chia sẻ chứng từ trong phạm vi đối soát được phép.

## Tổng kết

Điểm cốt lõi của bài không nằm ở phép cộng. Một bảng cước có thể cộng hoàn toàn đúng nhưng vẫn thu sai nếu lấy nhầm đối tượng, nhầm mốc dịch vụ hoặc nhầm sự kiện còn hiệu lực. Bắt đầu từ từng kiện và từng bằng chứng, rồi mới tổng hợp về vận đơn, đơn hàng và bảng thanh toán.

## Tài liệu tham khảo

Các nguồn sau hỗ trợ mô hình dữ liệu sự kiện, liên kết chứng từ và cấu trúc khoản tính tiền; không phải biểu phí cho VD-101. Mọi công thức và mốc ghi phí trong bài chỉ do thỏa thuận giả định BG-09 quy định.

1. [GS1 — EPCIS Standard 2.0](https://ref.gs1.org/standards/epcis/). Tra cứu dữ liệu sự kiện chuỗi cung ứng, phân biệt eventTime/recordTime và khai báo sự kiện sai để thiết kế dấu vết giao nhận, đồng bộ muộn và sửa sai.
2. [UNECE / UN/CEFACT — BRS Buy-Ship-Pay Reference Data Model](https://unece.org/trade/documents/2019/08/brs-buy-ship-pay-reference-data-model-bsp-rdm). Tra cứu mô hình tham chiếu liên kết mua bán, vận chuyển và thanh toán khi phân tách đơn hàng, hồ sơ vận chuyển và đối soát tiền.
3. [UNECE — UN/EDIFACT D.24A, Invoice message INVOIC](https://service.unece.org/trade/untdid/d24a/trmd/invoic_c.htm). Tra cứu cấu trúc thông điệp chứng từ tính tiền và các tham chiếu, khoản điều chỉnh, tiền tệ để mô tả dữ liệu bảng kê cước; không dùng như hướng dẫn thuế hoặc yêu cầu hóa đơn tại Việt Nam.
