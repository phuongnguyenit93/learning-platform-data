# Phân loại nguyên nhân chênh lệch theo hồ sơ, dịch vụ và quyền lợi

> **Trọng tâm:** Một dòng đối soát có thể chênh vì liên kết hồ sơ, sự kiện dịch vụ hoặc bản dữ liệu quyền lợi được đem so sánh. Nhãn nguyên nhân phải đi cùng bằng chứng và phiên bản; nhãn đó không thay cho kết luận bên nào có trách nhiệm thanh toán.

## Mục tiêu học tập

- Phân biệt chênh lệch ở liên kết hồ sơ, sự kiện dịch vụ và bản dữ liệu quyền lợi.
- Chỉ rõ thông tin nào là quan sát, thông tin nào là giả thuyết nguyên nhân, thông tin nào chưa đủ bằng chứng.
- Phân loại cả trường hợp lệch tổng và trường hợp tổng bằng nhau nhưng lệch phân bổ hoặc phiên bản.
- Mô tả đầu ra có thể truy vết mà không tự chuyển nhãn chênh lệch thành quyết định có hiệu lực.

## 1. Phạm vi bài học

Bài này thuộc phần phân tích vận hành cơ sở y tế, tập trung vào cách BA mô tả và kiểm chứng việc phân loại chênh lệch trong đối soát bảo hiểm. Kiến thức BA nền tảng đã có trong BUSINESS_ANALYSIS nên không lặp lại quy trình khảo sát hay kỹ thuật viết yêu cầu chung.

Toàn bộ mã tham chiếu, nhãn, chu kỳ và số liệu bên dưới là dữ liệu lớp học. Các mã bắt đầu bằng `sim-` là chuỗi giả lập không trỏ tới hồ sơ, dịch vụ, hợp đồng hay người thật. Đơn vị **điểm-lớp** chỉ dùng kiểm tra tính nhất quán dữ liệu, không quy đổi ra tiền, quyền lợi hoặc giá dịch vụ. Không dùng tên nhãn trong bài làm mã nghiệp vụ chính thức.

Bài chỉ tạo kết quả phân loại chất lượng và nguồn gốc dữ liệu. Không xác định quyền lợi thực tế, nghĩa vụ thanh toán, quyết định thu tiền, hoàn tiền hay quyết định cung cấp dịch vụ. Không có biểu mẫu, thao tác nộp hồ sơ, cách tác động đến kết quả bảo hiểm, hoặc hướng dẫn pháp lý, tài chính, chẩn đoán và điều trị.

## 2. Đơn vị phân loại là gì?

### 2.1. Đừng bắt đầu từ một tổng cuối kỳ

Giả sử hai ảnh chụp dữ liệu cùng ghi tổng 100 điểm-lớp. Chúng vẫn có thể khác nhau về người được liên kết, lần phát sinh dịch vụ, phiên bản kết quả hoặc phần phân bổ ghi nhận cho từng bên. Ngược lại, hai tổng khác nhau có thể chỉ do lấy ảnh chụp ở hai mốc khác nhau.

Đơn vị phân loại nên là **một quan sát chênh lệch có phạm vi xác định**, thường gắn với một dòng dịch vụ và các tham chiếu nguồn của nó. Đơn vị này không nhất thiết trùng với một hồ sơ người bệnh, một lượt khám hay một thông điệp truyền nhận.

Trước khi ghi chênh lệch, phải biết hai phía đang so sánh:

1. Cùng đối tượng hay chỉ có chuỗi mã trông giống nhau?
2. Cùng lần phát sinh hay hai lần phát sinh độc lập?
3. Cùng loại đại lượng, đơn vị và mốc chốt dữ liệu?
4. Cùng cách biểu diễn sự kiện hủy, điều chỉnh và phiên bản thay thế?
5. Cùng bản dữ liệu phân bổ mô phỏng hay hai bản khác nhau?

Nếu một điều kiện chưa rõ, đầu ra hợp lệ là **chưa so sánh được**, không phải số chênh bằng 0 và cũng không phải mặc định lỗi của một bên.

### 2.2. Giữ đúng vai trò của từng đối tượng y tế

| Đối tượng | Vai trò trong phân loại | Suy luận phải tránh |
|---|---|---|
| Hồ sơ người bệnh | Điểm liên kết danh tính giả lập và lịch sử phiên bản | Hai mã gần giống hoặc cùng tên là cùng người |
| Lịch hẹn | Ý định bố trí thời gian, nguồn lực | Hai lịch trùng đồng nghĩa hai lượt khám hoặc hai khoản ghi nhận |
| Lượt khám | Một lần tiếp nhận/vận hành đã được ghi nhận | Dùng lịch hẹn thay cho định danh lượt khám |
| Chỉ định | Yêu cầu thực hiện dịch vụ, có vòng đời riêng | Chỉ định tồn tại nghĩa là dịch vụ đã hoàn thành |
| Lần phát sinh dịch vụ | Đối tượng cần phân biệt khi đếm dòng đối soát | Hai thông điệp gửi lại là hai lần dịch vụ |
| Kết quả | Đầu ra có thể có nhiều phiên bản của cùng lần dịch vụ | Kết quả sửa đổi luôn tạo thêm một dịch vụ |
| Dòng đối soát | Biểu diễn một phần dữ liệu đem so sánh, có tham chiếu tới các đối tượng trên | Một dòng đối soát tự chứng minh đầy đủ các liên kết nguồn |
| Ảnh chụp quyền lợi giả lập | Dữ liệu đầu vào lớp học để so sánh nhãn hoặc phân bổ | Ảnh chụp này là quyết định quyền lợi có hiệu lực |

Ví dụ, một kết quả được điều chỉnh từ `v1` sang `v2` nhưng giữ nguyên chỉ định và lần phát sinh. Chênh lệch trước mắt là **phiên bản dữ liệu được tham chiếu**. Muốn kết luận có sai khác dịch vụ phải có bằng chứng riêng về lần phát sinh, không chỉ đếm số bản kết quả.

## 3. Tách bốn lớp thông tin trên một quan sát

### 3.1. Hiện tượng nhìn thấy

Hiện tượng là mô tả có thể kiểm tra lại: hai nguồn ghi khác mã hồ sơ; một nguồn có hai bản tin cho cùng lần phát sinh; hai tổng bằng nhau nhưng phân bổ cho các bên khác nhau. Mô tả hiện tượng không gán lỗi và không giải thích vượt quá dữ liệu.

Ví dụ tốt: “Nguồn A tham chiếu `sim-m4q/v1`, nguồn B tham chiếu `sim-a7f/v1`; quan hệ giữa hai mã đang chờ xác nhận trong dữ liệu lớp học.”

