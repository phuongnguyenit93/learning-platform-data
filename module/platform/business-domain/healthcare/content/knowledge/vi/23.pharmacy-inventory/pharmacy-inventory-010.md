# Đối chiếu tồn kho khi cấp phát được ghi nhận trong lúc mất kết nối

> **Trọng tâm bài học:** Tái hiện số dư lịch sử bằng các bản ghi đến muộn đã được xác minh, phân biệt một biến động nghiệp vụ với nhiều lần truyền và nhiều lần đổi trạng thái. **Nguyên tắc cốt lõi:** Chỉ kết luận đối chiếu trên cùng phạm vi, đủ nguồn và có phê duyệt; số học khớp không thay thế bằng chứng hay cho phép sửa đè lịch sử.

## Mục tiêu học tập

- Phân biệt thời điểm nghiệp vụ nguồn khai báo, thời điểm trung tâm nhận dữ liệu và thời điểm chấp nhận ghi sổ qua từng bản ghi.
- Phân loại chênh lệch do đến muộn, truyền lại, thiếu sự kiện và xung đột nội dung bằng chứng cứ cụ thể.
- Tính lại số dư tại một mốc nghiệp vụ dưới ít nhất hai mốc tri thức và giải thích thay đổi giữa các phiên bản.
- Lập điều kiện chốt đối chiếu, ma trận quyền duyệt và chuỗi truy vết khi điều chỉnh bản ghi.
- Kiểm chứng rằng trạng thái lịch hẹn, lượt khám, chỉ định, khoản thu và quyền lợi bảo hiểm không tự tạo tác động kho.

## 1. Phạm vi: đối chiếu lịch sử sau gián đoạn kết nối

Một báo cáo tồn kho trung tâm có thể chưa phản ánh đủ sự kiện từ hệ thống nguồn khi đường truyền bị gián đoạn. Khi dữ liệu đến muộn, số dư thay đổi không nhất thiết có nghĩa là hàng vừa dịch chuyển. Ngược lại, số dư hai nơi bằng nhau cũng chưa chứng minh rằng mọi chứng từ đã được tiếp nhận đúng, đầy đủ và đúng một lần.

Bài học thuộc chương **Kho thuốc**, tập trung vào việc BA mô tả đối chiếu sổ lịch sử, nhận diện sự kiện đến muộn, chống ghi sổ trùng và quản lý ngoại lệ trong vận hành cơ sở y tế. Đây là phần nghiệp vụ chuyên ngành của `BUSINESS_DOMAIN_HEALTHCARE`, không lặp lại phương pháp BA nền tảng.

> **Giới hạn bắt buộc:** Bài bắt đầu từ tập bản ghi lịch sử giả lập đã tồn tại và chỉ phân tích chúng sau khi kết nối được khôi phục. Không hướng dẫn thực hiện cấp phát khi mất kết nối, không đề xuất bỏ qua kiểm tra, không coi việc đồng bộ thành công là xác nhận hành vi cấp phát hợp lệ. Mọi quyết định chuyên môn, kiểm soát cấp phát và xử lý vật chất thuộc quy trình chuyên trách ngoài bài. Không sử dụng tên thuốc, quy cách, liều hoặc số lượng sản phẩm thực tế; không đưa ra hướng dẫn chẩn đoán, điều trị hay tư vấn pháp lý.

Các mã đối tượng, thời điểm, số dư và khoản phí dưới đây đều được tạo riêng cho học tập. **ĐVĐC** là đơn vị đối chiếu trừu tượng trên sổ mô phỏng, không quy đổi thành viên, hộp, chai, liều hay bất kỳ đơn vị hàng hóa thực nào.

## 2. Các đối tượng phải tách biệt

### 2.1. Đối tượng y tế và chứng từ kho

| Đối tượng | Vai trò trong bài toán | Điều không được suy diễn |
|---|---|---|
| Hồ sơ người bệnh | Liên kết định danh cần thiết, dùng mã giả lập trong đối chiếu | Một hồ sơ có thể có nhiều lượt khám và nhiều chứng từ; không dùng mã hồ sơ làm khóa chống trùng giao dịch |
| Lịch hẹn | Kế hoạch tiếp nhận | Có lịch hẹn hoặc đặt trùng lịch không đồng nghĩa đã phát sinh dịch chuyển kho |
| Lượt khám | Ngữ cảnh vận hành của một lần tiếp nhận | Hai lượt khác nhau của cùng người không phải hai bản sao của cùng nghiệp vụ |
| Chỉ định/yêu cầu liên quan | Căn cứ nghiệp vụ được tham chiếu để rà soát | Có yêu cầu không chứng minh đã có chuyển động kho thực tế |
| Bản ghi cấp phát lịch sử | Chứng từ nguồn đang được kiểm tra về định danh, trạng thái và bằng chứng | Bản tin đến trung tâm không phải một lần cấp phát mới |
| Dòng biến động kho | Tác động đã được chấp nhận vào đúng ô sổ kho | Một lần cập nhật trạng thái chứng từ không mặc nhiên tạo dòng biến động mới |
| Kết quả dịch vụ | Tài liệu kết quả có phiên bản riêng | Điều chỉnh kết quả không tự sửa số dư kho hoặc tự hoàn tiền |
| Dòng viện phí, phân bổ bên chịu, thu/hoàn | Các sổ tài chính liên quan qua chứng từ | Thu tiền, hủy phí hay hoàn tiền không tự chứng minh hàng đã dịch chuyển hoặc đã nhập lại |

Nếu hồ sơ người bệnh bị gộp sau rà soát có thẩm quyền, vẫn giữ định danh gốc của lượt khám, chứng từ nguồn và biến động kho. Việc hợp nhất định danh không phải lý do xóa một trong hai dòng kho. Tương tự, không loại hai chứng từ chỉ vì cùng người bệnh và cùng thời điểm gần nhau.