Ví dụ không đạt: “Hồ sơ B sai nên phần ghi nhận cho người bệnh phải tăng.” Câu này vừa chưa chứng minh danh tính, vừa nhảy sang một quyết định ngoài phạm vi phân loại.

### 3.2. Nhóm nguyên nhân dự kiến

Nhóm nguyên nhân là giả thuyết được bằng chứng hỗ trợ ở mức hiện tại: liên kết hồ sơ, vòng đời dịch vụ hoặc phiên bản ảnh chụp quyền lợi. Một quan sát có thể có nhiều nhóm dự kiến, nhưng cần một trạng thái thể hiện rõ chưa xác minh.

### 3.3. Nguyên nhân dữ liệu đã kiểm chứng trong bài tập

Chỉ dùng khi có đủ tham chiếu để tái hiện khác biệt. Chẳng hạn, nhật ký giả lập cho thấy hai thông điệp có cùng định danh sự kiện nguồn và cùng lần phát sinh, nhưng một ảnh chụp đếm cả hai. Khi đó có thể xác nhận nguyên nhân **đếm lặp bản tin** trong mô hình lớp học.

Xác nhận nguyên nhân dữ liệu vẫn không có nghĩa được tự xóa bản ghi nguồn hoặc thay đổi phần phân bổ.

### 3.4. Kết luận có hiệu lực

Quyết định quyền lợi, trách nhiệm thanh toán, thu/hoàn thực tế và quyết định chăm sóc nằm ngoài mô hình bài học. Đầu ra phân loại không chứa trường tự phê duyệt các quyết định này. Cụm “đã kiểm chứng” trong bài chỉ nói đến quan hệ dữ liệu giả lập, không nói đến kết quả bảo hiểm.

## 4. Ba nhóm phân loại và bằng chứng tối thiểu

Các nhãn dưới đây do bài học định nghĩa để trao đổi trong lớp; chúng không thuộc hệ mã của cơ quan bảo hiểm hay chuẩn HL7.

### 4.1. Nhóm hồ sơ: đang so sánh đúng chuỗi đối tượng chưa?

| Nhãn lớp học | Dấu hiệu | Bằng chứng cần xem trong tập giả lập | Kết luận chưa được phép rút ra |
|---|---|---|---|
| `HS-LIENKET` | Khác hoặc thiếu tham chiếu hồ sơ/lượt khám | Tham chiếu hai nguồn, phiên bản, quan hệ liên kết đã được xác nhận hay còn chờ | Hai hồ sơ là một người; được tự gộp hồ sơ |
| `HS-PHIENBAN` | Cùng đối tượng nhưng khác phiên bản nguồn | Chuỗi trước/sau, mốc sự kiện, mốc ghi nhận và mốc chốt | Bản nhận sau luôn đúng với mọi mốc so sánh |
| `HS-THIEU-VET` | Không truy được đối tượng tạo ra dòng | Tham chiếu nguồn, dấu vết phát sinh, giới hạn quyền xem | Thiếu quyền xem đồng nghĩa dữ liệu không tồn tại |

Hồ sơ trùng cần đặc biệt thận trọng. Trước khi có xác nhận hợp lệ trong kịch bản giả lập, không tự hợp nhất hai chuỗi hồ sơ và không cộng gộp các dòng của chúng. Sau một sự kiện xác nhận gộp được cung cấp sẵn trong đề, vẫn giữ mã cũ, mã đích, phiên bản và người thực hiện giả lập để giải thích lịch sử. Phân loại chênh lệch không phải chức năng gộp hồ sơ.

Hai lịch hẹn trùng giờ cũng chưa đủ làm bằng chứng cho dịch vụ trùng. Cần đi tiếp theo liên kết tới lượt khám, chỉ định và lần phát sinh. Nếu chỉ có một lượt khám ghi nhận, bài toán trước mắt có thể thuộc dữ liệu đặt lịch chứ chưa phải dòng dịch vụ bị đếm lặp.

### 4.2. Nhóm dịch vụ: có cùng lần phát sinh và cùng vòng đời không?

| Nhãn lớp học | Dấu hiệu | Bằng chứng cần xem trong tập giả lập | Kết luận chưa được phép rút ra |
|---|---|---|---|
| `DV-LAP-BANTIN` | Một lần phát sinh xuất hiện nhiều lần do bản tin lặp | Định danh lần phát sinh, định danh sự kiện nguồn, bản tin nhận lại, quy tắc đếm của đề | Tự xóa một dịch vụ chỉ vì cùng tên |
| `DV-VONGDOI` | Khác tập sự kiện hoàn tất, hủy hoặc đảo ghi nhận | Chuỗi sự kiện, liên kết sự kiện đảo với bản gốc, mốc chốt | Có sự kiện hủy là đã hoàn tiền thực tế |
| `DV-DAILUONG` | Khác số lượng, đơn vị hoặc quy tắc làm tròn mô phỏng | Đại lượng gốc, đơn vị, quy tắc số học được nêu rõ trong đề | Tự chọn quy đổi hoặc mức giá ngoài đề |
| `DV-ANHXA` | Cùng lần phát sinh nhưng nhãn danh mục khác nhau | Phiên bản danh mục giả lập và tham chiếu ánh xạ được cung cấp | Đổi nhãn dịch vụ để tạo kết quả bảo hiểm mong muốn |

Một lần phát sinh có hai bản tin giống nhau khác với hai lần phát sinh có cùng nhãn dịch vụ. Phải định danh **lần phát sinh**, không chỉ nhóm theo tên dịch vụ, thời gian gần nhau hoặc số điểm-lớp giống nhau.

Với dịch vụ đã có sự kiện thu giả lập rồi bị hủy, theo dõi riêng ít nhất ba chuỗi: vòng đời dịch vụ, các điểm ghi nhận cho dòng dịch vụ, và các sự kiện thu/hoàn giả lập. Thay đổi một chuỗi không tự chứng minh thay đổi hai chuỗi còn lại. Bài học chỉ nhận diện khác biệt giữa các chuỗi và tham chiếu còn thiếu, không hướng dẫn thực hiện thu hay hoàn.

Nếu đề yêu cầu làm tròn, phải chỉ rõ làm tròn từng dòng hay làm tròn tổng. Không có quy tắc được cung cấp thì để mở nguyên nhân; không tự mượn một thông lệ bên ngoài để làm hai nguồn khớp nhau.

### 4.3. Nhóm quyền lợi: hai phía đang dùng cùng dữ liệu phân bổ giả lập chưa?

Trong bài, “quyền lợi” chỉ là tên một chiều dữ liệu của lớp học. Nó cho phép phát hiện khác biệt giữa hai bản mô phỏng, không cho phép xác định một người thật có hay không có quyền lợi.

| Nhãn lớp học | Dấu hiệu | Bằng chứng cần xem trong tập giả lập | Kết luận chưa được phép rút ra |
|---|---|---|---|
| `QL-PHIENBAN` | Hai nguồn dùng hai bản ảnh chụp khác nhau | Mã ảnh chụp, phiên bản, mốc mà đề yêu cầu đối chiếu | Phiên bản có số lớn hơn luôn là bản được chọn |
| `QL-NHAN` | Nhãn nhóm giả lập khác nhau | Hai nhãn nguồn và phiên bản bộ nhãn lớp học | Một nhãn tương ứng với diện hưởng thực tế nào |
| `QL-PHANBO` | Tổng bằng nhau nhưng điểm phân cho các bên khác nhau | Vectơ phân bổ từng bên, tổng, tham chiếu ảnh chụp nguồn | Phần nào là khoản phải thu hoặc phải trả thực tế |

Không suy ra quyền lợi từ tên dịch vụ, tên cơ sở, đặc điểm người bệnh hay một chuỗi mã bên ngoài dữ liệu lớp học. Khi bản dữ liệu giả lập chưa xác định, trạng thái là **chờ xác định bản so sánh**, không mặc định chuyển phần khác biệt sang người bệnh.

Đối với mỗi phía, mô hình có thể giữ một vectơ:

`[phần mô phỏng người bệnh, phần mô phỏng bên bảo hiểm, phần chưa phân bổ]`.

Tổng ba phần chỉ là phép kiểm tra cộng trong bài tập. Các phần phải có cùng đơn vị và cùng phạm vi trước khi cộng. Dữ liệu chưa có khác với số 0: không điền 0 để che thiếu thông tin hoặc để ép tổng khớp.

## 5. Một dòng có nhiều nguyên nhân thì xử lý mô hình thế nào?

### 5.1. Thứ tự phân tích không phải thứ tự quy trách nhiệm

Trình tự thuận tiện cho bài tập là xác định liên kết đối tượng trước, rồi lần phát sinh/vòng đời dịch vụ, sau đó mới đọc chênh lệch phân bổ. Đây là **quan hệ phụ thuộc của bằng chứng**, không phải quy tắc bảo hiểm.

Nếu chưa biết hai dòng thuộc cùng hồ sơ hoặc cùng lần phát sinh, sai khác phân bổ vẫn có thể được ghi nhận như hiện tượng nhưng chưa được tổng hợp như một chênh lệch so sánh hợp lệ. Ngược lại, khi liên kết đã rõ, cần kiểm tra cả ba chiều; không dừng ở nhóm lỗi đầu tiên.

```mermaid
flowchart TD
    A["Hai bản dữ liệu giả lập"] --> B{"Cùng đối tượng và phạm vi?"}
    B -->|Chưa rõ| C["Ghi hiện tượng và bằng chứng thiếu"]
    C --> D["Chưa so sánh được"]
    B -->|Đã rõ| E["Đối chiếu lần phát sinh và vòng đời"]
    E --> F["Đối chiếu ảnh chụp và vectơ phân bổ"]
    F --> G["Ghi nhóm chính, nhóm liên quan và mức kiểm chứng"]
    G --> H["Đầu ra phân loại dữ liệu lớp học"]
    H --> I["Không phát sinh quyết định quyền lợi, thu tiền hay chăm sóc"]
```

### 5.2. Nhóm chính, nhóm liên quan và triệu chứng

- **Nhóm chính** là điểm khác biệt đã có bằng chứng đủ rõ để giải thích quan sát trong phạm vi đang xét.
- **Nhóm liên quan** ghi các vấn đề khác cùng tồn tại hoặc cản trở việc giải thích đầy đủ.
- **Triệu chứng** là biểu hiện, chẳng hạn lệch 12 điểm-lớp. Không dùng số này làm tên nguyên nhân.

Ví dụ, một sự kiện hủy không có trong ảnh chụp A khiến tổng điểm dịch vụ khác nhau. Nếu hai phía đã thống nhất cùng mốc chốt và nhật ký chứng minh sự kiện tồn tại trong mốc đó, có thể ghi nhóm chính `DV-VONGDOI`. Nếu chưa thống nhất mốc, trước hết ghi nhóm dự kiến về phiên bản/mốc dữ liệu; chưa xác nhận “bỏ sót hủy”.

Nếu có hai nguyên nhân độc lập thì tạo hai quan sát liên kết tới cùng dòng, mỗi quan sát có bằng chứng và trạng thái riêng. Không ép một nguyên nhân giả để giải thích mọi khác biệt. Cũng không nhân bản toàn bộ số chênh cho từng nhãn rồi cộng chúng thành tổng ảnh hưởng.

### 5.3. Trạng thái phân loại

Một vòng đời tối thiểu có thể dùng trong mô hình lớp học:

1. **Mới ghi nhận:** có mô tả hai phía, chưa gán nguyên nhân chắc chắn.
2. **Chờ bằng chứng:** thiếu tham chiếu, thiếu quyền đọc hoặc chưa xác định được bản so sánh.
3. **Đã phân loại tạm:** có nhóm dự kiến, còn giả định cần kiểm chứng.
4. **Đã kiểm chứng dữ liệu:** tái hiện được nguyên nhân từ bằng chứng giả lập.
5. **Đã kết thúc phân loại:** ghi lại kết quả hoặc lý do chưa thể kết luận, kèm phiên bản đầu vào.

“Đã kết thúc phân loại” không đồng nghĩa dữ liệu nguồn đã sửa, bảo hiểm đã chấp thuận, tiền đã được chuyển hay dịch vụ được phép tiếp tục. Khi ảnh chụp nguồn thay đổi, có thể mở một phiên bản quan sát mới và liên kết tới phiên bản trước, thay vì ghi đè lịch sử.

## 6. Dữ liệu tối thiểu để giải thích một nhãn

Không cần sao chép nội dung hồ sơ hoặc kết quả chuyên môn vào hàng đợi phân loại. Một quan sát cần đủ những thành phần sau:

| Thành phần | Ý nghĩa trong lớp học |
|---|---|
| Định danh quan sát và phiên bản | Phân biệt quan sát mới với lần sửa phân loại |
| Tham chiếu A/B và phiên bản | Xác định chính xác hai bản đang so sánh |
| Đối tượng và lần phát sinh | Tránh nhầm người, lượt khám, chỉ định hoặc lần dịch vụ |
| Mốc sự kiện, mốc ghi nhận, mốc chốt | Giải thích dữ liệu đến muộn và hai cách nhìn theo thời gian |
| Đại lượng và đơn vị | Phân biệt điểm dịch vụ, phân bổ và sự kiện thu/hoàn giả lập |
| Hiện tượng và khả năng so sánh | Có thể tính chênh hay chỉ ghi khác biệt quan sát được |
| Nhóm chính/nhóm liên quan | Không mất các nguyên nhân đồng thời |
| Bằng chứng, phần còn thiếu, mức kiểm chứng | Giúp người khác tái hiện mà không dựa vào suy đoán |
| Người phân loại giả lập, người rà soát giả lập và lịch sử | Giữ dấu vết thay đổi nhãn |