HL7 FHIR R4 phân biệt yêu cầu với sự kiện cấp phát thông qua các tài nguyên liên quan trong miền thuốc. Bài sử dụng sự phân biệt này ở mức khái niệm; không lấy một trạng thái FHIR làm quy tắc hạch toán kho đầy đủ. [HL7 FHIR R4: MedicationDispense, mục Boundaries and Relationships](https://hl7.org/fhir/R4/medicationdispense.html#bnr).

### 2.2. Một ô sổ kho cần đủ chiều

Trong mô hình của bài, khóa ô đối chiếu gồm:

```text
cơ_sở + kho + mã_đối_tượng_mô_phỏng + mã_lô_mô_phỏng
       + trạng_thái_kho + đơn_vị_đối_chiếu
```

Không bù chênh lệch giữa hai kho, hai lô hoặc hai trạng thái chỉ vì tổng toàn cơ sở bằng nhau. Chẳng hạn ô `K-A/L-M/S-1` thiếu dữ liệu, ô `K-A/L-N/S-1` thừa dữ liệu vẫn là hai ngoại lệ, kể cả tổng cộng bằng không.

Quyền sở hữu hay nguồn tài trợ có thể là chiều bổ sung nếu nghiệp vụ của cơ sở yêu cầu tách sổ. BA phải ghi rõ phạm vi đó trong hợp đồng dữ liệu, không tự thêm hoặc bỏ khi đối chiếu.

## 3. Ba thời điểm và hai câu hỏi khác nhau về số dư

### 3.1. Thời điểm nghiệp vụ, nhận và ghi sổ

| Thuộc tính minh họa | Ý nghĩa | Cách dùng đúng |
|---|---|---|
| `occurredAt` | Thời điểm nghiệp vụ do nguồn khai báo, kèm múi giờ | Đặt sự kiện vào cửa sổ lịch sử sau khi kiểm tra độ tin cậy |
| `receivedAt` | Thời điểm trung tâm tiếp nhận bản tin | Giải thích dữ liệu nào trung tâm đã biết tại một lần chạy |
| `postedAt` | Thời điểm một tác động được chấp nhận vào sổ | Giải thích quyết định ghi sổ và độ trễ xử lý |
| `sourceSequence` | Thứ tự trong luồng và phiên nguồn được quy ước | Nhận diện khoảng thiếu theo hợp đồng luồng, không thay mọi kiểm tra nghiệp vụ |
| `sourceEpoch` | Phiên định danh luồng, phân biệt lần khởi tạo lại có kiểm soát | Tránh nhầm số thứ tự tái sử dụng ở hai phiên |

Thời điểm nhận không được chép đè vào thời điểm nghiệp vụ để làm dữ liệu có vẻ kịp thời. Thời điểm nguồn khai báo cũng không tự đáng tin chỉ vì định dạng hợp lệ. Nếu đồng hồ nguồn không nhất quán, cần ghi nhận độ bất định và giữ ngoại lệ; không sắp xếp tùy ý rồi chốt lịch sử.

GS1 EPCIS phân biệt thời gian sự kiện và thời gian kho dữ liệu ghi nhận sự kiện. Đây là cơ sở tham khảo cho việc tách hai trục thời gian; các tên trường nội bộ ở bảng trên và chính sách chốt sổ bên dưới là mô hình học tập, không phải một triển khai EPCIS hoàn chỉnh. [GS1 EPCIS 2.0, mục 7.4.1 và 8.1.2](https://ref.gs1.org/standards/epcis/2.0.0/).

### 3.2. Hai câu hỏi không thể trả lời bằng một con số không nhãn

1. **Tại mốc nghiệp vụ T, với dữ liệu trung tâm biết đến K, số dư là bao nhiêu?** Đây là ảnh chụp theo tri thức tại thời điểm chạy, có thể còn thiếu dữ liệu.
2. **Sau khi đã đối chiếu và đủ bằng chứng, số dư lịch sử được chấp thuận tại T là bao nhiêu?** Đây là kết luận có phiên bản và phạm vi phê duyệt.

Báo cáo nên ghi cả `businessCutoff = T`, `knowledgeCutoff = K`, phiên bản số dư đầu kỳ, tập nguồn kỳ vọng, phiên bản quy tắc và tình trạng đầy đủ. Không ghi đơn giản “tồn lúc 09:00” nếu người xem không biết báo cáo đã bao gồm các bản tin đến sau 09:00 hay chưa.

Giả sử số dư đầu cửa sổ là `B0`, tập tác động đã được chấp nhận và không trùng là `A(T,K)`:

```text
B(T,K) = B0 + tổng(delta của e trong A(T,K))

Chênh lệch(T,K) = Số dư chứng cứ độc lập tại T - B(T,K)
```

Trong đó:

- Mọi sự kiện trong `A(T,K)` thuộc đúng ô sổ, thuộc cửa sổ đang xét và đã được trung tâm biết đến trước mốc K theo quy ước đã công bố.
- Bản tin trùng, bản tin chưa xác minh và thông báo trạng thái không có tác động kho không được cộng thành dịch chuyển mới.
- Số dư chứng cứ độc lập phải có cùng mốc, cùng chiều dữ liệu, cùng đơn vị và phạm vi. Nếu chưa có chứng cứ phù hợp thì chênh lệch là **chưa xác định**, không phải bằng không.
- Không dùng chênh lệch tính được để tự sinh dòng “điều chỉnh cho khớp”. Chênh lệch là kết quả cần giải thích, chưa phải nguyên nhân hay phê duyệt sửa sổ.

Các quy tắc về thời gian trong công thức là quy ước đối chiếu của bài. Không thay thế ngày ghi sổ tài chính đã được duyệt hoặc âm thầm mở lại kỳ đã khóa.

## 4. Hợp đồng dữ liệu phục vụ đối chiếu

### 4.1. Định danh và truy nguyên

Một bản ghi chuẩn hóa tối thiểu cần làm rõ các nhóm dữ liệu sau:

| Nhóm | Dữ liệu cần thỏa thuận | Lý do |
|---|---|---|
| Nguồn | Cơ sở, hệ thống nguồn, luồng, phiên nguồn, phạm vi được phép gửi | Chứng minh sự kiện thuộc đúng nguồn và đúng phạm vi |
| Sự kiện | Mã sự kiện ổn định, số thứ tự, loại sự kiện, phiên bản cấu trúc, dấu kiểm nội dung | Nhận biết truyền lại và xung đột |
| Chứng từ | Mã chứng từ, dòng chứng từ, phiên bản, mã biến động nghiệp vụ | Phân biệt truyền lại với một biến động mới có thật |
| Tác động | Ô sổ, delta ĐVĐC, căn cứ ánh xạ loại sự kiện sang tác động | Tránh trừ tồn cho mọi lần cập nhật trạng thái |
| Thời gian | Thời điểm nguồn khai báo, thời điểm nhận, thời điểm ghi sổ, mốc cửa sổ | Tính lại được cùng một báo cáo |
| Bằng chứng | Tham chiếu chứng từ lịch sử, quyết định kiểm tra, người xác nhận, lý do | Giải trình được vì sao chấp nhận hoặc treo |
| Liên kết | Mã giả lập hồ sơ, lượt khám, yêu cầu, khoản phí khi thực sự cần | Đối chiếu xuyên sổ mà không làm lộ hồ sơ vượt nhu cầu |
| Quyết định | Trạng thái xử lý, mã ngoại lệ, lần chạy, phiên bản quy tắc | Không nhầm đã nhận với đã ghi sổ |

Không dùng dấu kiểm nội dung làm bằng chứng duy nhất rằng nguồn có thẩm quyền hoặc nội dung đúng nghiệp vụ. Dấu kiểm chỉ hỗ trợ nhận diện nội dung trong một quy ước tạo dấu đã thống nhất.

### 4.2. Hai tầng chống trùng

**Tầng sự kiện:** Khóa nhận diện được bài quy ước là `(nguồn, luồng, phiên nguồn, mã sự kiện)`.

- Khóa giống và nội dung nghiệp vụ tương đương theo quy tắc chuẩn hóa đã duyệt: ghi nhận một lần truyền lại, không tạo thêm tác động.
- Khóa giống nhưng nội dung nghiệp vụ khác: giữ bản gốc và bản nhận sau, mở ngoại lệ xung đột, không dùng bản đến sau để ghi đè.
- Việc so sánh phải bỏ các thuộc tính chỉ thuộc lần truyền như `receivedAt`; đồng thời không được bỏ các thuộc tính nghiệp vụ như ô sổ, delta hay tham chiếu chứng từ.

**Tầng biến động nghiệp vụ:** Hai mã sự kiện khác nhau vẫn có thể cùng nói về một biến động. Cần đối chiếu mã biến động ổn định và dòng chứng từ gốc, không chỉ kiểm tra sự kiện đã xuất hiện chưa. Tuy vậy, chứng từ có nhiều dòng hoặc có biến động bổ sung hợp lệ phải vẫn phân biệt được. Khóa nghiệp vụ do chủ nghiệp vụ xác nhận, không phỏng đoán từ mã người bệnh hoặc số lượng bằng nhau.

Một thông báo đổi trạng thái của cùng chứng từ có thể hợp lệ nhưng có `delta = 0` trong mô hình sổ này. Quy tắc chống trùng bảo vệ tác động kho đúng một lần; nó không xóa hết mọi bản ghi theo dõi liên quan.

### 4.3. Tính đầy đủ phải có phạm vi

“Đã kết nối lại”, “hàng đợi đang rỗng” hoặc “đã nhận bản tin cuối cùng” đều chưa đủ để chốt. BA cần thỏa thuận bằng chứng về:

- Danh sách nguồn và luồng phải tham gia cửa sổ, có phiên bản. Nguồn im lặng không được tự loại khỏi danh sách.
- Ranh giới cửa sổ nghiệp vụ, múi giờ, số dư đầu và quy tắc đưa sự kiện vào kỳ.
- Danh mục xuất của từng nguồn cho cửa sổ đã được xác nhận đóng ở phía nguồn: tập mã, số bản ghi, khoảng thứ tự nếu luồng có thứ tự, dấu kiểm nội dung hoặc chứng cứ đối chiếu tương đương.
- Khoảng thiếu, bản ghi bị từ chối, phụ thuộc chưa giải quyết và sai lệch đồng hồ.
- Trường hợp một nguồn có nhiều luồng, đặt lại thứ tự hoặc gửi dữ liệu qua ngày: phải có định nghĩa phạm vi riêng, không mặc định số thứ tự toàn cục.

Một dải thứ tự liên tục chỉ chứng minh không có khoảng thiếu trong dải đã khai báo theo hợp đồng. Nó không tự chứng minh danh sách nguồn là đủ, không có dữ liệu ngoài dải bị bỏ quên, hay nghiệp vụ gốc đã tuân thủ mọi kiểm soát. Bằng chứng đóng cửa sổ cần được người chịu trách nhiệm nguồn xác nhận và đối chiếu với chứng từ phù hợp.

## 5. Quy trình đối chiếu sau khi nhận dữ liệu đến muộn

```mermaid
flowchart TD
    A["Chốt phạm vi và ảnh chụp đầu vào lịch sử"] --> B["Lưu bản nhận cùng định danh nguồn"]
    B --> C{"Đủ định danh và bằng chứng nguồn?"}
    C -- Chưa đủ --> X["Mở ngoại lệ dữ liệu"]
    C -- Đủ --> D["Phân loại trùng và xung đột"]
    D --> E{"Có xung đột hoặc thiếu phụ thuộc?"}
    E -- Có --> X
    E -- Không --> F["Ánh xạ tác động vào sổ mô phỏng"]
    F --> G["Tính lại theo mốc nghiệp vụ và mốc tri thức"]
    G --> H["So với chứng cứ cùng phạm vi"]
    H --> I{"Đủ nguồn và hết ngoại lệ trọng yếu?"}
    I -- Chưa --> J["Báo cáo tạm thời kèm phần chưa rõ"]
    I -- Đủ --> K["Người có quyền duyệt phiên bản đối chiếu"]
    X --> J
```

Sơ đồ mô tả xử lý thông tin và phê duyệt báo cáo lịch sử. Không có bước thực hiện cấp phát hoặc thay thế các kiểm tra cấp phát.

### Bước 1. Xác lập cửa sổ và ảnh chụp đầu vào

Ghi rõ ô sổ, khoảng `[bắt đầu, kết thúc)`, phiên bản số dư đầu, bằng chứng so sánh, danh sách nguồn kỳ vọng và mốc tri thức. Khoảng nửa kín tránh tính một sự kiện ở ranh giới vào hai kỳ. Nếu chứng cứ so sánh được tạo khác mốc, chỉ dùng sau khi có bảng cầu nối các biến động giữa hai mốc; chưa có bảng cầu nối thì chưa đủ điều kiện so sánh trực tiếp.

### Bước 2. Tiếp nhận không đồng nghĩa ghi sổ

Giữ bản nhận, nguồn gửi, thời điểm nhận và kết quả kiểm tra. Có thể đã nhận dữ liệu nhưng vẫn chưa được chấp nhận làm biến động kho. Thông báo tiếp nhận nên ghi rõ mức nào đã thành công: nhận bản tin, kiểm tra cấu trúc, xác minh nghiệp vụ hay ghi sổ.

Khi kết quả phản hồi một lần gửi không rõ, phía đối chiếu phải tra cứu khóa ổn định để xác định tình trạng thực tế. Không tạo mã nghiệp vụ mới chỉ để thử lại một bản ghi cũ.

### Bước 3. Xử lý thứ tự và phụ thuộc

Nếu thông báo trạng thái đến trước chứng từ gốc, lưu trạng thái chờ liên kết, không tạo giả chứng từ gốc. Nếu dòng điều chỉnh đến trước dòng bị điều chỉnh, chưa áp dụng như một biến động độc lập.

Thứ tự vận chuyển không phải thứ tự nghiệp vụ. Với tổng số dư cuối cửa sổ, các delta độc lập có thể cộng cho cùng kết quả; nhưng kiểm tra phiên bản, liên kết điều chỉnh và tính nhất quán diễn biến vẫn cần quan hệ phụ thuộc. Không coi phép cộng cuối kỳ là đủ để bỏ qua chuỗi bất thường.

### Bước 4. Tính số dư và phân loại chênh lệch

| Loại tình huống | Dấu hiệu | Kết luận được phép ở báo cáo |
|---|---|---|
| Sự kiện đến muộn đã xác minh | Có định danh, bằng chứng phù hợp; nghiệp vụ thuộc cửa sổ cũ | Chênh lệch do độ trễ đã được giải thích, thể hiện trong phiên bản mới |
| Truyền lại cùng sự kiện | Cùng khóa và nội dung tương đương | Một tác động kho, nhiều lần nhận |
| Trùng nghiệp vụ dưới hai mã sự kiện | Có cùng mã biến động hoặc bằng chứng chỉ một nghiệp vụ | Chờ xác minh chống trùng nghiệp vụ; không mặc định là hai tác động |
| Thiếu thứ tự/nguồn | Chưa đủ danh mục xuất hoặc còn khoảng thiếu | Số dư tạm thời, không kết luận mất mát vật chất |
| Xung đột cùng định danh | Cùng khóa nhưng ô sổ hoặc delta khác | Cần xử lý xung đột; không chọn theo thời điểm nhận mới nhất |
| Chênh lệch còn lại sau khi đủ dữ liệu | Sổ và chứng cứ cùng phạm vi vẫn lệch | Ngoại lệ chưa giải thích; chuyển người có trách nhiệm, không tự cân sổ |

Nếu diễn biến sổ lịch sử tạo số dư bất thường, giữ nguyên dấu hiệu trên báo cáo và mở ngoại lệ. Không ép về không, không xóa dòng, không lấy số dư từ ô khác và không dùng số tạm đó làm căn cứ cho quyết định cấp phát mới.

### Bước 5. Phê duyệt và công bố phiên bản

Một phiên đối chiếu được phép đề xuất chốt khi đầy đủ phạm vi nguồn, hoàn tất đối chiếu danh mục xuất, xử lý được trùng/xung đột, có chứng cứ cùng mốc và có giải trình cho mọi sai lệch còn lại theo quyền phê duyệt đã định nghĩa.

Có thể có kết luận “khớp”, “chênh lệch đã có quyết định xử lý” hoặc “chưa đủ điều kiện chốt”. Không đổi nhãn “khớp” cho một báo cáo vẫn thiếu nguồn. Cần nêu rõ việc duyệt báo cáo không phải xác nhận mọi hành vi lâm sàng hay vận hành trước đó đều hợp lệ.

Nếu dữ liệu đến sau khi đã chốt, giữ nguyên phiên bản cũ, mở ngoại lệ và lập phiên bản báo cáo mới theo quy trình được phê duyệt. Việc cập nhật một báo cáo lịch sử không tự cho phép sửa ngày hạch toán hoặc kỳ tài chính đã đóng.

## 6. Sản phẩm mẫu: đối chiếu lịch sử đầu-cuối

### 6.1. Dữ kiện giả lập

Ngày học tập giả lập `2031-04-06`, múi giờ `+07:00`:

- Ô sổ: cơ sở `CS-SYN`, kho `K-A`, đối tượng trừu tượng `OBJ-X`, lô mô phỏng `L-M`, trạng thái `S-1`, đơn vị `ĐVĐC`.
- Cửa sổ nghiệp vụ: `[08:00, 09:00)`. Số dư đầu lúc 08:00 là **120 ĐVĐC**, ảnh chụp đầu kỳ `OPEN-01` đã được xác nhận.
- Danh sách nguồn kỳ vọng phiên bản `REG-01` chỉ gồm luồng `SRC-A/STREAM-K/EPOCH-7` cho ô sổ và cửa sổ này. Đây là giả định của ca, không áp dụng mặc định cho cơ sở khác.
- Một đoạn kết nối bị gián đoạn trong lịch sử khiến một số bản tin từ nguồn đến muộn. Ca không mô tả cách các hoạt động trước đó đã được thực hiện.
- Chứng cứ số dư độc lập mô phỏng `EV-SNAP-09` tại 09:00 là **103 ĐVĐC** cho đúng ô sổ. Chứng cứ đã tồn tại, được người có thẩm quyền xác nhận; bài chỉ dùng bản tham chiếu để đối chiếu.
- Danh mục nguồn đã đóng cho cửa sổ `MAN-01` được xác nhận lúc 09:15, liệt kê đúng bốn bản ghi có thứ tự 71–74. Không có nguồn hoặc biến động khác trong ca.

Bảng bản ghi chuẩn hóa:

| Mã sự kiện | Thứ tự | Thời điểm nghiệp vụ nguồn khai báo | Trung tâm nhận | Nội dung lịch sử được xác minh | Delta sổ mô phỏng |
|---|---:|---|---|---|---:|
| `EA-71` | 71 | 08:10 | 08:12 | Biến động `MV-71`, dòng `DOC-71/1` | -5 |
| `EA-72` | 72 | 08:20 | 09:07 | Biến động `MV-72`, dòng `DOC-72/1` | -8 |
| `EA-73` | 73 | 08:35 | 09:09 | Biến động `MV-73`, dòng `DOC-73/1` | -4 |
| `EA-74` | 74 | 08:45 | 09:06 | Cập nhật trạng thái của `DOC-72/1`, không có biến động mới | 0 |

Các delta là **số học trên sổ trừu tượng**, không phải lượng hàng cấp phát. Để đơn giản việc tính, ca giả định mỗi tác động được chấp nhận tại thời điểm nhận sau khi các kiểm tra tương ứng đã đạt; ngoại lệ duy nhất về phụ thuộc là `EA-74` chờ liên kết với `EA-72` đến 09:07.

Nguồn truyền lại `EA-72` cùng nội dung lúc 09:08 vì kết quả phản hồi lần trước chưa rõ. Lần truyền lại không nằm thêm trong bốn mã duy nhất của `MAN-01`. Thời điểm 09:06 nhận trạng thái 74 trước các bản ghi 72 và 73 là tín hiệu cần kiểm tra dải thiếu, không phải bằng chứng đã nhận đủ đến 74.

### 6.2. Sổ theo các mức tri thức

| Mốc tri thức K | Tác động đã chấp nhận thuộc cửa sổ | `B(09:00,K)` | Chênh lệch so với 103 | Nhận định |
|---|---|---:|---:|---|
| 09:05 | `EA-71` | `120 - 5 = 115` | `103 - 115 = -12` | Chưa đủ dữ liệu; không kết luận thiếu hụt vật chất |
| 09:08 | `EA-71`, `EA-72`; `EA-74` liên kết nhưng không tạo tác động | `120 - 5 - 8 = 107` | `103 - 107 = -4` | `EA-72` truyền lại không trừ lần nữa; vẫn thiếu 73 |
| 09:10 | `EA-71`, `EA-72`, `EA-73`; `EA-74` delta 0 | `120 - 5 - 8 - 4 = 103` | `0` | Khớp số học nhưng chưa đủ bằng chứng đóng cửa sổ nguồn tại mốc này |
| 09:20 | Cùng tập tác động, có `MAN-01` đã kiểm tra và phê duyệt | `103` | `0` | Đủ điều kiện ghi kết luận khớp cho đúng phạm vi ca |

Số 115 ở bản 09:05 phản ánh tập dữ liệu trung tâm đã biết, không phải con số cần sửa đè để che khoảng trễ. Bản báo cáo 09:20 phải giải thích được tại sao số dư lịch sử cùng mốc 09:00 đã thay đổi giữa hai phiên bản.

Nếu hệ thống trừ thêm lần truyền lại `EA-72`, nó cho `95` thay vì `103`. Đây là lỗi ghi sổ trùng, không phải lý do tạo một dòng tăng 8 không có căn cứ. Cần rà soát dòng đã ghi trùng và lập điều chỉnh có phê duyệt, giữ nguyên chuỗi truy vết. Nếu trừ thêm `EA-74` theo delta của chứng từ trước, hệ thống cũng sai vì đã nhầm cập nhật trạng thái với biến động mới.

### 6.3. Các điểm thiết kế cần được chủ nghiệp vụ quyết định

1. **Thông báo nào được phép sinh biến động?** Bảng ánh xạ loại sự kiện và phiên bản chứng từ phải chỉ rõ, không dùng mọi trạng thái “hoàn tất” để trừ tồn.
2. **Nguồn xác nhận đã xuất đủ bằng cách nào?** Ca dùng `MAN-01`; thực tế cần giao thức đóng cửa sổ có phạm vi, không suy từ trạng thái kết nối.
3. **Ai phê duyệt kết luận?** Người duyệt khác người đề xuất sửa sổ trong mô hình phân quyền bài học; người quản trị tích hợp không tự trở thành người duyệt nghiệp vụ.
4. **Báo cáo nào được dùng?** Người xem phải nhận biết báo cáo tạm thời và báo cáo lịch sử đã phê duyệt; báo cáo tạm không được mô tả như số dư đã đối chiếu xong.
5. **Mốc nào được giữ lại?** Cần tái hiện bản 09:05 với số 115 và bản 09:20 với số 103, không chỉ lưu trạng thái cuối.

### 6.4. Nhánh ngoại lệ, không cộng vào ca chính

**Nhánh A: cùng mã, khác nội dung.** Một bản nhận thêm mang mã `EA-72` nhưng delta `-9` thay vì `-8`. Giữ nguyên nội dung gốc đã tiếp nhận, lưu bản xung đột, không ghi đè hoặc áp dụng thêm. Đánh dấu phiên đối chiếu có xung đột chưa giải quyết. Dù số dư sổ đang bằng chứng cứ 103, chưa đủ cơ sở chốt “khớp” cho đến khi có quyết định về xung đột.

**Nhánh B: thiếu bản ghi 73.** Đến 09:20 vẫn không có `EA-73`, trong khi `MAN-01` liệt kê mã đó. Sổ là 107 và chênh lệch -4. Kết luận phù hợp là còn thiếu dữ liệu nguồn với tham chiếu cụ thể; không tự tạo `EA-73`, không tạo giảm 4 để khớp.

**Nhánh C: trạng thái cập nhật đến trước bản gốc.** `EA-74` đến trước `EA-72`; lưu chờ liên kết, không đoán delta từ phiên bản sau. Khi bản gốc đến và được xác minh, liên kết hai bản ghi với cùng dòng chứng từ, chỉ `MV-72` tạo tác động -8.

**Nhánh D: chứng cứ khác ô sổ.** Nếu chứng cứ 103 thực chất gồm cả `L-M` và `L-N`, không sử dụng để chứng minh ô `L-M` khớp. Báo cáo chuyển thành thiếu chứng cứ cùng phạm vi, kể cả khi phép trừ cho ra không.

### 6.5. Phiếu kết luận hoàn chỉnh của ca chính

Sau khi kiểm tra các đầu vào ở mục 6.1, áp dụng hai tầng chống trùng, giải quyết liên kết `EA-74` và kiểm tra `MAN-01`, sản phẩm BA có thể thể hiện thành phiếu dưới đây. Các mã báo cáo, quy tắc và vai trò duyệt trong phiếu cũng là dữ liệu giả lập; chúng bổ sung định danh cho kết quả đã tính, không thêm biến động vào ca.

| Trường của phiếu | Giá trị đã hoàn thiện |
|---|---|
| Báo cáo và phiên bản | `REP-A/02`; liên kết bản tạm `REP-A/01` có mốc tri thức 09:05 và số dư 115 |
| Phạm vi ô sổ | `CS-SYN / K-A / OBJ-X / L-M / S-1 / ĐVĐC` |
| Cửa sổ và mốc tri thức | Ngày `2031-04-06`, `+07:00`; cửa sổ `[08:00,09:00)`, mốc nghiệp vụ 09:00, mốc tri thức 09:20 |
| Số dư đầu và nguồn kỳ vọng | `OPEN-01 = 120`; `REG-01` gồm `SRC-A/STREAM-K/EPOCH-7` |
| Lần nhận, sự kiện và biến động | 5 lần nhận; 4 sự kiện duy nhất `EA-71` đến `EA-74`; 3 biến động `MV-71`, `MV-72`, `MV-73` |
| Quy tắc dùng tính toán | `SYN-REC-01`: áp dụng quy tắc thời gian, hai tầng chống trùng và điều kiện chốt tại mục 3–5 |
| Tập tác động cuối cùng | `MV-71 = -5`, `MV-72 = -8`, `MV-73 = -4`; `EA-74 = 0`; lần truyền lại `EA-72` không thêm tác động |
| Số dư và chênh lệch | `120 - 5 - 8 - 4 = 103`; chứng cứ `EV-SNAP-09 = 103`; chênh lệch `0 ĐVĐC` |
| Bằng chứng đầy đủ | `MAN-01` xác nhận lúc 09:15 đã được đối chiếu với 4 mã duy nhất, đúng luồng, phiên và cửa sổ; không còn khoảng thiếu hay xung đột trong ca chính |
| Kết luận và trách nhiệm | Khớp trong đúng phạm vi trên; nhân sự đối chiếu đề xuất, người có quyền duyệt khác người đề xuất chấp thuận lúc 09:20 theo giả định ca |
| Quan hệ phiên bản | Giữ nguyên `REP-A/01`; phiên bản mới giải thích mức giảm 12 do dữ liệu đến muộn đã xác minh, không sửa đè số 115 |

**Quy tắc nghiệm thu phiếu:** Với cùng bộ đầu vào và phiên bản quy tắc, lần tính lại phải tái hiện 103 và cùng tập ba biến động. Nếu thay đầu vào bằng nhánh A, B hoặc D, đầu ra phải ghi ngoại lệ tương ứng thay vì giữ kết luận “khớp” của ca chính. Phiếu không phê duyệt cấp phát mới, không xác nhận quyền lợi bảo hiểm thực tế và không tạo chứng từ thu/hoàn tiền.

## 7. Tách sổ kho khỏi viện phí và phần từng bên chịu

Một chứng từ lịch sử có thể liên quan dòng phí, nhưng có ba câu hỏi độc lập:

- Biến động kho nào đã được xác minh và ghi đúng một lần?
- Dòng phí nào được công nhận, điều chỉnh hoặc đang tranh chấp?
- Khoản nào người bệnh hoặc bên thanh toán thứ ba phải chịu, khoản nào đã thực thu, phải thu hay chờ hoàn?

Ví dụ tài chính độc lập về số học, cùng dùng mã liên kết `DOC-72/1`: dòng phí mô phỏng `FEE-72` là **80.000 đồng**, phân bổ theo quy tắc ca đã duyệt: người bệnh **30.000 đồng**, bên bảo hiểm mô phỏng **50.000 đồng**. Người bệnh đã nộp 30.000 đồng, bên bảo hiểm chưa trả khoản nào. Khi đó:

```text
Phí được ghi nhận              = 80.000
Phần người bệnh chịu           = 30.000
Phần bên bảo hiểm mô phỏng chịu = 50.000
Thực thu                       = 30.000
Phải thu bảo hiểm còn lại      = 50.000
```

Đây là phân bổ giả lập, không khẳng định quyền lợi thực tế hoặc tỷ lệ chi trả bảo hiểm. Sự kiện `EA-72` đến muộn hay bị truyền lại không tạo thêm dòng phí 80.000 đồng và không tự phát sinh khoản thu mới. Các khóa chống trùng của sổ phí và sổ thu cần được xác định riêng, liên kết với chứng từ nguồn.

Nếu xuất hiện **yêu cầu hủy phí sau khi đã thu**, yêu cầu chưa phải quyết định hủy và chưa phải biên nhận hoàn tiền. Chừng nào chưa có quyết định hợp lệ, bảng phí trên chưa bị tự xóa. Nếu trong một nhánh riêng, người có quyền phê duyệt hủy toàn bộ dòng phí theo quy tắc mô phỏng, cần thể hiện dòng đảo phí, giảm phần phải thu bảo hiểm và nghĩa vụ hoàn 30.000 đồng cho người bệnh. Trước khi khoản hoàn thực sự hoàn tất, không ghi “đã hoàn”.

Cả yêu cầu hủy lẫn phê duyệt hủy phí đều không tự cộng lại ĐVĐC vào sổ kho. Tác động kho chỉ xuất hiện khi có bằng chứng nghiệp vụ kho tương ứng được kiểm tra và phê duyệt theo quy trình riêng; bài không hướng dẫn việc nhận lại hoặc xử lý sản phẩm. Không trộn tổng tiền với tổng ĐVĐC.

## 8. Điều chỉnh có lưu vết, không sửa đè lịch sử

Có thể phát hiện sai sót sau khi dữ liệu đã được chấp nhận. Khi đó phải tách:

- **Sửa thông tin mô tả không tác động số dư:** tạo phiên bản với lý do và nguồn thay đổi, không tự cộng hoặc trừ.
- **Hủy tác động ghi nhầm hoặc thay tác động:** cần tham chiếu dòng gốc, quyết định phê duyệt và các dòng điều chỉnh minh bạch.
- **Dữ liệu thiếu đến muộn:** bổ sung sự kiện đã xác minh, không giả làm điều chỉnh mất mát.
- **Sửa liên kết hồ sơ/lượt khám:** giữ định danh biến động kho, không tạo lần xuất mới chỉ vì đổi liên kết.

Nếu cần hủy tác động sai `-8` và thay bằng tác động mô phỏng `-6`, một mô hình sổ bù minh họa gồm: dòng gốc `-8`, dòng bù `+8` tham chiếu dòng gốc và dòng thay thế `-6`. Tổng đóng góp của chuỗi là `-6`; không chỉ sửa số `-8` thành `-6` rồi mất lịch sử. Đây là **nhánh minh họa độc lập**, không thay dữ kiện 103 của ca chính. Quyền phê duyệt, ngày ghi sổ và ảnh hưởng kỳ đóng phải được xác định trước khi thực hiện bất kỳ điều chỉnh nào.

GS1 EPCIS có cơ chế khai báo sự kiện trước là sai và tham chiếu sự kiện hiệu chỉnh mà không sửa bản gốc. Mô hình dòng bù ở đây là thiết kế sổ nội bộ để học cách lưu vết, **không đồng nhất** với cấu trúc hoặc ngữ nghĩa `ErrorDeclaration` của EPCIS. [GS1 EPCIS 2.0, mục 7.4.1.2](https://ref.gs1.org/standards/epcis/2.0.0/).

Truy nguyên phiên bản phải trả lời được: dữ liệu nào tạo ra kết luận, ai kiểm tra, ai duyệt, dùng quy tắc nào, thay kết luận trước vì sao. FHIR Provenance cung cấp cách biểu diễn nguồn gốc và hoạt động tạo hoặc sửa phiên bản tài nguyên; bài tham khảo vai trò đó, không coi Provenance là sổ kho. [HL7 FHIR R4: Provenance](https://hl7.org/fhir/R4/provenance.html).

## 9. Phân quyền và bằng chứng kiểm toán

| Vai trò trong mô hình bài học | Quyền cần có theo phạm vi | Quyền không mặc định có |
|---|---|---|
| Nhân sự đối chiếu kho được phân công | Xem bản ghi lịch sử đúng cơ sở/kho; lập bảng giải trình và đề xuất | Tự sửa bản gốc, tự phê duyệt đề xuất của mình |
| Người chịu trách nhiệm nguồn | Xác nhận danh mục xuất, chứng từ và khoảng dữ liệu đã đóng | Duyệt thay phần tài chính hoặc xem toàn bộ hồ sơ người bệnh |
| Quản trị tích hợp | Xem tình trạng tiếp nhận, khoảng thiếu và mã lỗi kỹ thuật tối thiểu | Duyệt biến động kho, sửa khoản phí hoặc đọc nội dung lâm sàng không cần thiết |
| Người có quyền duyệt đối chiếu | Xem bằng chứng cần thiết, chấp thuận/từ chối kết luận theo phân công | Bỏ qua kiểm soát chuyên môn hay xóa nhật ký |
| Nhân sự viện phí/bảo hiểm | Xem dòng phí, phần bên chịu và chứng từ liên quan trong phạm vi | Tự sửa delta sổ kho từ quyết định tài chính |
| Kiểm toán viên được phân quyền | Đọc phiên bản, quyết định và chuỗi truy nguyên cần thiết | Tự ghi sổ hoặc thay đổi bằng chứng |

Các quyền cần gắn với cơ sở, kho, nhiệm vụ và thời gian truy cập phù hợp. Màn hình đối chiếu mặc định chỉ hiển thị mã hồ sơ/lượt khám giả lập hoặc tham chiếu tối thiểu; không cần mở chẩn đoán, kết quả chi tiết hay toàn bộ lịch sử người bệnh. Mã hóa định danh không mặc nhiên làm dữ liệu thực tế trở thành dữ liệu vô danh, nên ánh xạ ngược nếu có vẫn cần kiểm soát riêng.

Nhật ký cần ghi việc xem/xuất dữ liệu, đề xuất, duyệt/từ chối, thay đổi phạm vi và công bố báo cáo; kết quả thất bại cũng có ý nghĩa. Quyền xem nhật ký thô phải được giới hạn. AuditEvent của FHIR phục vụ ghi nhận hoạt động kiểm toán; nhiều bản ghi kiểm toán từ nhiều thành phần không đồng nghĩa nhiều biến động kho. [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html).

## 10. Yêu cầu nghiệp vụ và tiêu chí nghiệm thu ban đầu

Các tiêu chí sau dành cho mô hình đối chiếu lịch sử của bài, không phải tiêu chuẩn vận hành cấp phát.

| Mã | Yêu cầu | Kết quả quan sát để nghiệm thu |
|---|---|---|
| RC-01 | Tách mốc nghiệp vụ và mốc tri thức | Cùng mốc 09:00 tái hiện được bản 09:05 là 115 và bản 09:20 là 103, có nhãn và tập đầu vào rõ ràng |
| RC-02 | Chống trùng sự kiện | Nhận `EA-72` hai lần cùng nội dung chỉ có một tác động -8; lưu được cả hai lần tiếp nhận |
| RC-03 | Phát hiện xung đột | Cùng khóa `EA-72` khác delta tạo ngoại lệ, không ghi đè và không tự tạo tác động thứ hai |
| RC-04 | Giữ phụ thuộc | Nhận `EA-74` trước bản gốc không sinh biến động; sau liên kết vẫn delta 0 |
| RC-05 | Không chốt vì khớp số học | Ở 09:10 số dư 103 vẫn chưa được chốt khi chưa kiểm tra `MAN-01` |
| RC-06 | Xác minh phạm vi nguồn | Thiếu nguồn kỳ vọng hoặc còn khoảng thiếu phải hiển thị rõ phần chưa đủ, không gắn nhãn hoàn tất |
| RC-07 | Không điều chỉnh để che lỗi | Khi thiếu `EA-73`, báo cáo thể hiện 107 và chênh lệch -4, không sinh dòng giảm 4 vô căn cứ |
| RC-08 | Tách kho và tài chính | Truyền lại `EA-72` không tạo thêm phí; yêu cầu hủy phí không tự sinh dòng tăng kho hoặc báo đã hoàn |
| RC-09 | Lưu phiên bản và trách nhiệm | Từ một số dư báo cáo truy ngược được chứng từ, tập sự kiện, quy tắc, bằng chứng và người duyệt |
| RC-10 | Giới hạn truy cập | Người chỉ có quyền tích hợp không duyệt điều chỉnh kho; người chỉ có quyền kho không sửa phân bổ bảo hiểm |

## Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả | Cách đặc tả lại |
|---|---|---|
| Dùng số dư nguồn đến sau để thay toàn bộ số dư trung tâm | Mất các biến động hợp lệ từ nguồn khác hoặc mất dấu vết | Đối chiếu từng tập sự kiện và ảnh chụp có phạm vi, không áp dụng quy tắc “bản mới nhất thắng” cho số dư |
| Dùng giờ nhận để đặt mọi bản ghi vào kỳ | Báo cáo sai lịch sử, che độ trễ | Giữ cả thời gian nguồn khai báo và thời gian nhận; nêu chính sách kỳ riêng |
| Đếm số lần nhận như số nghiệp vụ | Trừ kho, ghi phí hoặc yêu cầu thanh toán trùng | Tách lần truyền, sự kiện và biến động nghiệp vụ |
| Thấy trạng thái cuối là hoàn tất thì trừ lại | Một chứng từ cập nhật nhiều lần tạo nhiều tác động | Dùng bảng ánh xạ sự kiện sang tác động và khóa biến động ổn định |
| Kết nối đã lên nên coi dữ liệu đã đủ | Chốt trước khi nhận dữ liệu bị chậm | Xác minh từng nguồn, danh mục xuất và khoảng thiếu |
| Số dư khớp nên bỏ qua xung đột | Hai sai sót bù nhau, không thể giải trình | Kiểm tra mức dòng, cùng chiều sổ và tất cả ngoại lệ trọng yếu |
| Hủy thu tiền là nhập lại kho | Sổ kho và sổ tiền cùng sai | Xử lý theo bằng chứng riêng của từng sổ, liên kết qua chứng từ |
| Gộp hồ sơ rồi gộp luôn mọi biến động | Mất hoặc trùng lịch sử độc lập | Bảo toàn mã biến động, chỉ cập nhật quan hệ định danh có lưu vết |
| Hiển thị tất cả thông tin người bệnh để tiện đối chiếu | Vượt nhu cầu truy cập | Chỉ đưa dữ liệu cần thiết cho vai trò và cho phép mở rộng có kiểm soát khi thực sự cần |

## Bài thực hành

Các bài dưới đây tách biệt, không cộng vào ca chính.

### Bài 1. Đến muộn và truyền lại

Ô sổ mô phỏng `CELL-B` có số dư đầu 70 ĐVĐC. Trong một cửa sổ đã xác định, trung tâm đã chấp nhận biến động `VB-1 = -6`. Sau đó nhận `VB-2 = -9` có bằng chứng hợp lệ và một lần truyền lại đúng nội dung của `VB-2`. Chứng cứ độc lập cùng mốc và cùng ô là 55 ĐVĐC. Danh mục xuất nguồn chưa được xác nhận đóng.

Yêu cầu:

1. Lập bảng số dư trước và sau khi nhận `VB-2`, chỉ rõ ảnh hưởng của lần truyền lại.
2. Phân biệt kết luận khớp số học với điều kiện chốt đối chiếu.
3. Nêu bằng chứng còn thiếu; không đề xuất dòng điều chỉnh cho khớp.

### Bài 2. Khác phạm vi và trùng nghiệp vụ

Hai sự kiện `EC-11` và `EC-12` có mã khác nhau nhưng cùng tham chiếu một mã biến động `MC-1`. Chưa biết đó là lỗi cấp mã hay hai dòng nghiệp vụ khác nhau. Sổ cần đối chiếu cho riêng `L-P`, trong khi chứng cứ số dư tổng hợp bao gồm cả `L-P` và `L-Q`.

Yêu cầu:

1. Liệt kê hai ngoại lệ độc lập, không dùng tổng bằng nhau để đóng chúng.
2. Nêu những định danh và chứng từ cần xác minh trước khi chấp nhận thêm tác động.
3. Xác định ai cần xác nhận phạm vi chứng cứ, ai có quyền duyệt kết luận và dữ liệu người bệnh nào thực sự cần xem.

### Bài 3. Kho và khoản hoàn là hai sổ riêng

Dòng phí giả lập `FEE-D` là 60.000 đồng, phần người bệnh chịu 20.000 đồng đã thu đủ, phần bảo hiểm mô phỏng chịu 40.000 đồng chưa thu. Trung tâm nhận thêm yêu cầu hủy toàn bộ phí nhưng chưa có phê duyệt và chưa có bằng chứng nghiệp vụ kho tương ứng. Đồng thời một bản ghi lịch sử của chứng từ liên quan được truyền lại cùng khóa và cùng nội dung.

Yêu cầu:

1. Lập bảng trạng thái yêu cầu hủy, phí, phần mỗi bên chịu, khoản thực thu, khoản phải thu và sổ kho mà không tự suy diễn kết quả.
2. Viết hai tiêu chí nghiệm thu chống ghi phí và ghi kho trùng, nêu đầu vào và kết quả quan sát.
3. Nêu chuỗi bằng chứng cần có nếu về sau được phê duyệt điều chỉnh, đồng thời giữ nguyên lịch sử ban đầu.

### Bài 4. Dữ liệu đến sau báo cáo đã duyệt

Ca độc lập `CELL-E` có cửa sổ `[09:00,10:00)`, số dư đầu 50 ĐVĐC. Báo cáo `REP-E/01` với mốc tri thức 10:30 đã được duyệt dựa trên một biến động `ME-1 = -7`, chứng cứ độc lập tại 10:00 bằng 43 và danh mục nguồn khi đó được cho là đã đóng đủ.

Đến 11:00, trung tâm nhận bản ghi lịch sử `EE-2`, mã biến động riêng `ME-2 = -3`, thời điểm nghiệp vụ 09:50; nguồn và chứng từ của tác động này đã được xác minh, không trùng `ME-1`. Người chịu trách nhiệm nguồn xác nhận danh mục cũ bỏ sót `EE-2`, nhưng chưa có danh mục thay thế được duyệt. Chứng cứ độc lập vẫn là 43. Tài khoản quản trị tích hợp chỉ có quyền xem tình trạng tiếp nhận, không có quyền duyệt đối chiếu, yêu cầu ghi đè `REP-E/01` và tự công bố kết luận khớp.

Yêu cầu:

1. Lập nội dung bản đề xuất `REP-E/02` tại mốc tri thức 11:00: tập tác động, số dư tính lại, chênh lệch, hai vấn đề chưa đủ điều kiện chốt.
2. Nêu cách giữ bản cũ, liên kết lý do thay đổi và xử lý yêu cầu vượt quyền; không thực hiện yêu cầu đó.
3. Viết ba tiêu chí nghiệm thu cho phiên bản, bằng chứng đóng nguồn và quyền phê duyệt. Chỉ rõ thông tin cần ghi nhật ký, không tự tạo dòng cân sổ.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Trước `VB-2`: `70 - 6 = 64`, chênh lệch `55 - 64 = -9`. Sau `VB-2`: `70 - 6 - 9 = 55`, chênh lệch 0; lần truyền lại giữ nguyên 55 vì không phải biến động mới. Kết luận chỉ là khớp số học. Còn thiếu xác nhận đóng danh mục nguồn cho đúng cửa sổ và kiểm tra danh mục đó với các bản ghi đã nhận; sau đó vẫn cần kiểm tra các điều kiện chốt khác và người có quyền duyệt. Không tạo dòng tăng hoặc giảm để thay bằng chứng còn thiếu.

**Bài 2.** Hai ngoại lệ là nghi trùng nghiệp vụ `MC-1` dưới hai mã sự kiện và chứng cứ không cùng phạm vi lô. Cần xác minh nguồn/luồng/phiên, khóa sự kiện, nội dung, mã biến động, dòng và phiên bản chứng từ; chưa chấp nhận thêm tác động chỉ vì `EC-12` là mã mới. Người phụ trách nguồn xác nhận các chứng từ và phạm vi bằng chứng; người có quyền đối chiếu duyệt kết luận sau khi có chứng cứ riêng cho `L-P` hoặc bảng phân tách được xác minh. Chỉ xem các mã liên kết cần thiết, không mở toàn bộ hồ sơ người bệnh để giải quyết một sai lệch phạm vi kho.

**Bài 3.** Yêu cầu hủy đang chờ duyệt; phí vẫn 60.000, người bệnh chịu 20.000, bảo hiểm mô phỏng chịu 40.000, thực thu 20.000, phải thu bảo hiểm 40.000, chưa có khoản hoàn hoàn tất. Sổ kho không đổi do yêu cầu hủy hay lần truyền lại. Hai tiêu chí mẫu: (a) khi nhận lại bản ghi cùng khóa và cùng nội dung, không thêm tác động kho, nhưng lưu được lần tiếp nhận; (b) khi nhận yêu cầu hủy chưa duyệt, không thêm/đảo dòng phí hay tạo biên nhận hoàn, tổng phí vẫn 60.000. Nếu sau này hủy toàn bộ được duyệt, lưu yêu cầu, quyết định, dòng đảo phí và phân bổ, giảm phải thu 40.000 và ghi nghĩa vụ hoàn 20.000; chỉ xác nhận đã hoàn khi có bằng chứng khoản hoàn thực tế. Giữ liên kết dòng gốc. Tác động kho nếu có phải có bằng chứng và phê duyệt riêng, không suy ra từ tiền.

**Bài 4.** Bản đề xuất dùng `ME-1` và `ME-2`, tính `50 - 7 - 3 = 40`, chênh lệch `43 - 40 = +3 ĐVĐC`. Không thay chứng cứ 43 bằng số tính 40. Hai vấn đề còn mở là danh mục nguồn thay thế chưa được duyệt và chênh lệch +3 chưa giải thích; không gắn nhãn khớp. Giữ `REP-E/01` cùng tập đầu vào, mốc tri thức và quyết định cũ, đồng thời hiển thị cảnh báo có dữ liệu mới ảnh hưởng; `REP-E/02` liên kết bản cũ và ngoại lệ bỏ sót nguồn, còn chờ kiểm tra/phê duyệt. Từ chối yêu cầu ghi đè và tự duyệt của quản trị tích hợp theo quyền đã cho.

Ba tiêu chí nghiệm thu mẫu cho Bài 4:

- Với `REP-E/01` đã duyệt, khi thêm bản đề xuất `REP-E/02`, truy vấn riêng vẫn tái hiện bản cũ bằng 43 tại mốc tri thức 10:30 và bản đề xuất bằng 40 tại 11:00, có lý do thay đổi.
- Khi chưa có danh mục nguồn thay thế được duyệt hoặc còn chênh lệch +3 chưa giải quyết, thao tác đề xuất chốt không công bố kết luận khớp và phải nêu đủ hai ngoại lệ.
- Khi tài khoản chỉ có quyền tích hợp yêu cầu ghi đè/tự duyệt, không đổi báo cáo đã duyệt hay quyền; nhật ký giữ danh tính tài khoản, hành động, phạm vi, thời điểm và kết quả từ chối. Nhật ký của phiên bản mới còn liên kết đầu vào, quy tắc, người đề xuất và người duyệt nếu về sau có quyết định hợp lệ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao nhãn “số dư tại 09:00” chưa đủ để tái hiện một báo cáo lịch sử?
2. Khóa sự kiện khác khóa biến động nghiệp vụ ở điểm nào, và vì sao chỉ kiểm tra một tầng có thể bỏ sót trùng?
3. Một thông báo trạng thái chứng từ hợp lệ có nhất thiết phải tạo tác động kho không? Giải thích bằng quan hệ giữa sự kiện và biến động.
4. Vì sao gộp hồ sơ người bệnh hoặc sửa phiên bản kết quả dịch vụ không tự cho phép xóa dòng kho hay hoàn tiền?
5. Nhiều nhật ký AuditEvent cho một hoạt động có chứng minh rằng đã có nhiều biến động kho không? Vai trò của Provenance khác ở đâu?
6. Một báo cáo khớp số học nhưng chưa đủ bằng chứng nguồn khác báo cáo có chênh lệch đã được phê duyệt xử lý như thế nào?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Cần biết cả mốc nghiệp vụ, mốc tri thức, ô sổ, số dư đầu, nguồn và phiên bản quy tắc. Dữ liệu đến muộn có thể làm kết quả ở cùng mốc nghiệp vụ thay đổi giữa hai lần chạy mà không có dịch chuyển mới lúc nhận.
2. Khóa sự kiện nhận diện một sự kiện ổn định trong nguồn/luồng/phiên; khóa biến động nhận diện tác động nghiệp vụ qua chứng từ. Hai mã sự kiện có thể cùng chỉ một biến động, nên mã sự kiện khác nhau không đủ để cho phép ghi hai lần.
3. Không. Thông báo trạng thái có thể bổ sung thông tin hoặc liên kết chứng từ mà không khẳng định thêm biến động. Bảng ánh xạ đã duyệt phải quyết định tác động; trong ca chính `EA-74` có delta 0 dù bản ghi hợp lệ.
4. Hồ sơ, kết quả, kho và tiền có định danh, phiên bản và căn cứ riêng. Thay liên kết định danh hoặc kết quả phải giữ truy nguyên; chỉ chứng cứ và phê duyệt phù hợp của từng sổ mới làm thay đổi sổ đó, không suy ra từ thao tác trên đối tượng khác.
5. Không. Các thành phần có thể ghi kiểm toán cho cùng hoạt động, còn tác động kho vẫn dựa trên định danh nghiệp vụ. Provenance giúp truy nguồn hoạt động tạo/sửa một phiên bản; nhật ký kiểm toán giúp xác định hành động truy cập/xử lý và trách nhiệm liên quan, không thay sổ kho.
6. Báo cáo thứ nhất vẫn chưa đủ điều kiện chốt vì chưa chứng minh tính đầy đủ, dù chênh lệch bằng 0. Báo cáo thứ hai có thể được chốt với nhãn “chênh lệch đã có quyết định xử lý” khi đủ điều kiện và quyền duyệt, nhưng không được đổi thành “khớp” hay làm mất dấu chênh lệch và quyết định đó.

</details>

## Checklist nghiệm thu

- [ ] Phạm vi chỉ gồm đối chiếu bản ghi lịch sử giả lập sau gián đoạn; không có hướng dẫn cấp phát khi mất kết nối hoặc xử lý vật chất.
- [ ] Mỗi báo cáo ghi đủ cơ sở, kho, đối tượng, lô, trạng thái, đơn vị trừu tượng và cửa sổ có múi giờ.
- [ ] Mốc nghiệp vụ, mốc tri thức, số dư đầu và phiên bản quy tắc đủ để tái hiện từng lần tính.
- [ ] Lần truyền lại cùng nội dung không thêm biến động; cùng khóa khác nội dung giữ cả bằng chứng và mở ngoại lệ.
- [ ] Hai mã sự kiện tham chiếu cùng biến động được kiểm tra ở tầng nghiệp vụ trước khi chấp nhận thêm tác động.
- [ ] Cập nhật trạng thái đến trước chứng từ gốc không sinh tác động giả và giữ được liên kết phụ thuộc.
- [ ] Danh sách nguồn kỳ vọng, danh mục xuất đã đóng và khoảng thiếu được đối chiếu trước khi đề xuất chốt.
- [ ] Chứng cứ độc lập cùng ô sổ và mốc; nếu thiếu chứng cứ phù hợp, chênh lệch ghi chưa xác định, không ghi 0.
- [ ] Tái hiện được ca chính 115 → 107 → 103; không kết luận khớp trước khi đủ bằng chứng và phê duyệt.
- [ ] Bản báo cáo đã duyệt không bị ghi đè khi dữ liệu đến muộn; phiên bản mới giữ đầu vào, lý do và chuỗi quyết định.
- [ ] Hủy phí, khoản phải thu, nghĩa vụ hoàn và đã hoàn được phân biệt; không tự tạo tác động kho từ quyết định tài chính.
- [ ] Người đề xuất không tự duyệt; tài khoản tích hợp không có quyền duyệt nghiệp vụ, dữ liệu xem/xuất và nhật ký chỉ trong phạm vi được cấp.

## Tài liệu tham khảo

- [GS1 EPCIS Standard 2.0](https://ref.gs1.org/standards/epcis/2.0.0/): tra mục 7.4.1 về dữ liệu sự kiện, 7.4.1.2 về khai báo sai và 8.1.2 về ghi nhận sự kiện. Tham khảo thời gian và truy vết; không phải yêu cầu mọi cơ sở dùng EPCIS hay nguyên mẫu sổ trong bài.
- [HL7 FHIR R4 MedicationDispense](https://hl7.org/fhir/R4/medicationdispense.html): dùng để phân biệt thông tin sự kiện cấp phát với yêu cầu liên quan. Tài nguyên trao đổi này không tự cung cấp toàn bộ quy tắc đối chiếu kho.
- [HL7 FHIR R4 Provenance](https://hl7.org/fhir/R4/provenance.html): tham khảo ghi nhận nguồn gốc và hoạt động tạo/sửa phiên bản tài nguyên.
- [HL7 FHIR R4 AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tham khảo nhật ký hoạt động và kiểm soát quyền xem dấu vết kiểm toán.

Các nguồn trên đã được mở kiểm tra cho bản soạn này. Khóa chống trùng, trạng thái xử lý, danh mục đóng cửa sổ, số học ĐVĐC và tiêu chí nghiệm thu trong bài là thiết kế minh họa cần được chủ nghiệp vụ phê duyệt khi đặc tả hệ thống cụ thể. Bài không phải hướng dẫn vận hành khi mất kết nối, tiêu chuẩn pháp lý hay hướng dẫn chuyên môn y tế.