Ví dụ minh họa cấu trúc, không phải biểu mẫu gửi đi hay cấu trúc FHIR:

```json
{
  "observationRef": "sim-n4u",
  "observationVersion": "v1",
  "sourceRefs": ["sim-f7w/v1", "sim-j2b/v1"],
  "occurrenceRef": "sim-t9h",
  "comparisonScope": "net-service-points-at-T2",
  "unit": "classroom-points-nonconvertible",
  "comparable": true,
  "observedA": 50,
  "observedB": 100,
  "deltaBMinusA": 50,
  "primaryCategory": "DV-LAP-BANTIN",
  "classificationState": "verified-in-fictional-dataset",
  "evidenceRefs": ["sim-e6d/v1", "sim-p8r/v1"],
  "authorityDetermination": "outside-classroom-model"
}
```

Một nhãn không có bằng chứng nên được lưu ở mức dự kiến. Tham chiếu bằng chứng phải chịu kiểm soát truy cập giống dữ liệu nguồn; có mã tham chiếu không có nghĩa người xem được quyền mở nội dung tương ứng.

## 7. Sản phẩm mẫu: cùng một kỳ nhưng năm dạng khác biệt

### 7.1. Dữ kiện và quy ước

Lớp học sử dụng hai ảnh chụp giả lập A và B, cùng được yêu cầu biểu diễn trạng thái tại mốc trừu tượng **T2**. Mọi số trong mục này đều là điểm-lớp. Dấu chênh được quy ước là `B - A`, chỉ dùng khi cùng đối tượng, đơn vị và phạm vi.

Các tham chiếu đầu vào:

- `sim-m4q/v1` và `sim-a7f/v1` là hai hồ sơ giả lập; quan hệ trùng đang chờ xác nhận, chưa có sự kiện gộp đã được phê duyệt trong đề.
- Hai lịch hẹn `sim-z8c` và `sim-u5k` bị trùng thời gian. Chỉ có lượt khám `sim-r3p`, liên kết với lịch `sim-z8c`. Không có dữ kiện về một lượt khám thứ hai.
- Lần phát sinh `sim-t9h` có một sự kiện nguồn `sim-e6d/v1` trị giá 50 điểm-lớp. Bản tin nhận lại `sim-p8r/v1` vẫn trỏ tới cùng sự kiện và cùng lần phát sinh. Theo quy ước đếm của đề, một sự kiện này đóng góp một lần vào tổng điểm dịch vụ.
- Lần phát sinh `sim-v6b` có sự kiện ghi nhận `+40` và sự kiện đảo `-40`, được liên kết rõ trong nhật ký giả lập; cả hai trước T2. A chỉ phản ánh sự kiện đầu, B phản ánh cả hai. Đề còn có một sự kiện thu giả lập riêng 40 điểm-lớp nhưng không cung cấp sự kiện hoàn tương ứng.
- Một dòng khác cùng lần phát sinh `sim-b2x` có tổng 60 ở cả hai nguồn. A phân bổ mô phỏng `[18, 42, 0]` theo `sim-c6w/v1`; B ghi `[30, 30, 0]` theo `sim-c6w/v2`. Đề chưa chỉ định bản ảnh chụp nào là bản so sánh cho chiều phân bổ.
- Kết quả `sim-y7n/v2` thay thế `sim-y7n/v1` và có dấu vết phiên bản giả lập. Cả hai gắn với cùng chỉ định, cùng lần phát sinh `sim-h8s`; không có sự kiện dịch vụ mới. A còn tham chiếu `v1`, B tham chiếu `v2`.

### 7.2. Bảng quan sát đầu vào

| Quan sát | Phạm vi | A | B | Thông tin cần giữ |
|---|---|---|---|---|
| `sim-g2c` | Dòng gắn với hai hồ sơ chưa xác nhận liên kết | 30 | 30 | Khác mã hồ sơ; chưa biết có cùng đối tượng |
| `sim-k8r` | Điểm dịch vụ thuần của `sim-t9h` tại T2 | 50 | 100 | B đếm bản tin nhận lại như sự kiện mới |
| `sim-q5v` | Điểm dịch vụ thuần của `sim-v6b` tại T2 | 40 | 0 | A thiếu phản ánh sự kiện đảo đã có trong mốc chốt |
| `sim-w9d` | Phân bổ của `sim-b2x` | `[18,42,0]` | `[30,30,0]` | Hai bản ảnh chụp phân bổ khác nhau |
| `sim-x3f` | Tham chiếu kết quả của `sim-h8s` | `v1`; 25 | `v2`; 25 | Cùng lần phát sinh; khác bản kết quả |

Không coi năm hàng này là năm khoản tiền. Chúng là năm quan sát về các chiều dữ liệu khác nhau. Không cộng vectơ phân bổ, điểm dịch vụ và số lần xuất hiện phiên bản thành một tổng chung.

### 7.3. Phân loại có giải thích

**Quan sát `sim-g2c`:** ghi `HS-LIENKET`, trạng thái chờ bằng chứng. Hai số 30 bằng nhau không xác nhận hai dòng cùng đối tượng. Chưa tính chênh so sánh và chưa đưa hàng này vào tổng các dòng đã ghép hợp lệ. Hai lịch hẹn trùng cũng không giải quyết được quan hệ danh tính.

**Quan sát `sim-k8r`:** hai bên đã cùng đối tượng, lần phát sinh và mốc chốt. Theo nhật ký và quy ước đếm được đề cung cấp, có thể kiểm chứng `DV-LAP-BANTIN`. Chênh điểm là `100 - 50 = +50`. Đầu ra là giải thích khác biệt trong dữ liệu, không phải lệnh xóa một khoản thu hoặc kết luận một bên có hành vi sai phạm.

**Quan sát `sim-q5v`:** ghi `DV-VONGDOI`, đã kiểm chứng trong tập giả lập. Chênh điểm dịch vụ thuần là `0 - 40 = -40`. B đã phản ánh cặp `+40` và `-40`, A chưa phản ánh sự kiện thứ hai. Sự kiện thu giả lập riêng vẫn phải được nhận diện là chuỗi khác. Vì đề không cung cấp sự kiện hoàn, không được viết “đã hoàn” và không tự tạo quyết định hoàn từ nhãn phân loại.

**Quan sát `sim-w9d`:** nhóm dự kiến chính `QL-PHIENBAN`, liên quan `QL-PHANBO`. Tổng hai phía cùng bằng 60; thay đổi quan sát được ở hai ô là `+12` và `-12`. Đây chưa phải kết luận chênh trách nhiệm của từng bên vì bản so sánh cho chiều phân bổ còn bỏ ngỏ. Lưu nguyên cả hai vectơ và hai tham chiếu phiên bản, không chọn bản có số phiên bản lớn hơn chỉ để kết thúc hàng đợi.

**Quan sát `sim-x3f`:** ghi `HS-PHIENBAN` cho tham chiếu kết quả cũ/mới, với bằng chứng chuỗi thay thế. Điểm dịch vụ ở hai phía đều 25 và đã xác định cùng lần phát sinh. Không có bằng chứng cho một dịch vụ mới hay đếm lặp dịch vụ. Bài không đọc hoặc đánh giá nội dung chuyên môn của kết quả.

### 7.4. Đọc số tổng mà không che mất nguyên nhân

Chỉ xét hai dòng đã đủ điều kiện so sánh điểm dịch vụ `sim-k8r` và `sim-q5v`:

```text
A = 50 + 40 = 90 điểm-lớp
B = 100 + 0 = 100 điểm-lớp
Chênh thuần B - A = +50 - 40 = +10 điểm-lớp
Độ lớn chênh theo hai dòng = |+50| + |-40| = 90 điểm-lớp
```

Hai cách nhìn trả lời hai câu hỏi khác nhau. Chênh thuần là 10, nhưng không được báo “chỉ có 10 điểm cần giải thích” rồi bỏ hai nguyên nhân đếm lặp và thiếu sự kiện đảo. Độ lớn 90 cũng không phải khoản phải thu, khoản thiệt hại hay tiền cần điều chỉnh.

Không cộng hàng chưa ghép hồ sơ hoặc hàng phân bổ chưa xác định bản so sánh vào tổng này. Nếu mở rộng phạm vi tổng sang các dòng khác, phải công bố lại tập dòng và điều kiện so sánh.

### 7.5. Các điểm thiết kế rút ra từ tình huống

- Có định danh lần phát sinh riêng với định danh bản tin nhận được, để phân biệt nhận lại cùng sự kiện với hai lần dịch vụ độc lập.
- Có khả năng giữ trạng thái chưa so sánh được thay vì bắt buộc điền chênh bằng 0, vì số 0 sẽ che điều kiện ghép còn thiếu.
- Biểu diễn sự kiện đảo có liên kết tới sự kiện gốc; không xóa sự kiện gốc khỏi lịch sử, để tái hiện được cả ảnh chụp trước và sau.
- Giữ riêng tổng điểm dịch vụ, vectơ phân bổ và chuỗi thu/hoàn giả lập, vì chúng trả lời những câu hỏi dữ liệu khác nhau.
- Ghi phiên bản kết quả nhưng không tự tăng số dịch vụ khi phiên bản thay đổi, để không đánh đồng số bản dữ liệu với số lần phát sinh.
- Hàng đợi phân loại có lý do chờ và phạm vi quyền đọc, không chứa quyết định quyền lợi thực tế; người rà soát biết giới hạn kết luận mà không được cấp quyền rộng hơn.

### 7.6. Bộ đầu ra và tiêu chí nghiệm thu

Kết thúc lượt phân loại đầu tiên tại T2, sản phẩm bàn giao của lớp là bảng dưới đây, kèm bảng đầu vào mục 7.2 được giữ nguyên. Mỗi hàng mang phiên bản quan sát `v1`; bằng chứng là tham chiếu giả lập, không phải bản sao nội dung hồ sơ hoặc kết quả. Dấu `—` nghĩa là chưa có chênh so sánh hợp lệ cho phạm vi đó, không có nghĩa số 0.

| Quan sát đầu ra | Nhóm chính; nhóm liên quan | Trạng thái | Giá trị giữ lại và phạm vi tổng | Bằng chứng hoặc điều kiện còn thiếu |
|---|---|---|---|---|
| `sim-g2c/v1` | `HS-LIENKET` | Chờ bằng chứng | A = 30, B = 30; chênh = `—`; ngoài tổng đã ghép | `sim-m4q/v1`, `sim-a7f/v1`; thiếu xác nhận liên kết hai hồ sơ |
| `sim-k8r/v1` | `DV-LAP-BANTIN` | Đã kiểm chứng dữ liệu | Chênh điểm dịch vụ = `+50`; thuộc tập tổng hai dòng | `sim-t9h`, `sim-e6d/v1`, `sim-p8r/v1`; cùng sự kiện và quy ước đếm một lần của đề |
| `sim-q5v/v1` | `DV-VONGDOI` | Đã kiểm chứng dữ liệu | Chênh điểm dịch vụ = `-40`; thuộc tập tổng hai dòng | Nhật ký `sim-v6b`: cặp `+40/-40` trước T2; chưa có sự kiện hoàn giả lập |
| `sim-w9d/v1` | `QL-PHIENBAN`; `QL-PHANBO` | Đã phân loại tạm | Giữ `[18,42,0]` và `[30,30,0]`; ngoài tổng điểm dịch vụ hai dòng | `sim-b2x`, `sim-c6w/v1`, `sim-c6w/v2`; thiếu chỉ định bản so sánh cho chiều phân bổ |
| `sim-x3f/v1` | `HS-PHIENBAN` | Đã kiểm chứng dữ liệu | Chênh điểm dịch vụ = `0`; ngoài tập tổng hai dòng đã chọn | `sim-y7n/v1` → `sim-y7n/v2`, cùng `sim-h8s`; không có sự kiện dịch vụ mới |

Phần tổng hợp bàn giao ghi rõ: **tập tổng chỉ gồm `sim-k8r` và `sim-q5v`; đơn vị điểm-lớp; A = 90; B = 100; chênh thuần = +10; độ lớn chênh = 90; có hai nguyên nhân riêng**. Việc không đưa `sim-x3f` vào tổng này là lựa chọn phạm vi đã công bố, không phải do nó thiếu điều kiện so sánh điểm dịch vụ.

Trong nhật ký phân loại, vai trò giả lập ghi nhận và rà soát được lưu cùng mốc T2, phiên bản đầu vào, lý do và phiên bản bảng đầu ra. Nếu đầu vào đổi, tạo lượt mới có liên kết tới bảng này; không ghi đè `v1`. Người không có quyền mở bằng chứng chỉ nhận mô tả trạng thái được phép xem.

| Given — dữ kiện trong đề | When — thao tác kiểm thử lớp học | Then — đầu ra phải quan sát được |
|---|---|---|
| `sim-g2c` có hai số bằng nhau nhưng chưa xác nhận liên kết | Tạo bản phân loại đầu tiên | Chênh giữ `—`, lý do chờ còn nguyên, không bị cộng vào tập đã ghép |
| `sim-k8r` và `sim-q5v` cùng đơn vị và phạm vi T2 | Tính tổng trên đúng hai dòng | Có đồng thời `+50`, `-40`, tổng thuần `+10` và độ lớn `90`; không thay hai nhãn bằng một nhãn “lệch tổng” |
| `sim-w9d` có hai bản phân bổ nhưng chưa chọn bản so sánh | Người học hoàn tất mô tả hiện tượng | Hai vectơ và hai phiên bản còn nguyên, trạng thái chưa xác minh bản so sánh; không sinh kết luận nghĩa vụ của bên nào |
| Tài khoản giả lập không được đọc bằng chứng của một hàng | Mở hàng đó qua bảng đầu ra | Không lộ bằng chứng qua ghi chú; trạng thái nêu giới hạn truy cập, không tự đánh dấu “không tồn tại” |

Nhánh ngoại lệ cuối cùng cho phép giữ một kết quả phân loại chưa đầy đủ bằng chứng. Kết thúc lượt học là bàn giao rõ cái đã biết và cái còn thiếu, không phải ép mọi hàng thành “đã kiểm chứng” hoặc tạo tác động bên ngoài lớp.

## 8. Quyền truy cập và dấu vết phân loại

Người rà soát liên kết hồ sơ không mặc nhiên cần xem toàn bộ dữ liệu phân bổ; người xem chênh phân bổ cũng không mặc nhiên cần xem nội dung kết quả. Trong mô hình lớp học, có thể phân quyền theo nhiệm vụ:

| Vai trò giả lập | Được xem/làm trong phạm vi bài | Không suy rộng thành quyền |
|---|---|---|
| Rà soát liên kết hồ sơ | Xem mã và bằng chứng liên kết tối thiểu; ghi trạng thái chờ | Tự gộp hồ sơ hoặc sửa quyền lợi |
| Rà soát dòng dịch vụ | Xem lần phát sinh, vòng đời, bản tin và số điểm liên quan | Đọc toàn bộ nội dung kết quả hoặc ra quyết định chăm sóc |
| Rà soát ảnh chụp phân bổ | So sánh hai bản giả lập và phần còn thiếu | Xác lập nghĩa vụ của người bệnh/bên bảo hiểm |
| Kiểm tra dấu vết | Xem ai đã đọc, thay đổi nhãn, tham chiếu nguồn nào | Sửa hoặc xóa lịch sử để làm báo cáo khớp |

Mỗi lần đổi nhãn cần giữ nhãn trước, nhãn sau, lý do, bằng chứng, phiên bản đầu vào, tác nhân và thời điểm ghi nhận giả lập. Khi thiếu quyền truy cập, trạng thái nên nói rõ “chưa có quyền xem bằng chứng”, không nói “không có bằng chứng”. Không sao chép nội dung bị hạn chế sang ghi chú tự do để vượt giới hạn xem.

Khái niệm truy vết có hai câu hỏi khác nhau: phiên bản dữ liệu được tạo hoặc sửa từ đâu, và ai đã truy cập/thực hiện sự kiện nào. HL7 FHIR R4 phân biệt các khía cạnh này qua [Provenance](https://hl7.org/fhir/R4/provenance.html) và [AuditEvent](https://hl7.org/fhir/R4/auditevent.html). Cách phân vai và danh sách nhãn trong bài là thiết kế mô phỏng của lớp học, không phải yêu cầu triển khai trích từ hai tài nguyên đó.

## Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả trong mô hình | Cách mô tả yêu cầu tốt hơn |
|---|---|---|
| Chỉ đối chiếu tổng cuối kỳ | Bỏ sót sai khác phân bổ và các dòng triệt tiêu | Hiển thị từng dòng, tổng có phạm vi và các trường chưa so sánh được |
| Dùng “không được hưởng” làm nhãn chất lượng dữ liệu | Biến quan sát thành kết luận quyền lợi | Dùng nhãn mô tả khác biệt nguồn/phiên bản, tách kết luận có thẩm quyền ra ngoài |
| Cùng tên dịch vụ là gộp dòng | Trộn hai lần phát sinh độc lập | Ghép theo tham chiếu lần phát sinh và bằng chứng liên kết |
| Số bằng nhau nghĩa là dữ liệu đúng | Bỏ qua liên kết sai hồ sơ hoặc phiên bản kết quả | Kiểm tra các chiều định danh và phiên bản trước khi đánh giá số |
| Hủy dịch vụ nghĩa là đã hoàn | Trộn vòng đời dịch vụ với chuỗi thu/hoàn | Yêu cầu bằng chứng riêng cho từng chuỗi, cho phép trạng thái chưa rõ |
| Bản nguồn mới ghi đè mọi kết quả phân loại cũ | Không tái hiện được báo cáo trước | Lưu ảnh chụp đầu vào và phiên bản quan sát; liên kết lần phân loại lại |
| Đóng hàng đợi bằng cách chọn một bản tùy ý | Làm mất phần chưa xác định | Cho phép kết thúc phân loại với lý do chưa đủ bằng chứng, không ép kết luận |
| Sao chép dữ liệu nhạy cảm vào ghi chú | Mở rộng người được xem ngoài nhu cầu | Dùng tham chiếu có kiểm soát truy cập và mô tả tối thiểu |

## 9. Kiểm chứng yêu cầu bằng các trường hợp biên

Các tiêu chí dưới đây chỉ đánh giá phần mềm phân loại lớp học, không đánh giá một yêu cầu thanh toán thực tế:

1. Khi hai dòng chưa xác định cùng hồ sơ, hệ thống giữ trạng thái chưa so sánh được và loại khỏi tổng đã ghép; số hiển thị giống nhau không bỏ qua điều kiện này.
2. Khi hai bản tin trỏ tới cùng sự kiện và cùng lần phát sinh, người học có thể truy ra nguyên nhân đếm lặp theo quy ước đề; hai sự kiện độc lập cùng nhãn không tự bị gán trùng.
3. Khi thêm sự kiện đảo vào một ảnh chụp mới, quan sát cũ vẫn truy được về hai đầu vào cũ; lần phân loại mới không xóa lịch sử.
4. Khi tổng phân bổ bằng nhau nhưng hai ô khác nhau, hệ thống vẫn ghi nhận khác biệt, giữ phiên bản hai nguồn và không tự phát sinh số phải thu.
5. Khi kết quả chuyển từ `v1` sang `v2` trong cùng lần phát sinh, không tự tạo dịch vụ mới hoặc thay đổi điểm dịch vụ.
6. Khi tài khoản không có quyền đọc bằng chứng, trạng thái chỉ ra giới hạn truy cập mà không để lộ nội dung qua ghi chú hoặc thông báo lỗi.
7. Khi hai dòng chênh ngược dấu, báo cáo vẫn giữ cả hai nguyên nhân; tổng thuần không được dùng để làm biến mất các quan sát thành phần.

## Bài thực hành

Các bài nhỏ sau độc lập với tình huống ở mục 7 và không được cộng gộp số liệu với tình huống đó.

**A. Điều kiện so sánh.** Nguồn A ghi 70 điểm-lớp cho `sim-d4z`, nguồn B cũng ghi 70 nhưng chưa có tham chiếu lần phát sinh. Người học chỉ có quyền đọc A. Có thể ghi “không có chênh lệch” chưa? Cần lưu trạng thái và phần thiếu như thế nào? Đầu ra là một hàng gồm hiện tượng, khả năng so sánh, trạng thái, bằng chứng cần thêm và cách biểu diễn chênh; không mở rộng quyền đọc được cho trong đề.

**B. Trường hợp dễ gán trùng.** Hai bản tin cùng nhãn dịch vụ và đều 20 điểm-lớp, nhưng có hai tham chiếu lần phát sinh khác nhau. Không có bảng liên kết nào cho biết hai tham chiếu là một. Có đủ bằng chứng gán `DV-LAP-BANTIN` không? Đầu ra gồm mức kết luận hiện tại và hai điều kiện bằng chứng cần kiểm tra để phân biệt bản tin lặp với hai lần phát sinh độc lập; không tự xóa hay hợp nhất bản ghi.

**C. Ngoại lệ tổng bằng nhau.** Hai vectơ phân bổ giả lập A/B là `[24,36,0]` và `[20,40,0]`, tổng đều 60, nhưng đề chưa xác định bản ảnh chụp nào dùng để so sánh. Viết một câu mô tả hiện tượng, một nhóm nguyên nhân dự kiến và một kết luận phải để ngoài phạm vi. Đầu ra cũng phải giữ cả hai vectơ, chênh quan sát theo từng ô theo chiều `B - A`, trạng thái và phần dữ kiện còn thiếu.

**D. Thiết kế đầu ra và kiểm thử.** Một kết quả đổi phiên bản, cùng chỉ định và lần phát sinh, không có sự kiện dịch vụ mới. Một thành viên đề xuất thêm một dòng dịch vụ vì “có thêm một kết quả”. Bằng chứng nào cho phép bác bỏ suy luận đó trong dữ liệu bài tập? Dữ kiện bổ sung riêng bài D: A tham chiếu `sim-f8q/v1`, B tham chiếu `sim-f8q/v2`; nhật ký giả lập xác nhận quan hệ thay thế; cả hai cùng chỉ định `sim-u3n`, lần phát sinh `sim-b7k`, điểm dịch vụ 26 tại T3. Vai trò người học chỉ được đọc siêu dữ liệu phiên bản và liên kết, không được đọc nội dung kết quả. Hãy bàn giao một hàng phân loại có nhóm, mức kiểm chứng, chênh, bằng chứng, giới hạn quyền và ba tiêu chí Given–When–Then về số lần dịch vụ, truy vết, quyền xem.

<details>
<summary>Đáp án gợi ý bài thực hành A–D</summary>

- **A:** Chưa đủ điều kiện kết luận không chênh. Hàng đầu ra ghi hiện tượng “hai giá trị được đề nêu đều 70”; khả năng so sánh “chưa xác định”; trạng thái “chờ bằng chứng”; phần thiếu “tham chiếu lần phát sinh và quyền đọc bằng chứng phía B”; chênh `—`. Chưa cộng dòng này vào tập đã ghép hợp lệ. Hai số bằng nhau không chứng minh cùng đối tượng; không biến thiếu quyền thành không tồn tại dữ liệu.
- **B:** Chưa đủ. Cùng nhãn và cùng điểm không chứng minh cùng lần phát sinh. Cần kiểm tra (1) bằng chứng liên kết hai tham chiếu lần phát sinh và (2) định danh sự kiện nguồn cùng quan hệ nhận lại của hai bản tin. Nhãn trùng chỉ có thể là giả thuyết cần kiểm chứng, không phải nguyên nhân đã xác nhận. Nếu bằng chứng xác nhận hai lần phát sinh độc lập thì không gán trùng chỉ vì nhãn và số giống nhau.
- **C:** Hiện tượng: tổng bằng 60 nhưng ô thứ nhất giảm 4, ô thứ hai tăng 4, ô thứ ba không đổi theo chiều B trừ A. Giữ A = `[24,36,0]`, B = `[20,40,0]`, chênh quan sát = `[-4,+4,0]`. Nhóm dự kiến `QL-PHIENBAN`, liên quan `QL-PHANBO`; trạng thái “đã phân loại tạm/chờ xác định bản so sánh”. Phần thiếu là chỉ định bản ảnh chụp dùng để đối chiếu chiều phân bổ. Không kết luận người bệnh hoặc bên bảo hiểm thực tế phải chịu thêm/bớt phần nào, vì phép trừ chỉ mô tả hai bản dữ liệu lớp học.
- **D:** Chuỗi phiên bản cho thấy bản mới thay thế bản cũ, đồng thời giữ nguyên tham chiếu chỉ định và lần phát sinh, không có sự kiện mới. Hàng đầu ra ghi `HS-PHIENBAN`, “đã kiểm chứng dữ liệu”, điểm A/B = `26/26`, chênh `0`; bằng chứng là quan hệ `sim-f8q/v1` → `sim-f8q/v2`, chỉ định `sim-u3n`, lần phát sinh `sim-b7k`, cùng phạm vi T3. Giới hạn quyền: chỉ mở siêu dữ liệu được phép, không nội dung kết quả. Đây là khác biệt phiên bản trong đề, không phải hai dịch vụ. Ba tiêu chí chấp nhận:
  1. **Given** cùng lần phát sinh và không có sự kiện dịch vụ mới, **When** nạp phiên bản kết quả thay thế, **Then** số lần phát sinh vẫn là một và điểm dịch vụ vẫn 26.
  2. **Given** hai tham chiếu kết quả của A/B và dấu vết thay thế, **When** xem lại quan sát, **Then** cả hai phiên bản và liên kết thay thế đều còn truy được, không ghi đè tham chiếu cũ bằng bản mới.
  3. **Given** vai trò chỉ đọc siêu dữ liệu, **When** xem bằng chứng, **Then** chỉ hiển thị phiên bản/liên kết được phép, không tiết lộ nội dung kết quả qua ghi chú hay lỗi. Các điều kiện này kiểm tra được nguyên nhân dữ liệu mà không cần diễn giải chuyên môn.

</details>

## Câu hỏi tự kiểm tra

1. Hiện tượng, nhóm nguyên nhân dự kiến và nguyên nhân dữ liệu đã kiểm chứng khác nhau ở điểm nào?
2. Vì sao thứ tự kiểm tra hồ sơ → dịch vụ → phân bổ không phải thứ tự quy trách nhiệm cho các bên?
3. Chênh thuần và tổng độ lớn chênh trả lời hai câu hỏi gì? Một giá trị thuần nhỏ có cho phép bỏ các dòng ngược dấu không?
4. Mốc sự kiện, mốc ghi nhận và mốc chốt khác nhau thế nào? Vì sao bản đến sau chưa chắc phù hợp với mọi phép so sánh?
5. Nếu cùng một dòng có hai nguyên nhân độc lập, có nên gắn toàn bộ số chênh cho mỗi nhãn rồi cộng lại không?
6. Truy vết phiên bản khác ghi sự kiện truy cập thế nào, và có tham chiếu bằng chứng có đồng nghĩa được quyền đọc bằng chứng không?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. **Hiện tượng** là khác biệt quan sát được giữa hai nguồn; **nhóm dự kiến** là cách giải thích còn giả định hoặc bằng chứng thiếu; **đã kiểm chứng** nghĩa là tái hiện được nguyên nhân trên đúng đầu vào giả lập. Cả ba đều không thay cho quyết định có hiệu lực ngoài lớp học.
2. Đây là thứ tự phụ thuộc của bằng chứng: chưa ghép đúng đối tượng/lần phát sinh thì phép so phân bổ có thể không có cùng phạm vi. Nó không cho biết bên nào phải chịu phần nào, cũng không cho phép ngừng kiểm tra các chiều khác sau khi thấy nhãn đầu tiên.
3. **Chênh thuần** trả lời tổng có dấu B khác A bao nhiêu trong tập dòng đã công bố; **độ lớn chênh** mô tả tổng trị tuyệt đối các sai khác thành phần cùng đại lượng. Không bỏ các dòng ngược dấu vì chúng có thể do các nguyên nhân khác nhau. Cả hai số đều là điểm-lớp, không phải nghĩa vụ hay thiệt hại thực tế.
4. **Mốc sự kiện** cho biết sự kiện trong đề phát sinh khi nào; **mốc ghi nhận** cho biết nguồn tiếp nhận nó khi nào; **mốc chốt** xác định ranh giới phép so sánh. Dữ liệu đến muộn có thể giải thích hai ảnh chụp khác nhau; phải dùng phạm vi và quy ước của đề, không mặc định bản đến sau thay được mọi ảnh chụp lịch sử.
5. Không. Tạo các quan sát có bằng chứng/trạng thái riêng và liên kết cùng dòng; nếu có tổng số học, giữ phạm vi tính duy nhất hoặc quy tắc tách ảnh hưởng được đề cung cấp. Nhân cùng số chênh cho nhiều nhãn sẽ đếm lặp, trong khi nhiều nhãn không có nghĩa có thêm nhiều lượng chênh độc lập.
6. Truy vết phiên bản giải thích dữ liệu được tạo/sửa từ đâu và bởi hoạt động nào; sự kiện truy cập ghi hành vi truy cập/sử dụng cần kiểm tra. Hai khía cạnh có thể liên quan nhưng không thay thế nhau. Tham chiếu chỉ giúp xác định bằng chứng; quyền đọc vẫn phải được kiểm tra riêng, nên không chép nội dung bị hạn chế vào ghi chú.

</details>

## Checklist trước khi xuất bản

- [ ] Xác nhận mọi mã, điểm-lớp và nhãn là dữ liệu lớp học; không có giá tiền, mã quyền lợi thật hoặc khả năng quy đổi.
- [ ] Phân biệt hồ sơ, lịch hẹn, lượt khám, chỉ định, lần phát sinh, kết quả và dòng đối soát trong mọi liên kết của ví dụ.
- [ ] Ghi rõ hai nguồn, phiên bản, đại lượng, đơn vị và mốc chốt trước khi cho phép tính chênh so sánh.
- [ ] Giữ giá trị thiếu/chưa so sánh được khác số 0; kiểm thử hàng hai số bằng nhau nhưng thiếu liên kết.
- [ ] Kiểm thử bản tin nhận lại khác hai lần phát sinh độc lập; nhãn giống nhau không tự tạo kết luận trùng.
- [ ] Tách vòng đời dịch vụ, điểm dịch vụ và sự kiện thu/hoàn giả lập; không suy ra sự kiện chưa có trong đề.
- [ ] So sánh cả tổng và vectơ phân bổ; giữ trạng thái chờ khi chưa chọn bản ảnh chụp cho chiều so sánh.
- [ ] Giữ tham chiếu kết quả cũ/mới và dấu vết thay thế; kiểm thử không tự sinh thêm lần phát sinh dịch vụ.
- [ ] Kiểm lại phép tính `+50`, `-40`, thuần `+10`, độ lớn `90` trên đúng hai dòng được nêu, không cộng các chiều dữ liệu khác.
- [ ] Lưu nhóm chính, nhóm liên quan, mức kiểm chứng, lý do và lịch sử phiên bản; không biến nhãn thành kết luận quyền lợi, thanh toán hay chăm sóc.
- [ ] Kiểm thử tài khoản thiếu quyền đọc: chỉ lộ trạng thái được phép, không lộ bằng chứng qua ghi chú hoặc lỗi.
- [ ] Đối chiếu đủ đáp án A–D và 1–6 trong khối ẩn, sơ đồ đóng đúng rào và liên kết tham khảo mở được.

## Tài liệu tham khảo

- [HL7 FHIR R4 — ClaimResponse](https://hl7.org/fhir/R4/claimresponse.html): tham khảo để nhận biết kết quả xử lý yêu cầu là một loại thông tin riêng; không đồng nhất nó với nhãn nguyên nhân do mô hình phân loại nội bộ tạo ra. Bài không dùng tài nguyên này làm quy tắc xác định quyền lợi hay hướng dẫn gửi yêu cầu.
- [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): tham khảo khái niệm truy vết hoạt động và nguồn liên quan đến một phiên bản dữ liệu.
- [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tham khảo khái niệm ghi nhận sự kiện phục vụ kiểm tra truy cập và sử dụng dữ liệu.

Các nguồn trên là tài liệu mô hình thông tin, không phải quy định bảo hiểm áp dụng cho một quốc gia, cơ sở hay người bệnh cụ thể. Toàn bộ nhãn, quy trình phân loại, điểm-lớp và tình huống trong bài là thiết kế học tập độc lập.

Điểm cần giữ khi phân tích: **đúng đối tượng, đúng lần phát sinh, đúng phiên bản và đủ bằng chứng trước khi giải thích chênh lệch; kết quả giải thích dữ liệu luôn tách khỏi kết luận quyền lợi, thanh toán và chăm sóc.**
