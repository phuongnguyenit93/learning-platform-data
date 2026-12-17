# Hàng đợi theo phòng khám, quầy thu ngân và điểm thực hiện dịch vụ

> **Trọng tâm bài học:** Phân tích ba loại hàng đợi bằng công việc cần xử lý, điều kiện sẵn sàng và đơn vị chịu trách nhiệm, thay vì chỉ gom người theo số gọi. **Nguyên tắc cốt lõi:** Mỗi lần nhận, chuyển hoặc đóng mục chờ phải giữ đúng công việc nguồn, năng lực dùng chung và dấu vết; trạng thái chờ không thay thế trạng thái thanh toán hay phiên bản kết quả.

## Mục tiêu học tập

- Phân biệt hàng đợi theo phòng, theo quầy và theo điểm dịch vụ bằng công việc cần giải quyết.
- Lập bảng cấu hình năng lực để xác định điểm nào được phép nhận công việc nào.
- Mô tả vòng đời một mục chờ và trách nhiệm bàn giao khi đổi điểm phục vụ.
- Đặc tả điều kiện chống gọi trùng, chống tạo mục chờ trùng và kiểm soát dữ liệu hiển thị.
- Kiểm chứng ảnh hưởng của hủy dịch vụ, gộp hồ sơ và điều chỉnh kết quả mà không làm sai lịch sử chờ hoặc số tiền từng bên chịu.

## 1. Phạm vi bài học

Trong một cơ sở y tế, cùng một người có thể lần lượt chờ tiếp nhận tại phòng khám, chờ thanh toán tại quầy thu ngân rồi chờ tại điểm thực hiện dịch vụ. Mỗi lần chờ gắn với một công việc, một đơn vị chịu trách nhiệm và một điều kiện bắt đầu khác nhau. Nếu chỉ thiết kế một danh sách “người bệnh đang chờ”, hệ thống dễ gọi sai nơi, gọi trùng, bỏ sót việc chưa xong hoặc xem việc thu tiền là bằng chứng dịch vụ đã được thực hiện.

Bài học tập trung vào cách BA phân tích ba loại hàng đợi này: xác định đối tượng được xếp hàng, năng lực phục vụ, quy tắc gọi, bàn giao, định danh và quyền xem thông tin. Kiến thức BA cơ bản như cách viết yêu cầu và lập mô hình đã có trong module BUSINESS_ANALYSIS, nên ở đây chỉ áp dụng vào nghiệp vụ vận hành y tế.

**Giới hạn:** Tất cả mã, số tiền, thời điểm và chính sách dưới đây đều là giả lập để học phân tích nghiệp vụ. Quy tắc ưu tiên trong bài chỉ là ưu tiên hành chính. Bài không thiết kế phân loại lâm sàng, không suy luận mức độ khẩn cấp từ triệu chứng và không hướng dẫn chẩn đoán hoặc điều trị. Các quy trình chuyên môn có thẩm quyền nằm ngoài mô hình hàng đợi hành chính này.

## 2. Đối tượng nào thực sự đi vào hàng đợi?

### 2.1. Phân biệt các hồ sơ nghiệp vụ

| Đối tượng | Ý nghĩa trong bài | Ví dụ giả lập | Không được suy ra chỉ từ đối tượng này |
|---|---|---|---|
| Hồ sơ người bệnh | Định danh người và liên kết các hồ sơ liên quan trong phạm vi cơ sở | `PAT-Q01` | Người đó hiện có mặt hoặc đang cần một dịch vụ cụ thể |
| Lịch hẹn | Thỏa thuận về thời gian, dịch vụ và nguồn lực dự kiến | `APT-Q01` | Đã đến nơi, đã thanh toán hoặc đã được phục vụ |
| Lượt khám | Bối cảnh lượt tiếp nhận và cung cấp dịch vụ theo quy tắc cơ sở | `ENC-Q01` | Mọi công việc trong lượt đều hoàn tất |
| Chỉ định/yêu cầu dịch vụ | Yêu cầu một dịch vụ cho đúng người, đúng lượt, có phiên bản và trạng thái | `ORD-Q11` | Dịch vụ đã bắt đầu hoặc kết quả đã được duyệt |
| Công việc thu ngân | Thu, đối chiếu, hoàn tiền hoặc giải quyết vướng mắc tài chính cụ thể | `FIN-Q01` | Nội dung chuyên môn của dịch vụ hoặc kết quả |
| Kết quả | Đầu ra có trạng thái, phiên bản và người có thẩm quyền xác nhận | `RES-Q11/v1` | Mục chờ tại điểm dịch vụ còn cần được gọi lại |
| Mục chờ | Một lần tham gia hàng đợi để thực hiện một bước công việc xác định | `QE-Q101` | Toàn bộ lượt khám đã kết thúc |

Mỗi mục chờ phải chỉ ra **công việc đích**. “Người `PAT-Q01`” chưa đủ để quyết định một mục chờ hợp lệ, vì cùng người đó có thể có hai chỉ định độc lập hoặc hai lượt khác nhau. Ngược lại, việc bấm hai lần để in lại cùng một phiếu không được tạo hai công việc mới.

Sự tách biệt giữa lịch hẹn và lượt thực tế có thể đối chiếu với [HL7 FHIR R4 Appointment](https://hl7.org/fhir/R4/appointment.html) và [Encounter](https://hl7.org/fhir/R4/encounter.html). Đây là tài liệu tham khảo khái niệm, không phải yêu cầu mọi hệ thống phải có cùng cách tạo lượt hoặc cùng tên trạng thái.

### 2.2. Mục chờ, phiếu hiển thị và lần gọi

Ba khái niệm cần có định danh riêng:

1. **Mục chờ:** bản ghi nghiệp vụ bền vững, ví dụ `QE-Q101`.
2. **Mã gọi công khai:** ký hiệu giúp người đang chờ nhận biết lượt, ví dụ `A-017`. Mã này chỉ có ý nghĩa trong phạm vi cơ sở, ngày và nhóm hàng đợi được công bố.
3. **Lần gọi:** một sự kiện gọi mục chờ tại điểm cụ thể, ví dụ `CALL-Q701`, có thời điểm, người thao tác và kết quả.

Một mục chờ có thể có nhiều lần gọi. In lại phiếu hoặc gọi lại không tạo mục chờ mới. Cùng ký hiệu `A-017` ở ngày khác không được xem là cùng người hoặc cùng lượt. Mã gọi là thông tin hiển thị đã giảm nhận diện, vẫn phải được bảo vệ trong ngữ cảnh phù hợp; nó không phải mật khẩu cho phép mở hồ sơ.

## 3. Ba loại hàng đợi và điểm hoàn thành khác nhau

| Loại hàng đợi | Công việc được xếp hàng | Điều kiện nhận thông thường trong mô hình giả lập | Điểm hoàn thành của mục chờ | Đơn vị sở hữu |
|---|---|---|---|---|
| Phòng khám | Tiếp nhận và xử lý phần việc của lượt tại phòng được phân công | Có lượt hợp lệ; đã xác minh hiện diện và định danh theo quy trình; có tuyến hành chính đến phòng | Phòng xác nhận xong bước đang phụ trách, có ghi nhận bàn giao nếu còn việc | Bộ phận/phòng được giao lượt |
| Quầy thu ngân | Một yêu cầu thu, hoàn hoặc đối chiếu có phạm vi xác định | Có tài khoản/lượt hoặc yêu cầu tài chính hợp lệ; biết loại giao dịch | Giao dịch đích đã có kết quả hợp lệ hoặc hồ sơ đã chuyển sang bước xử lý có chủ sở hữu | Bộ phận tài chính/thu ngân |
| Điểm thực hiện dịch vụ | Một công việc thực hiện dịch vụ gắn với chỉ định | Chỉ định còn hiệu lực; đúng năng lực điểm; các điều kiện sẵn sàng đã được xác nhận bởi nguồn có thẩm quyền | Hoàn tất bước phục vụ tại điểm theo định nghĩa đã thống nhất | Đơn vị thực hiện dịch vụ |

Các điều kiện như đã đối chiếu giấy tờ, có xác nhận tài chính hoặc đủ điều kiện tiếp nhận phải có **nguồn trạng thái**. BA không tự biến chúng thành yêu cầu bắt buộc chung cho mọi loại dịch vụ. Nếu cơ sở có trường hợp không yêu cầu thanh toán trước thì cấu hình đó cần được thể hiện, thay vì chặn tất cả mục chờ chưa thu tiền.

Tại điểm dịch vụ, “xong phần việc tại điểm” có thể xảy ra trước khi kết quả được xác nhận hoặc được phép phát hành. Do vậy phải tách:

- Trạng thái mục chờ tại điểm.
- Trạng thái thực hiện chỉ định.
- Trạng thái kết quả và quyền phát hành.
- Trạng thái thanh toán.

Cơ sở cần định nghĩa rõ sự kiện nào đóng mục chờ, không dùng một nút “Xong” để tự động đóng cả bốn đối tượng. [HL7 FHIR R4 Task](https://hl7.org/fhir/R4/task.html) là một tham khảo về theo dõi trạng thái công việc và hàng đợi công việc. Các trạng thái mục chờ trong bài là thiết kế nội bộ giả lập, không phải bảng mã FHIR.

## 4. Hàng đợi logic và điểm phục vụ vật lý

### 4.1. Không đồng nhất một hàng đợi với một căn phòng

**Hàng đợi logic** gom công việc theo chính sách phục vụ. **Điểm phục vụ** là nơi hoặc vị trí thao tác có người/nguồn lực nhận công việc. Quan hệ có thể là:

- Một hàng đợi dùng chung cho nhiều quầy thu ngân có cùng năng lực.
- Một điểm dịch vụ nhận từ nhiều nhóm chờ nhưng chỉ một công việc tại một thời điểm trong cấu hình hiện tại.
- Một phòng có nhiều vị trí phục vụ độc lập; số vị trí thực hoạt động phải được khai báo, không suy ra từ diện tích hoặc số ghế.
- Một điểm còn mở cửa nhưng tạm không nhận công việc mới; các công việc đang làm vẫn được xử lý theo phương án bàn giao.

Về khái niệm, [HL7 FHIR R4 Location](https://hl7.org/fhir/R4/location.html) mô tả địa điểm, còn [HealthcareService](https://hl7.org/fhir/R4/healthcareservice.html) mô tả dịch vụ sẵn có do tổ chức cung cấp tại địa điểm. Việc một địa điểm tồn tại không tự chứng minh dịch vụ và nguồn lực ở đó đang sẵn sàng.

### 4.2. Ma trận năng lực giả lập

| Điểm | Hàng đợi nhận | Loại công việc được nhận | Số vị trí hoạt động đồng thời trong ca giả lập | Hạn chế |
|---|---|---|---:|---|
| `ROOM-A` | `Q-ROOM-A` | Công việc lượt được phân đến phòng A | 1 | Không tự nhận lượt thuộc phòng B |
| `CASH-01` | `Q-PAY` | Thu và đối chiếu thông thường | 1 | Không tự phê duyệt hoàn tiền |
| `CASH-02` | `Q-PAY`, `Q-REFUND` | Thu; chi hoàn sau khi có duyệt hợp lệ | 1 tổng cộng | Hai hàng đợi dùng chung một vị trí, không cộng thành hai |
| `POINT-A1` | `Q-SVA` | Công việc dịch vụ mô phỏng `SVC-A` | 1 | Không nhận `SVC-B` chỉ vì đang trống |
| `POINT-A2` | `Q-SVA` | Công việc dịch vụ mô phỏng `SVC-A` | 1 | Chỉ nhận khi ca đang hoạt động |
| `POINT-B1` | `Q-SVB` | Công việc dịch vụ mô phỏng `SVC-B` | 1 | Không nhận chỉ định đã hủy |

Năng lực thực tế phụ thuộc đồng thời vào lịch hoạt động, người trực được phân quyền, thiết bị/không gian cần có và tình trạng tạm dừng. Quy tắc nội bộ giả lập:

> Chỉ được nhận một mục khi điểm đang nhận việc, hỗ trợ loại công việc, có vị trí trống, nhân sự thao tác có quyền và mục đó đã sẵn sàng.

BA cần hỏi rõ năng lực dùng chung. Nếu `CASH-02` vừa có một giao dịch hoàn đang xử lý, màn hình `Q-PAY` không được tiếp tục xem quầy đó là trống. Với `Q-SVA`, hai điểm đang hoạt động tạo tối đa hai vị trí song song, không đồng nghĩa mọi dịch vụ đều mất cùng một khoảng thời gian.

## 5. Dữ liệu tối thiểu để hàng đợi có thể vận hành và truy vết

### 5.1. Cấu trúc mục chờ

| Nhóm | Trường gợi ý | Mục đích |
|---|---|---|
| Định danh | `queueEntryId`, cơ sở, ngày nghiệp vụ, `publicToken` | Phân biệt bản ghi nội bộ và mã hiển thị |
| Ngữ cảnh | Hồ sơ người, lượt, lịch hẹn nếu có | Kiểm tra đúng người, đúng lượt và nguồn đặt hẹn |
| Công việc | Loại công việc, mã chỉ định/yêu cầu tài chính, bước xử lý, số lần phục vụ hợp lệ | Xác định chính xác thứ được xếp hàng |
| Tuyến | Hàng đợi hiện tại, đơn vị sở hữu, điểm đã nhận nếu có | Biết ai phải xử lý và gọi ở đâu |
| Sẵn sàng | Trạng thái điều kiện tiếp nhận, lý do giữ, nguồn và phiên bản xác nhận | Không gọi nhầm công việc đang bị giữ |
| Thứ tự | Giờ đủ điều kiện chờ, lớp ưu tiên hành chính, chính sách/phiên bản, lý do thay đổi | Giải thích việc chọn mục tiếp theo |
| Vòng đời | Trạng thái, các mốc tạo/gọi/bắt đầu/kết thúc, số lần gọi | Theo dõi tiến độ và đo thời gian |
| Kiểm soát | Phiên bản mục, người nhận việc, yêu cầu chống lặp | Tránh hai quầy cùng nhận và tránh tạo trùng |
| Bàn giao | Mục trước/sau hoặc mã lần chuyển, nơi đi/đến, người nhận, thời điểm xác nhận | Truy vết chuyển hàng đợi |

Không cần chép toàn bộ hồ sơ người bệnh vào mục chờ. Mục chờ giữ tham chiếu, còn màn hình chỉ lấy những trường người dùng được phép xem. Trạng thái tài chính lấy từ nguồn tài chính theo phiên bản/sự kiện hợp lệ; việc sao chép một nhãn “đã thu” từ hôm trước có thể làm mở sai một công việc vừa bị hủy hoặc vừa đổi trách nhiệm thanh toán.

### 5.2. Khóa chống trùng phải theo công việc

Quy tắc giả lập cho một **mục chờ đang hoạt động**:

```text
phạm vi cơ sở + lượt + công việc nguồn + bước xử lý + lần phục vụ hợp lệ
```

Hệ thống phải quy định tập trạng thái nào được tính là đang hoạt động, bao gồm cả mục đang giữ và đang chờ nhận bàn giao. Không chỉ kiểm tra các dòng xuất hiện trên màn hình “đang chờ”.

- Hai yêu cầu do bấm lại cho cùng `ORD-Q11`, cùng bước thực hiện và cùng lần phục vụ trả về cùng mục hiện có.
- `ORD-Q11` và `ORD-Q12` là hai công việc khác nhau dù cùng thuộc `PAT-Q01` và `ENC-Q01`.
- Bản sửa kết quả `RES-Q11/v2` không tự tạo một lần thực hiện mới của `ORD-Q11`.
- Công việc thực hiện lại chỉ xuất hiện khi có yêu cầu hợp lệ mới hoặc lần phục vụ mới được người có thẩm quyền xác nhận. Không suy ra chỉ từ thao tác “gọi lại”.

Khi gộp hồ sơ trùng đã được duyệt, kiểm tra chống trùng cần xét quan hệ định danh sau gộp. Nếu gặp hai mục nghi trùng, chuyển cho người có quyền đối soát công việc; không tự xóa theo họ tên hoặc theo việc hai mã người vừa được liên kết.

## 6. Vòng đời mục chờ

### 6.1. Bộ trạng thái giả lập

| Trạng thái | Ý nghĩa | Ai chịu trách nhiệm tiếp theo? |
|---|---|---|
| `REGISTERED` | Đã ghi nhận công việc, chưa kết luận đủ điều kiện gọi | Đơn vị tiếp nhận/điều phối theo loại công việc |
| `ON_HOLD` | Có điều kiện chưa đạt hoặc có vấn đề cần xác minh | Chủ sở hữu lý do giữ, có hạn kiểm tra lại |
| `WAITING` | Đủ điều kiện hành chính để được chọn gọi | Đơn vị sở hữu hàng đợi |
| `CALLED` | Đã được một điểm nhận và phát lời gọi; chưa xác nhận bắt đầu | Điểm đã nhận |
| `SERVING` | Đã xác nhận đúng người/công việc và bắt đầu bước tại điểm | Điểm phục vụ |
| `TRANSFER_PENDING` | Đang đề nghị chuyển, bên nhận chưa xác nhận | Bên gửi vẫn chịu trách nhiệm theo dõi |
| `COMPLETED` | Đã xong phạm vi công việc của mục chờ | Đơn vị thực hiện lưu chứng cứ hoàn tất |
| `MISSED` | Không đáp ứng lời gọi sau số lần và thời gian cấu hình | Điều phối xử lý quay lại theo chính sách |
| `CANCELLED` | Mục chờ bị hủy với lý do và quyền hợp lệ | Chủ thể hủy và các bộ phận có việc liên quan |

`MISSED` là không gặp tại điểm gọi theo chính sách hàng đợi, không tự động có nghĩa toàn bộ lịch hẹn hoặc lượt khám bị hủy. Không được dùng trạng thái này để tự kết luận người đó không sử dụng dịch vụ trong cả ngày.

### 6.2. Luồng chính và nhánh giữ/chuyển

```mermaid
flowchart TD
    A["REGISTERED: có công việc nguồn"] --> B{"Đủ điều kiện hành chính?"}
    B -->|Chưa đủ| H["ON_HOLD: có lý do và chủ sở hữu"]
    H -->|Nguồn có thẩm quyền xác nhận đã giải quyết| B
    B -->|Đủ| W["WAITING"]
    W -->|Điểm phù hợp nhận thành công| C["CALLED"]
    C -->|Xác minh và bắt đầu| S["SERVING"]
    C -->|Hết giới hạn gọi theo chính sách| M["MISSED"]
    W -->|Đề nghị đổi điểm hoặc tuyến| T["TRANSFER_PENDING"]
    T -->|Bên nhận chấp nhận| W2["WAITING tại nơi nhận"]
    T -->|Từ chối hoặc hết hạn| W
    W2 -->|Điểm nhận thành công| C
    S -->|Xong bước tại điểm| D["COMPLETED"]
    W -->|Hủy hợp lệ trước phục vụ| X["CANCELLED"]
    H -->|Hủy hợp lệ| X
    M -->|Được duyệt quay lại theo chính sách| W
```

Sơ đồ chỉ minh họa các nhánh chính. Khi mục đang `CALLED`, có thể gọi lại trong cùng trạng thái hoặc thu hồi lời gọi trước khi chuyển tuyến nếu chưa bắt đầu. Nếu đang `SERVING`, không chuyển thẳng như một mục chưa được xử lý; cần xác định phần việc đã làm, người chịu trách nhiệm và bước bàn giao tiếp theo. Trạng thái `COMPLETED` không được mở lại để sửa lịch sử tùy ý. Việc đính chính phải là sự kiện có lý do hoặc công việc mới được cho phép.

Mỗi chuyển trạng thái cần chỉ rõ:

- Trạng thái trước và sau, sự kiện gây chuyển.
- Vai trò được phép và điều kiện kiểm tra tại thời điểm thao tác.
- Hành động phụ cần phát đi, ví dụ cập nhật bảng gọi hoặc thông báo bên nhận.
- Nếu thất bại thì mục nằm ở đâu và ai còn chịu trách nhiệm.
- Thời điểm nghiệp vụ và thời điểm hệ thống nhận sự kiện, đặc biệt khi có làm việc ngoại tuyến.

## 7. Chọn mục tiếp theo: đủ điều kiện trước, xếp thứ tự sau

### 7.1. Quy trình chọn gọi

1. Xác định điểm đang thao tác và các loại công việc điểm được nhận.
2. Lọc mục `WAITING` đủ điều kiện, đúng cơ sở/tuyến và chưa được điểm khác nhận.
3. Áp dụng chính sách ưu tiên hành chính đang có hiệu lực cho tập mục hợp lệ.
4. Trong cùng lớp ưu tiên, sắp theo thời điểm đủ điều kiện chờ; dùng mã mục làm khóa phụ ổn định nếu cùng thời điểm.
5. Nhận mục và chiếm vị trí trống như một quyết định thống nhất. Chỉ sau khi nhận thành công mới phát lời gọi công khai.

Hệ quả quan trọng: người có mức ưu tiên hành chính cao hơn vẫn không được gọi vào một điểm không đủ năng lực hoặc khi công việc đang bị giữ. Mục chưa đến nơi không được tự chiếm vị trí đang phục vụ chỉ vì có lịch hẹn sớm hơn.

### 7.2. Chính sách giả lập `ADM-Q1`

Trong tình huống học tập này, cơ sở mô phỏng sử dụng hai lớp tại thời điểm chọn gọi:

- `ASSISTED`: đã có xác nhận hỗ trợ hành chính theo quy trình nội bộ giả lập, chẳng hạn cần người hướng dẫn tại quầy. Nhân viên không được suy đoán lớp này từ ngoại hình hoặc tự xem chẩn đoán.
- `STANDARD`: các mục còn lại đã đủ điều kiện chờ.

Trong cùng lớp áp dụng thứ tự đủ điều kiện chờ. Để tránh các mục `STANDARD` bị bỏ qua liên tục, khi cả hai lớp đều có mục phù hợp, sau tối đa hai lượt chọn `ASSISTED` liên tiếp trên **cùng hàng đợi logic**, lượt tiếp theo chọn mục `STANDARD` lâu nhất. Nếu không có mục phù hợp ở một lớp thì không để điểm rảnh chỉ để chờ đủ tỷ lệ. Khi có nhiều điểm cùng lấy việc, bộ đếm chính sách thuộc hàng đợi dùng chung, không tách độc lập theo từng màn hình.

Đây chỉ là quy tắc hành chính để luyện phân tích. Khi khảo sát thực tế, BA phải xác nhận chính sách được cơ sở phê duyệt, người có thẩm quyền cấp lớp, thời hạn áp dụng và cách giải quyết khiếu nại. Không diễn giải `ASSISTED` là mức độ bệnh, mức khẩn cấp hoặc quyền được xử lý trước mọi quy trình khác. Trường hợp phát sinh yêu cầu chuyên môn phải đi qua quy trình của cơ sở có thẩm quyền, ngoài phạm vi bài.

Mọi thay đổi ưu tiên cần lưu lớp cũ/mới, lý do, người đổi, thời điểm và phiên bản chính sách. Thao tác ghi “ưu tiên” trong ô ghi chú tự do không được tự thay thứ tự gọi.

### 7.3. Đến muộn, vắng lời gọi và quay lại

Cần quyết định riêng ba loại thời điểm: giờ hẹn, giờ đến và giờ đủ điều kiện chờ. Chính sách giả lập của bài tính thứ tự từ giờ đủ điều kiện chờ; giữ giờ đến để phân tích thời gian bị giữ trước đó. Chuyển điểm vì sự cố của cơ sở giữ nguyên mốc đủ điều kiện đã có. Quay lại sau `MISSED` cần điều phối xác nhận và bắt đầu một đoạn chờ mới theo chính sách; đoạn trước vẫn được giữ trong lịch sử.

BA không dùng một công thức cho mọi trường hợp rồi âm thầm sửa thời gian cũ. Các ngưỡng gọi lại, khoảng chờ đáp ứng, xử lý đến muộn và quyền duyệt quay lại phải được cấu hình, có hiệu lực rõ ràng. Bài không đặt ra một ngưỡng chung cho các cơ sở y tế.

## 8. Bàn giao không được làm biến mất trách nhiệm

### 8.1. Chuyển cùng công việc và tạo công việc tiếp theo

**Chuyển điểm trong cùng công việc:** `ORD-Q11` từ `POINT-A1` sang `POINT-A2` do điểm A1 tạm dừng. Mục chờ có thể giữ cùng định danh, thêm một đoạn tuyến và một lần chuyển. Không sinh thêm lần thực hiện, không thu thêm tiền và không tăng số công việc hoàn tất.

**Sang bước nghiệp vụ khác:** từ phòng khám sang quầy thu ngân, rồi sang điểm dịch vụ. Đây là các công việc khác nhau, cần các mục chờ liên kết đúng công việc nguồn. Không kéo cùng một mục qua ba màn hình rồi mất dấu phòng đã hoàn tất gì và thu ngân đang xử lý giao dịch nào.

### 8.2. Hợp đồng bàn giao tối thiểu

Bên gửi đề nghị bàn giao với mã công việc, lý do, điều kiện đã xác nhận, mục đích chuyển, nơi nhận và thời hạn phản hồi. Bên nhận kiểm tra tuyến/năng lực, sau đó chấp nhận hoặc từ chối kèm lý do. Chỉ công bố nơi mới cho người đang chờ khi việc chuyển đã thành công theo chính sách.

Các bất biến cần giữ:

- Một công việc ở cùng bước không có hai chủ sở hữu phục vụ đồng thời.
- Khi đang chờ chấp nhận, nơi gửi còn theo dõi; không xóa mục khỏi mọi bảng làm việc.
- Nếu bên nhận từ chối hoặc mất kết nối, bên gửi có công việc cần giải quyết, không xem chuyển là thành công.
- Mốc đủ điều kiện chờ và lý do chuyển được giữ theo chính sách, không đưa mọi mục chuyển về cuối hàng tùy tiện.
- Điểm đóng nhận việc không được phát lời gọi mới. Các mục đã được gọi hoặc đang phục vụ phải có phương án được xác nhận riêng.
- Chuyển vật lý thành công không cấp thêm quyền truy cập hồ sơ cho toàn bộ nhân viên tại nơi nhận.

## 9. Sản phẩm mẫu: một lượt, ba loại hàng đợi

### 9.1. Dữ liệu và giả định

Cơ sở mô phỏng `HC-Q` có các điểm trong ma trận ở mục 4. Ngày học tập được ký hiệu `D1`, mọi thời điểm cùng múi giờ của cơ sở. `PAT-Q01` có lịch `APT-Q01` lúc 08:00, được tiếp nhận vào `ENC-Q01`. Một lịch trùng `APT-Q02` được phát hiện trước khi tạo công việc phòng; nhân viên được phân quyền xác nhận lịch trùng và hủy `APT-Q02` với liên kết tới lịch giữ lại. Không xóa lịch sử và không tạo thêm lượt chỉ để giải quyết sự trùng này.

Sau phần việc tại phòng, lượt có hai chỉ định mô phỏng. Bài chỉ dùng mã để theo dõi vận hành, không mô tả mục đích hoặc cách thực hiện chuyên môn.

| Chỉ định | Dịch vụ giả lập | Giá trị sau điều chỉnh giả định | Người bệnh chịu | Bên bảo hiểm giả lập chịu |
|---|---|---:|---:|---:|
| `ORD-Q11` | `SVC-A` | 300.000 đồng | 120.000 đồng | 180.000 đồng |
| `ORD-Q12` | `SVC-B` | 200.000 đồng | 80.000 đồng | 120.000 đồng |
| Tổng | | 500.000 đồng | 200.000 đồng | 300.000 đồng |

Các phần trách nhiệm trên đã được bộ phận có thẩm quyền trong tình huống giả lập xác nhận. Không dùng các tỷ lệ này làm quy định bảo hiểm thực tế. Cơ sở giả lập cho phép vào hàng đợi thực hiện sau khi có xác nhận phần người bệnh cần nộp đã được xử lý và phần bảo hiểm đã được xác nhận trách nhiệm; không đòi bảo hiểm phải chuyển tiền trước mới được tạo mục chờ.

### 9.2. Dòng sự kiện

| Thời điểm D1 | Sự kiện | Thay đổi hàng đợi | Chứng cứ cần lưu |
|---|---|---|---|
| 07:55 | Xác nhận đến, định danh và tiếp nhận `ENC-Q01` | Tạo `QE-ROOM-01` tại `Q-ROOM-A`, đủ điều kiện chờ | Tham chiếu người, lượt và lịch giữ lại |
| 08:02 | `ROOM-A` nhận mục và phát mã `A-017` | `WAITING` → `CALLED` | Điểm nhận, lần gọi, phiên bản mục |
| 08:03 | Xác nhận đúng người và công việc tại phòng | `CALLED` → `SERVING` | Thời điểm bắt đầu, người nhận trách nhiệm |
| 08:15 | Phòng hoàn tất bước phụ trách; hai chỉ định hợp lệ được ghi nhận | `QE-ROOM-01` hoàn tất; tạo `QE-PAY-01` cho yêu cầu thu `FIN-Q01` | Liên kết lượt, yêu cầu thu và hai dòng phí |
| 08:18–08:21 | `CASH-01` nhận và hoàn tất giao dịch; thu 200.000 đồng phần người bệnh | `QE-PAY-01` hoàn tất sau khi có chứng từ hợp lệ | Chứng từ thu và phiên bản phân bổ trách nhiệm |
| 08:21 | Nguồn có thẩm quyền xác nhận điều kiện tiếp nhận dịch vụ | Tạo `QE-SVA-01` cho `ORD-Q11`, `QE-SVB-01` cho `ORD-Q12` | Mỗi mục có công việc nguồn riêng; chưa phát lời gọi |
| 08:22 | Điều phối xác nhận người đang đi đến khu A | `QE-SVA-01` sẵn sàng; `QE-SVB-01` giữ do xung đột hiện diện | Lý do giữ, chủ sở hữu và mốc kiểm tra lại |
| 08:23 | `POINT-A1` tạm dừng trước khi nhận mục | Đề nghị chuyển `QE-SVA-01` sang `POINT-A2` | Lý do, khả năng nhận và mốc chờ cũ 08:21 |
| 08:24 | A2 chấp nhận; nhận mục và gọi | Mục ở A2 chuyển `CALLED`; A1 không còn quyền gọi mục này | Xác nhận chuyển và lần gọi hợp lệ |
| 08:25–08:35 | A2 xác minh, bắt đầu và hoàn tất bước tại điểm | `QE-SVA-01` → `SERVING` → `COMPLETED` | Thời điểm bắt đầu/kết thúc; không tự kết luận kết quả đã phát hành |
| 08:36 | Người có thẩm quyền xác nhận hủy `ORD-Q12` trước khi thực hiện | `QE-SVB-01` từ `ON_HOLD` sang `CANCELLED` | Quyết định hủy, phiên bản chỉ định, lý do |
| 08:37 | Tài chính xác nhận điều chỉnh cho dòng `ORD-Q12` | Tạo `QE-REFUND-01`, không phục hồi mục chờ dịch vụ | Yêu cầu hoàn 80.000 đồng và điều chỉnh trách nhiệm bảo hiểm 120.000 đồng |
| 08:42 | Có duyệt hoàn hợp lệ; `CASH-02` chi và đối chiếu xong | `QE-REFUND-01` hoàn tất | Chứng từ hoàn, người duyệt và người thực hiện theo phân quyền |

Giờ 08:21 của `QE-SVB-01` là mốc tạo ban đầu; mục bị giữ trước khi được gọi và không có lần phục vụ nào. Với chỉ định B đã hủy, không có lý do khôi phục mục này sau khi A hoàn tất.

Việc tạo hai mục dịch vụ không có nghĩa được gọi người đó đồng thời ở hai nơi. Trong mô hình giả lập, điều phối theo dõi hiện diện và chỉ mở mục phù hợp tiếp theo; mục khác được giữ với lý do rõ ràng. Với hai điểm bấm gọi đồng thời ở hai hàng đợi, kiểm tra hiện diện/chấp nhận công việc phải có cơ chế phân xử dùng chung, không chỉ dựa vào ghi chú trên từng màn hình. Một số công việc hành chính có thể không cần người hiện diện; phải cấu hình riêng thay vì cấm mọi công việc song song theo mã người.

### 9.3. Đối chiếu cuối tình huống

Sau khi hủy `ORD-Q12` và thực hiện hoàn:

```text
Giá trị dịch vụ còn hiệu lực = 500.000 - 200.000 = 300.000 đồng
Người bệnh chịu còn lại      = 200.000 -  80.000 = 120.000 đồng
Bảo hiểm giả lập chịu        = 300.000 - 120.000 = 180.000 đồng
Tiền thu ròng từ người bệnh     = 200.000 -  80.000 = 120.000 đồng
Tiền bảo hiểm đã nhận        = 0 đồng trong tình huống này
Khoản bảo hiểm còn phải thu  = 180.000 đồng
```

Kiểm tra cân đối: 300.000 = 120.000 + 180.000 đồng. Không ghi “đã thu 300.000 đồng” chỉ vì đã xác nhận trách nhiệm bảo hiểm. `QE-REFUND-01` hoàn tất chứng minh công việc hoàn đã có kết quả, nhưng chứng từ hoàn vẫn là bằng chứng tài chính gốc.

Kết quả hàng đợi: một mục phòng, một mục thu và một mục thực hiện A đã hoàn tất; mục thực hiện B bị hủy trước phục vụ; một mục hoàn tiền đã hoàn tất. Chuyển từ A1 sang A2 không được tính thêm một mục thực hiện hoàn tất. Lịch trùng bị hủy không được tính là thêm một người đã được phục vụ.

### 9.4. Các quyết định BA cần chốt từ tình huống

- Dịch vụ nào yêu cầu xác nhận tài chính nào trước khi sẵn sàng? Bộ phận nào chịu trách nhiệm khi chưa xác nhận?
- Khi có nhiều chỉ định, việc hiện diện tại một điểm được xác nhận bằng thao tác nào và ai có thể thay đổi?
- Chuyển điểm giữ mốc chờ nào? Bảng gọi và phiếu hướng dẫn được cập nhật khi nào?
- Khi dịch vụ đã thu tiền bị hủy, ai chặn gọi tiếp và ai theo dõi khoản hoàn chưa xong?
- Bộ đếm phục vụ tính theo người, lượt, chỉ định hay mục chờ? Mỗi báo cáo phải ghi rõ đơn vị đếm.

### 9.5. Vì sao bộ quy tắc mẫu chọn thiết kế này?

| Điểm thiết kế | Quyết định trong sản phẩm mẫu | Lý do và dấu hiệu nghiệm thu |
|---|---|---|
| Tách công việc và dấu vết nguồn | `QE-ROOM-01`, `QE-PAY-01`, hai mục dịch vụ và `QE-REFUND-01` có định danh riêng, cùng liên kết tới lượt và đúng công việc nguồn | Một lượt có nhiều bước với điều kiện kết thúc khác nhau. Truy được từ khoản hoàn về `ORD-Q12` và chứng từ thu, không cần suy từ mã người hoặc số gọi |
| Năng lực và quyền nhận được kiểm tra cùng lúc | `CASH-02` dùng chung một vị trí cho thu và hoàn; hai quầy không cùng nhận một mục | Danh sách tách theo màn hình không làm tăng năng lực thực. Khi một giao dịch hoàn đang chiếm quầy, yêu cầu nhận mục thu khác bị từ chối rõ ràng |
| Giữ mốc chờ khi sự cố thuộc cơ sở | Chuyển A1 sang A2 có xác nhận, giữ mốc 08:21 và một công việc `ORD-Q11` | Không làm người chờ thiệt thứ tự hoặc báo cáo đẹp giả. Báo cáo chỉ có một công việc dịch vụ A hoàn tất và 10 phút phục vụ tại điểm |
| Tách xác nhận trách nhiệm và dòng tiền | Hủy B giảm giá trị dịch vụ 200.000 đồng, giảm trách nhiệm bảo hiểm 120.000 đồng và hoàn riêng 80.000 đồng đã thu từ người bệnh | Bảo hiểm chưa trả tiền nên không có khoản chi hoàn 120.000 đồng cho bên bảo hiểm. Số phải thu 180.000 đồng không được ghi là tiền đã nhận |
| Giảm dữ liệu công khai | Bảng/loa chỉ nhận mã gọi và điểm đến sau nhận mục thành công | Người đang chờ biết đi đâu mà không cần thấy chỉ định, số tiền hoặc kết quả của người khác; tại điểm vẫn xác minh riêng theo quyền |

### 9.6. Bộ tiêu chí nghiệm thu cho sản phẩm mẫu

Các dòng sau là đầu ra đặc tả có thể dùng để nghiệm thu cùng dòng sự kiện ở mục 9.2; các nhánh bất thường chạy như những lượt kiểm thử riêng, không cộng dồn vào kết quả tài chính chuẩn ở mục 9.3.

| Mã | Given (Cho trước) | When (Khi) | Then (Thì) |
|---|---|---|---|
| `Q-AC-01` | Hai lịch `APT-Q01`, `APT-Q02` được xác nhận trùng; chưa tạo công việc phòng từ lịch dư | Vai trò có quyền hủy lịch dư với lý do và liên kết lịch giữ lại | Chỉ một lượt tiếp nhận và một mục phòng cho công việc đó; truy lại được lịch dư, người hủy và lý do |
| `Q-AC-02` | `FIN-Q01` gồm hai dòng có tổng trách nhiệm người bệnh 200.000 đồng, bảo hiểm 300.000 đồng; bảo hiểm chưa chuyển tiền | Thu ngân ghi nhận đủ 200.000 đồng và nguồn có thẩm quyền xác nhận điều kiện hành chính | Mục thu hoàn tất theo chứng từ; tạo hai mục dịch vụ theo từng chỉ định, nhưng không gọi đồng thời khi xung đột hiện diện |
| `Q-AC-03` | `QE-SVA-01` đủ điều kiện từ 08:21; A1 tạm dừng, A2 còn năng lực | A2 chấp nhận bàn giao rồi nhận/gọi lúc 08:24 | Một mục, một chủ sở hữu phục vụ, một lời gọi tại A2; giữ mốc 08:21, ghi lịch sử chuyển, A1 không còn quyền gọi |
| `Q-AC-04` | Nhánh ngoại lệ: A2 vừa ngừng ca trước khi chấp nhận bàn giao | A2 từ chối đề nghị chuyển | Bên gửi/điều phối vẫn thấy việc chưa có nơi phục vụ, ghi lý do và tìm điểm phù hợp; không gọi người đến A2, không xóa mục hoặc đặt lại mốc chờ |
| `Q-AC-05` | `ORD-Q12` chưa bắt đầu, đã thu 80.000 đồng phần người bệnh; phần bảo hiểm 120.000 đồng chưa nhận | Hủy có hiệu lực, tài chính duyệt điều chỉnh và hoàn đúng phần đã thu | Mục B bị hủy, không gọi/bắt đầu; mục hoàn có chứng từ chi 80.000 đồng; còn 120.000 đồng người bệnh chịu và 180.000 đồng bảo hiểm phải trả cho A |
| `Q-AC-06` | Nhánh năng lực: `CASH-02` đang xử lý một mục `Q-REFUND`, có một vị trí dùng chung | Màn hình `Q-PAY` yêu cầu nhận một mục thu khác tại quầy đó | Không nhận thêm công việc song song tại `CASH-02`; mục thu vẫn chờ và có thể được quầy phù hợp khác nhận, không phát lời gọi sai |

## 10. Các nhánh thay đổi phải kiểm thử

### 10.1. Hai quầy cùng bấm “Gọi tiếp”

Giả sử `CASH-01` và `CASH-02` cùng nhìn thấy `QE-PAY-01` là đầu hàng. Chỉ một điểm được nhận thành công với phiên bản mục hiện hành và vị trí còn trống. Điểm thua thao tác không phát âm thanh cho mục này, nhận thông báo mục đã được nhận và lấy lại danh sách. Việc giao diện ẩn nút sau khi bấm không đủ, vì hai máy có thể gửi yêu cầu gần như đồng thời.

BA đặc tả kết quả mong muốn và thông báo cho người thao tác, không cần khóa cứng một giải pháp cơ sở dữ liệu. Yêu cầu lặp lại sau mất mạng phải trả về kết quả của lần nhận đã thành công nếu cùng mã yêu cầu, không gọi thêm người chỉ vì ứng dụng chưa nhận được phản hồi.

### 10.2. Hủy dịch vụ đúng lúc điểm đang gọi

Kiểm tra trạng thái chỉ định không chỉ lúc tạo hàng đợi. Khi nhận/gọi và khi bắt đầu bước thực hiện, cần xác nhận trạng thái liên quan còn hợp lệ theo thiết kế tích hợp.

- Hủy đã xác nhận trước khi bắt đầu: thu hồi lời gọi nếu có, chặn bắt đầu, ghi trạng thái mục và mở xử lý tài chính nếu cần.
- Điểm đã bắt đầu trước khi nhận yêu cầu hủy: không tự áp quy tắc hoàn toàn bộ như ca chưa phục vụ. Chuyển hồ sơ cho đơn vị có thẩm quyền xác định phần việc/chi phí, giữ chứng cứ thứ tự sự kiện.
- Không biết thao tác nào có hiệu lực trước do mất kết nối: đánh dấu chờ đối soát và chỉ rõ người xử lý. Không tự xóa một sự kiện để báo cáo trông nhất quán.

Hai luồng hủy và nhận/bắt đầu phải có thứ tự hiệu lực có thể đối chiếu. Nhãn trạng thái đã cũ trên màn hình không được xem là cho phép bắt đầu.

### 10.3. Phát hiện hai hồ sơ của cùng một người

Giả sử có `PAT-Q01` và `PAT-Q99`. Nhân viên hàng đợi thấy dấu hiệu trùng chỉ được gửi yêu cầu kiểm tra hoặc giữ công việc đang có nguy cơ nhầm định danh theo quyền; không tự hợp nhất.

Sau khi người có thẩm quyền duyệt gộp hồ sơ:

1. Giữ mã nguồn, quan hệ tới hồ sơ giữ lại, lý do và người duyệt để truy vết.
2. Làm mới tham chiếu của mục chờ theo quy tắc đã duyệt, không sửa tên người để che đi việc gộp.
3. Đối soát lịch, lượt và công việc nguồn. Hai hồ sơ trùng không chứng minh hai chỉ định là trùng.
4. Nếu hai mục thực sự cùng một công việc, xử lý mục dư có ghi lý do và liên kết mục được giữ. Giữ các sự kiện gọi và chứng từ liên quan.
5. Không tự chuyển khoản thu hoặc phần bảo hiểm sang công việc khác chỉ vì đổi định danh người.

Khi không đủ căn cứ, mục cần người xử lý và đường liên hệ nội bộ phù hợp, không được biến mất khỏi danh sách theo dõi.

### 10.4. Kết quả được điều chỉnh sau khi mục chờ đã hoàn tất

Giả sử `RES-Q11/v1` đã được phát hành theo quyền và sau đó có bản `RES-Q11/v2` được phê duyệt điều chỉnh. Lưu quan hệ phiên bản, lý do, người thực hiện/xác nhận và thông tin bản nào được phép sử dụng hiện tại. Không xóa bản cũ để làm mất dấu lần phát hành trước.

`QE-SVA-01` vẫn thể hiện phần việc tại điểm đã hoàn tất lúc 08:35. Nếu cần một công việc hành chính mới để thông báo hoặc phát lại bản được phép, tạo công việc phù hợp có liên kết tới phiên bản kết quả; không tự tạo lại lượt thực hiện dịch vụ, tự gọi người vào điểm hoặc tự thu thêm tiền. Quyền xem bản cũ/bản mới và phạm vi thông báo theo quy trình của cơ sở, không công bố nội dung điều chỉnh trên bảng gọi.

### 10.5. Điểm phục vụ dừng hoặc hệ thống gián đoạn

Tách ba trạng thái của điểm: còn phục vụ, ngừng nhận mới và ngừng hoàn toàn. Một điểm ngừng nhận mới vẫn có thể hoàn tất công việc đang xử lý nếu người phụ trách xác nhận được phép. Điều phối phải nhìn thấy mục chờ chưa có nơi nhận và mục đang phục vụ chưa xong.

Nếu có phương án phiếu ngoại tuyến được phê duyệt, mã phiếu cần phạm vi tránh trùng, thời gian thao tác gốc và người ghi nhận. Khi nhập lại, đối soát với các mục trực tuyến đã tồn tại; không tạo lại toàn bộ chỉ vì chưa thấy trên màn hình cục bộ. Những giao dịch hoặc sự kiện xung đột được đưa vào danh sách cần xác minh. Không tự đánh dấu mọi mục là hoàn tất sau khi mở lại ca.

## 11. Quyền truy cập và riêng tư theo từng bề mặt

| Vai trò/bề mặt | Thông tin cần để làm việc | Hành động được phép trong mô hình giả lập | Giới hạn |
|---|---|---|---|
| Màn hình và loa công khai | Mã gọi công khai, điểm đến, hướng dẫn chung | Phát lời gọi đã được điểm nhận thành công | Không hiển thị họ tên đầy đủ, mã hồ sơ, ngày sinh, dịch vụ nhạy cảm, kết quả hoặc số tiền |
| Tiếp nhận/điều phối | Định danh cần thiết, lượt, tuyến, lý do giữ trong phạm vi quyền | Xác nhận hiện diện, xử lý tuyến và bàn giao được giao | Không sửa chỉ định hoặc nội dung kết quả; không tự duyệt gộp hồ sơ |
| Thu ngân | Định danh tối thiểu để đối soát, yêu cầu tài chính, dòng phí và trách nhiệm từng bên | Thu/đối chiếu; thực hiện hoàn khi có duyệt theo vai trò | Không mở rộng sang nội dung kết quả; không tự đổi bên chịu phí |
| Nhân viên điểm dịch vụ | Định danh cần thiết, chỉ định liên quan, trạng thái sẵn sàng, phần công việc được phân | Nhận, bắt đầu và hoàn tất bước được giao | Không xem toàn bộ hồ sơ chỉ vì cùng cơ sở; không tự hợp thức hóa chỉ định đã hủy |
| Người quản lý hàng đợi | Cấu hình năng lực, số liệu và tình trạng tắc nghẽn trong phạm vi quản lý | Đóng nhận mới, điều phối và phê duyệt ngoại lệ được phân công | Quyền điều phối không tự bao gồm quyền xem kết quả hoặc phê duyệt hoàn |
| Người bệnh trên kênh cá nhân đã xác thực | Mục của mình, nơi đến và hướng dẫn được phép | Theo dõi hoặc yêu cầu hỗ trợ trong phạm vi tài khoản | Không truy vấn mục người khác bằng cách đoán mã gọi |

Mã gọi giúp người đang chờ biết khi nào đến điểm. Tại điểm, nhân viên vẫn xác minh đúng người và công việc bằng quy trình định danh được cơ sở phê duyệt. Không dùng riêng tiếng gọi “A-017” làm bằng chứng đủ để thực hiện công việc nhạy cảm hoặc chi hoàn tiền.

Dữ liệu nhật ký gồm ai làm gì, với mục nào, ở đâu, khi nào, trạng thái trước/sau và lý do. Giảm nội dung hồ sơ trong log; không ghi kết quả đầy đủ vào ghi chú lý do gọi lại. Quyền xem nhật ký, thời gian giữ dữ liệu và xử lý bản in phải được thống nhất theo chính sách bảo vệ dữ liệu áp dụng, không tự đặt số năm lưu giữ trong đặc tả hàng đợi.

## 12. Yêu cầu kiểm chứng được cho BA

| Mã | Yêu cầu nghiệp vụ | Ví dụ kiểm chứng |
|---|---|---|
| `Q-BR-01` | Chỉ tạo một mục hoạt động cho cùng công việc/bước/lần phục vụ hợp lệ | Gửi lặp cùng yêu cầu cho `ORD-Q11` vẫn có một `queueEntryId` |
| `Q-BR-02` | Điểm chỉ nhận công việc đúng năng lực và ca hoạt động | `POINT-A1` không nhận `SVC-B` dù danh sách của mình rỗng |
| `Q-BR-03` | Một mục chỉ có một điểm nhận tại một thời điểm | Hai quầy thao tác đồng thời, chỉ một lần nhận thành công và một lời gọi hợp lệ |
| `Q-BR-04` | Mục bị giữ không tham gia tập được chọn gọi | `QE-SVB-01` không xuất hiện trong kết quả “Gọi tiếp” khi đang giữ vì hiện diện |
| `Q-BR-05` | Bàn giao có xác nhận, không mất trách nhiệm | Bên nhận từ chối thì nơi gửi vẫn thấy việc cần giải quyết và không phát nơi đến sai |
| `Q-BR-06` | Hủy trước phục vụ chặn gọi/bắt đầu và có xử lý tài chính riêng | `ORD-Q12` bị hủy, không bắt đầu tại B; khoản hoàn 80.000 đồng có chủ sở hữu |
| `Q-BR-07` | Hoàn tất mục chờ không tự hoàn tất kết quả hoặc lượt khám | Sau 08:35, kết quả có thể còn chờ xác nhận mà mục tại điểm đã xong |
| `Q-BR-08` | Bảng công khai chỉ dùng dữ liệu được phép | Không xuất họ tên, mã hồ sơ, phí hoặc nội dung kết quả trong giao diện và âm thanh |
| `Q-BR-09` | Chuyển điểm không làm sai mốc chờ hoặc số công việc | Chuyển A1→A2 giữ 08:21 theo chính sách và chỉ một lần hoàn tất dịch vụ A |
| `Q-BR-10` | Thay đổi hồ sơ/kết quả giữ liên kết lịch sử | Sau gộp hồ sơ có duyệt hoặc sau `v2`, truy ra được định danh/phiên bản nguồn mà không tạo phục vụ giả |

Một kịch bản nghiệm thu chi tiết cho `Q-BR-03`:

```text
Cho trước:
- QE-PAY-01 đang WAITING, phiên bản 5, chưa có điểm nhận.
- CASH-01 và CASH-02 đều đang hoạt động, đủ năng lực và có vị trí trống.
Khi:
- Hai điểm đồng thời yêu cầu nhận cùng mục dựa trên phiên bản 5.
Thì:
- Chỉ một yêu cầu được chấp nhận.
- Mục chuyển CALLED và gắn với điểm thắng, có phiên bản mới.
- Chỉ yêu cầu thắng tạo sự kiện lời gọi để phát công khai.
- Điểm còn lại nhận kết quả xung đột rõ ràng và tải danh sách hiện hành.
- Gửi lại yêu cầu thắng do mất phản hồi không tạo lần nhận hoặc lời gọi mới.
- Có thể gọi lại bằng một thao tác riêng hợp lệ, tạo sự kiện lần gọi mới.
```

Đặc tả cần phân biệt “yêu cầu đã được hệ thống nhận” với “mục đã được điểm phục vụ nhận”. Nếu giao diện chỉ báo đang gửi, không nên cho nhân viên tin rằng mình đã có quyền gọi.

## 13. Đo hàng đợi mà không làm sai ý nghĩa số liệu

Các mốc phải được định nghĩa trước khi lập báo cáo:

- **Thời gian từ đến đến bắt đầu:** từ xác nhận đến đến lần bắt đầu tại phạm vi đang báo cáo; có thể gồm thời gian giữ trước khi đủ điều kiện.
- **Thời gian chờ đủ điều kiện:** tổng các đoạn mục ở trạng thái chờ đã đủ điều kiện theo quy ước; cần nói rõ có tính đoạn `CALLED` chưa bắt đầu và thời gian chuyển hay không.
- **Thời gian phục vụ tại điểm:** từ bắt đầu đến hoàn tất bước tại điểm; tách thời gian tạm dừng nếu mô hình có theo dõi.
- **Số công việc hoàn tất:** đếm công việc hợp lệ, không đếm số lần gọi, số đoạn chuyển hoặc số phiếu in lại.
- **Tỷ lệ không đáp ứng lời gọi:** nêu mẫu số là các mục đã được gọi trong phạm vi nào; không suy ra tỷ lệ bỏ cả lượt khám.
- **Tồn đang giữ:** phân theo lý do và đơn vị chịu trách nhiệm, tránh che công việc tắc nghẽn bằng cách loại toàn bộ `ON_HOLD` khỏi báo cáo.
- **Sử dụng năng lực:** thời gian vị trí bận chia thời gian vị trí thực mở theo định nghĩa; không lấy số quầy khai báo cố định làm mẫu số khi có quầy nghỉ ca.

Với `QE-SVA-01`, từ mốc sẵn sàng 08:21 đến bắt đầu 08:25 là 4 phút theo quy ước bao gồm cả đoạn chuyển và chờ sau gọi trong ví dụ. Nếu một báo cáo chỉ đo thời gian ở trạng thái `WAITING`, phải tính theo các đoạn sự kiện, không mặc nhiên cũng ghi 4 phút. Từ 08:25 đến 08:35 là 10 phút phục vụ tại điểm. Lần chuyển A1→A2 không được đặt lại giờ đầu tiên thành 08:24 rồi báo đã giảm thời gian chờ.

Không hứa thời điểm phục vụ chính xác chỉ từ số thứ tự. Nếu hiển thị dự kiến, cần nêu thời điểm cập nhật, giả định năng lực và khả năng thay đổi do đóng điểm, thời lượng công việc khác nhau hoặc quy tắc ưu tiên hành chính. Dữ liệu ít hoặc năng lực biến động phải được thể hiện thay vì tạo con số có vẻ chắc chắn.

## Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả vận hành | Hướng chỉnh yêu cầu |
|---|---|---|
| Một mã người tương ứng duy nhất một dòng chờ | Chặn nhầm hai công việc hợp lệ hoặc ghi đè lịch sử | Định danh mục theo công việc và bước, dùng mã người làm tham chiếu |
| Một hàng đợi đồng nghĩa một căn phòng | Không phản ánh quầy dùng chung hoặc điểm nhận nhiều nhóm việc | Tách hàng đợi logic, điểm, vị trí và năng lực trong ca |
| Đã thu tiền tức là đã phục vụ | Báo hoàn tất sai, không xử lý được dịch vụ hủy | Tách nguồn tài chính, trạng thái chỉ định và trạng thái mục chờ |
| Gọi tiếp là lấy dòng đầu trên màn hình cũ | Hai quầy cùng gọi một mục | Kiểm tra/nhận mục trên trạng thái hiện hành trước phát lời gọi |
| Chuyển là xóa mục ở nơi gửi | Mất công việc khi nơi nhận chưa chấp nhận | Bàn giao có trạng thái, chủ sở hữu và đường xử lý thất bại |
| Gọi lại tạo mục mới | Phình số lượt và sai thời gian chờ | Lưu lần gọi như sự kiện của cùng mục |
| Hủy mục chờ tự động hoàn tiền | Chi hoàn khi chưa có căn cứ/duyệt hoặc hoàn sai phần bảo hiểm | Tạo quy trình tài chính riêng, liên kết chứng từ và trách nhiệm từng bên |
| Ưu tiên hành chính suy ra từ chẩn đoán | Mở rộng truy cập và trộn lẫn phân loại chuyên môn | Chỉ dùng thông tin/lớp hành chính được cho phép; giữ quy trình chuyên môn ngoài phạm vi |
| Bảng gọi hiện tên, dịch vụ và phí để dễ tìm | Lộ thông tin tại khu vực công cộng | Dùng mã gọi, điểm đến và xác minh riêng tại điểm |
| Kết quả điều chỉnh làm mở lại mục thực hiện | Gọi lại hoặc thu phí không có yêu cầu hợp lệ | Quản lý phiên bản kết quả và công việc hành chính liên quan riêng |

## Bài thực hành

Sáu bài dưới đây là các bộ dữ kiện giả lập **độc lập**, theo mức từ mô hình cơ bản đến ngoại lệ và đối chiếu tổng hợp. Mỗi bài đủ dữ kiện để tự giải; không cộng sự kiện hoặc số tiền giữa các bài. Không nhập hồ sơ thật, không triển khai phân loại lâm sàng hoặc suy rộng thành chính sách bảo hiểm thực tế.

1. **Đối tượng và công việc.** `PAT-E01` có lịch `APT-E01`, đã đến và có lượt `ENC-E01`. Phòng hoàn tất bước tiếp nhận, phát sinh hai yêu cầu `ORD-EA`, `ORD-EB` và một yêu cầu thu `FIN-E01` gồm hai dòng tương ứng; sau thực hiện A mới có `RES-EA/v1`. Một người bấm in lại phiếu thu hai lần. **Đầu ra:** bảng liên kết bảy loại đối tượng ở mục 2; nêu công việc nguồn cho mục phòng, mục thu, hai mục dịch vụ; chỉ rõ thao tác nào không tạo mục chờ mới và vì sao kết quả không phải mục chờ.
2. **Hai bề mặt hiển thị.** Mục thu giả lập `QE-D01` có mã gọi `T-021`, điểm nhận `CASH-01`, lượt `ENC-D01`, hai dòng người bệnh chịu 60.000 và 40.000 đồng; có định danh nội bộ và thông tin xác minh chỉ dùng tại quầy. Vai trò thu ngân chỉ có quyền thu/đối chiếu, không có quyền tự duyệt hoàn hoặc xem kết quả. **Đầu ra:** hai khung màn hình dạng bảng cho bảng công khai và thu ngân; liệt kê ít nhất ba trường không được ra bảng công khai và hai thao tác phải bị chặn ở quầy. Nêu điều kiện bổ sung nếu phát sinh chi hoàn.
3. **Chọn gọi dùng chung.** `Q-ADM-E` có sáu mục `ASSISTED` (`A1` đến `A6`) và sáu mục `STANDARD` (`S1` đến `S6`), đều đủ điều kiện, thứ tự đủ điều kiện tăng theo số trong mỗi lớp. Hai điểm nhận cùng hàng đợi, mỗi điểm một vị trí; các lần phục vụ trước đều hoàn tất trước lượt chọn kế tiếp. Áp dụng `ADM-Q1`, bộ đếm ban đầu 0; trong bài này chọn `ASSISTED` khi bộ đếm nhỏ hơn 2, chọn `STANDARD` khi bằng 2 và đặt lại 0 sau lần chọn `STANDARD`. **Đầu ra:** sáu lần nhận thành công theo thứ tự, bộ đếm sau mỗi lần và một tiêu chí nghiệm thu cho hai yêu cầu nhận đồng thời. Chỉ đếm lần nhận thành công, không đếm lần bấm hoặc lần gửi lại cùng yêu cầu.
4. **Bàn giao bị từ chối.** Trong một lượt kiểm thử riêng của `HC-Q`, `QE-SVA-01` đủ điều kiện từ 08:21; 08:23 A1 ngừng nhận mới trước khi nhận mục, điều phối đề nghị sang A2; 08:24 A2 từ chối vì vừa ngừng ca. Không có điểm thay thế đang mở. **Đầu ra:** bảng trạng thái trước đề nghị, khi chờ phản hồi và sau từ chối; mỗi dòng có chủ sở hữu, điểm được phép gọi và thông tin cho người đang chờ. Nêu mốc chờ được giữ và điều kiện để mở lại quyền gọi, không tự đặt một điểm thứ ba có năng lực.
5. **Hủy và bắt đầu cạnh tranh.** `ORD-C01` đang hiệu lực, mục `QE-C01` đã được gọi tại `POINT-C1`, chưa có xác nhận bắt đầu; đã thu 80.000 đồng phần người bệnh, bảo hiểm chịu 120.000 đồng nhưng chưa chuyển tiền. Hai sự kiện hủy và bắt đầu đến gần nhau. **Đầu ra:** ba ca Given–When–Then cho hủy có hiệu lực trước, bắt đầu có hiệu lực trước và chưa xác định thứ tự do gián đoạn. Mỗi ca ghi xử lý mục, bằng chứng cần giữ, chủ thể xử lý tiếp và việc nào không được tự làm về hoàn tiền.
6. **Đối chiếu sau hủy đã hoàn.** Bộ dữ liệu riêng có A giá trị 300.000 đồng (người bệnh 120.000, bảo hiểm 180.000), B giá trị 200.000 đồng (người bệnh 80.000, bảo hiểm 120.000). Đã thu đủ 200.000 đồng từ người bệnh, chưa nhận đồng nào từ bảo hiểm. A hoàn tất bước tại điểm; B hủy hợp lệ trước bắt đầu, được duyệt hoàn và đã chi đủ 80.000 đồng cho người bệnh. Mục phòng, thu và hoàn đều hoàn tất. **Đầu ra:** bảng giá trị còn hiệu lực, trách nhiệm từng bên, tiền thu ròng và còn phải thu; phép cân đối; số mục hoàn tất theo từng loại và số mục dịch vụ hủy. Giải thích vì sao không chi hoàn 120.000 đồng cho bảo hiểm và không gọi lại B.

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>

1. **Bảng liên kết đối tượng:**

   | Loại | Mã/quan hệ tham chiếu trong bài |
   |---|---|
   | Hồ sơ người | `PAT-E01`, là đích tham chiếu định danh của lịch, lượt và công việc |
   | Lịch | `APT-E01` tham chiếu người, liên kết lượt thực tế; không thay thế lượt |
   | Lượt | `ENC-E01` tham chiếu người/lịch và làm ngữ cảnh các công việc |
   | Chỉ định/yêu cầu dịch vụ | `ORD-EA`, `ORD-EB` tham chiếu đúng người/lượt, có hai công việc độc lập |
   | Yêu cầu tài chính | `FIN-E01` tham chiếu lượt, gồm hai dòng liên kết từng yêu cầu dịch vụ |
   | Kết quả | `RES-EA/v1` liên kết tới A và người/lượt, có vòng đời xác nhận riêng |
   | Mục chờ | Mục phòng tham chiếu công việc tiếp nhận trong `ENC-E01`; mục thu tham chiếu `FIN-E01`; hai mục dịch vụ lần lượt tham chiếu `ORD-EA` và `ORD-EB` |

   Các liên kết trên là tham chiếu dữ liệu; bàn giao công việc phải có sự kiện hoàn tất bước trước, tạo/tiếp nhận bước sau và đơn vị nhận trách nhiệm. Không đổi một mã mục thành bốn công việc. In lại hai lần chỉ tái sử dụng mục/phiếu cùng công việc, không sinh hai mục thu. Kết quả là đầu ra có phiên bản, không phải bằng chứng rằng vẫn có một người cần gọi tại điểm, nên không tự tạo mục chờ từ việc có kết quả.

2. **Hai màn hình mẫu:**

   | Bề mặt | Nội dung được phép trong bài | Hành động/giới hạn |
   |---|---|---|
   | Công khai | `T-021`, `CASH-01`, hướng dẫn đến quầy sau nhận mục thành công | Không truy vấn hồ sơ, không thấy `ENC-D01`, định danh nội bộ, thông tin xác minh hoặc số tiền |
   | Thu ngân đã xác thực | `QE-D01`, `ENC-D01`, định danh tối thiểu được phép, hai dòng 60.000 và 40.000 đồng, tổng 100.000 đồng, trạng thái và chứng từ thu | Thu/đối chiếu trong quyền; chặn tự duyệt hoàn và xem nội dung kết quả |

   Nếu có hoàn phải có yêu cầu và căn cứ điều chỉnh hợp lệ, duyệt theo vai trò, đối chiếu chứng từ và xác minh người nhận theo quy trình; chuyển cho điểm/người có quyền chi hoàn nếu thu ngân hiện tại không được giao quyền đó. Mã gọi xuất hiện công khai nên không chứng minh quyền nhận tiền.

3. **Chuỗi nhận:** `A1, A2, S1, A3, A4, S2`; bộ đếm sau từng lần là `1, 2, 0, 1, 2, 0`. Các lớp luôn có mục phù hợp nên sau hai lần nhận hỗ trợ phải có một lần nhận tiêu chuẩn. Khi hai điểm cùng gửi yêu cầu, hệ thống phải xác lập thứ tự nhận thành công trên cùng trạng thái mục, năng lực và bộ đếm; nếu cùng quan sát bộ đếm 1 thì hai lần nhận kế tiếp không được cùng chọn `ASSISTED`. Yêu cầu gửi lại không tăng bộ đếm hoặc phát lại lời gọi mới. Bộ đếm riêng cho từng quầy sẽ vi phạm giới hạn dùng chung.

4. **Bàn giao thất bại:**

   | Mốc | Trạng thái/đơn vị chịu trách nhiệm | Quyền gọi và thông tin cho người chờ |
   |---|---|---|
   | Trước đề nghị | `WAITING`, đơn vị sở hữu `Q-SVA`/điều phối theo dõi | A1 đã ngừng nhận nên không được gọi; người chờ nhận hướng dẫn chờ hỗ trợ |
   | Chờ A2 | `TRANSFER_PENDING`, bên gửi/điều phối vẫn chịu trách nhiệm | Chưa công bố A2 là điểm đến đã xác nhận; chưa có điểm nào được gọi mục này |
   | Sau A2 từ chối | Trả `WAITING` theo mô hình mục 6, ghi từ chối và cờ chưa có điểm đủ năng lực; bên gửi/điều phối tiếp tục xử lý | Không gọi tới A1/A2; hướng dẫn người chờ rằng điểm thay thế chưa được xác nhận, không để mục biến mất |

   Giữ mốc đủ điều kiện 08:21, ghi riêng các mốc đề nghị và từ chối. `WAITING` không đảm bảo có điểm đang mở: bộ lọc năng lực vẫn chặn nhận. Chỉ mở lại quyền gọi khi có điểm được xác nhận hoạt động, đúng loại việc, còn vị trí, mục vẫn hợp lệ và bàn giao được chấp nhận nếu cần. Không tự đặt lại mốc chờ thành 08:24 để che thời gian tắc nghẽn.

5. **Ba ca cạnh tranh:**

   | Ca | Given–When–Then và việc xử lý tiếp |
   |---|---|
   | Hủy trước | Cho trước mục `CALLED` chưa bắt đầu; khi hủy được xác nhận có hiệu lực trước, thì thu hồi lời gọi, chặn bắt đầu và hủy mục có lý do. Lưu phiên bản, thời điểm hiệu lực và yêu cầu hủy; đơn vị dịch vụ/điều phối kết thúc nhánh gọi, tài chính xử lý điều chỉnh. Chưa có duyệt/chứng từ thì không tự chi 80.000 đồng; không chi 120.000 đồng chưa nhận từ bảo hiểm |
   | Bắt đầu trước | Cho trước bắt đầu đã được chấp nhận khi nguồn còn hợp lệ; khi nhận yêu cầu hủy sau đó, thì giữ chứng cứ phần việc đã bắt đầu, không sửa thành chưa phục vụ. Đơn vị có thẩm quyền xác định phần việc và chi phí; tài chính theo quyết định hợp lệ. Không tự hứa hoàn đủ 80.000 đồng hoặc tự tính phần phí từ thời lượng |
   | Chưa rõ thứ tự | Cho trước mất kết nối khiến chưa đối chiếu được hiệu lực hai sự kiện; khi đồng bộ lại, thì gắn cờ cần đối soát, ngăn các thao tác tiếp chưa được xác nhận và giao điều phối/đơn vị nguồn cùng tài chính kiểm tra. Giữ mã yêu cầu, phiên bản, thời điểm gốc và thời điểm nhận; không xóa sự kiện, gọi/bắt đầu lại hoặc chi hoàn trước kết luận có thẩm quyền |

   Thứ tự hệ thống nhận gói tin đơn lẻ không đủ chứng minh thứ tự hiệu lực nghiệp vụ khi có ngoại tuyến; đây là lý do cần nguồn trạng thái và người chịu trách nhiệm đối soát.

6. **Đối chiếu:**

   | Chỉ tiêu | Kết quả |
   |---|---:|
   | Giá trị dịch vụ còn hiệu lực | 500.000 − 200.000 = 300.000 đồng |
   | Người bệnh chịu còn lại | 200.000 − 80.000 = 120.000 đồng |
   | Bảo hiểm chịu còn lại | 300.000 − 120.000 = 180.000 đồng |
   | Thu từ người bệnh / chi hoàn cho người bệnh / thu ròng | 200.000 / 80.000 / 120.000 đồng |
   | Tiền bảo hiểm đã nhận / còn phải thu | 0 / 180.000 đồng |
   | Người bệnh còn phải thu | 0 đồng |

   Cân đối trách nhiệm: `300.000 = 120.000 + 180.000`; cân đối nguồn đã nhận và phải thu: `300.000 = 120.000 + 0 + 180.000` đồng. Có một mục phòng, một mục thu, một mục thực hiện A và một mục hoàn hoàn tất; một mục thực hiện B hủy, không có mục thực hiện B hoàn tất. Không gọi lại B vì công việc nguồn đã hủy. Giảm trách nhiệm bảo hiểm 120.000 đồng là điều chỉnh khoản chưa thu, không phải chi hoàn tiền đã nhận; chi khoản đó sẽ tạo dòng tiền không có căn cứ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao số lần phát lời gọi không thể dùng làm số công việc hoàn tất?
2. Mục `MISSED` có đủ để kết luận cả lượt khám bị hủy không? Cần phân biệt hai phạm vi nào?
3. Một hàng đợi không còn mục `WAITING` nhưng có nhiều mục `ON_HOLD` có thực sự hết việc cần theo dõi không?
4. Nếu tăng số hàng đợi mà `CASH-02` vẫn chỉ có một vị trí hoạt động, năng lực song song của quầy có tăng không? Vì sao?
5. Vì sao `ASSISTED` phải có nguồn xác nhận hành chính và không được suy từ chẩn đoán?
6. Sau khi gộp hai hồ sơ người bệnh có duyệt, vì sao không tự hủy một trong hai chỉ định cùng tên dịch vụ?
7. Khi `RES-Q11/v2` thay bản được phép sử dụng hiện tại, vì sao `QE-SVA-01` không tự quay về `WAITING`?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. Một mục có thể được gọi nhiều lần hoặc không đáp ứng lời gọi; đó là sự kiện liên lạc, chưa phải bằng chứng xong công việc. Chỉ đếm hoàn tất theo công việc hợp lệ, trạng thái và phạm vi đã định nghĩa.
2. Không. `MISSED` thuộc một mục chờ tại điểm theo chính sách gọi; lịch hẹn và lượt có vòng đời riêng. Người đó có thể cần điều phối quay lại hoặc còn công việc khác trong lượt nên không được đóng toàn lượt chỉ từ trạng thái này.
3. Không. `ON_HOLD` là tồn cần giải quyết với lý do, chủ sở hữu và hạn kiểm tra lại. Loại toàn bộ khỏi báo cáo sẽ che tắc nghẽn dù không có ai đủ điều kiện được gọi ngay.
4. Không. Hàng đợi logic chỉ phân loại công việc; năng lực phục vụ phụ thuộc vị trí thực mở và nguồn lực dùng chung. Thu và hoàn cạnh tranh cùng một vị trí, không được cộng thành hai.
5. Để giải thích được quyền đổi lớp, thời hạn và chính sách áp dụng mà không mở rộng truy cập hồ sơ. Chẩn đoán không phải dữ liệu để hàng đợi hành chính tự suy quyền ưu tiên; yêu cầu chuyên môn phải theo quy trình có thẩm quyền ngoài bài.
6. Định danh trùng của người không chứng minh hai công việc là một. Cần đối soát lượt, yêu cầu nguồn, bước và lần phục vụ; nếu thật sự trùng thì người có quyền xử lý mục dư, giữ liên kết lịch sử và chứng từ thay vì xóa tự động.
7. Bản điều chỉnh thuộc vòng đời kết quả, còn mục tại điểm đã hoàn tất phần việc thực hiện. Nếu cần thông báo/phát lại thì tạo công việc hành chính được phép có liên kết phiên bản; mở lại mục cũ sẽ làm sai số lần phục vụ, thời gian chờ và có thể gây gọi/thu tiền không hợp lệ.

</details>

## Checklist nghiệm thu

- [ ] Mỗi mục chờ truy ra đúng người, lượt và công việc/bước/lần phục vụ nguồn; in lại hoặc gửi lặp không sinh mục mới.
- [ ] Ba loại hàng đợi có điều kiện sẵn sàng, sự kiện hoàn tất và đơn vị sở hữu riêng; không dùng trạng thái thu tiền để thay kết quả phục vụ.
- [ ] Ma trận năng lực ghi rõ ca, loại việc và số vị trí dùng chung; `CASH-02` không nhận thu và hoàn đồng thời khi chỉ có một vị trí.
- [ ] Hai điểm nhận đồng thời chỉ có một người thắng cho cùng mục; chỉ lần nhận thành công tạo lời gọi và cập nhật bộ đếm chính sách.
- [ ] `ADM-Q1` áp dụng sau lọc điều kiện, dùng bộ đếm chung; thay lớp có nguồn hành chính, người đổi và phiên bản, không suy từ nội dung chuyên môn.
- [ ] Chuyển A1 sang A2 chỉ công bố điểm mới sau xác nhận; khi từ chối vẫn có chủ sở hữu, giữ mốc 08:21 và không phát lời gọi sai.
- [ ] Mục có xung đột hiện diện hoặc nguồn đã hủy không được nhận/bắt đầu; nhánh hủy cạnh tranh có bằng chứng hiệu lực và người đối soát.
- [ ] Hủy B trước phục vụ chặn gọi, liên kết yêu cầu hoàn với chứng từ thu; chỉ chi hoàn 80.000 đồng sau duyệt trong tình huống chuẩn.
- [ ] Đối chiếu tách 120.000 đồng thu ròng từ người bệnh, 180.000 đồng bảo hiểm còn phải thu và 0 đồng bảo hiểm đã nhận; tổng giá trị còn hiệu lực là 300.000 đồng.
- [ ] Bảng/loa công khai chỉ có mã gọi, điểm đến và hướng dẫn được phép; kênh cá nhân và từng vai trò không truy cập mục ngoài phạm vi quyền.
- [ ] Gộp hồ sơ và điều chỉnh kết quả giữ mã nguồn, phiên bản, người duyệt và lịch sử; không tự xóa chỉ định, mở lại dịch vụ hoặc chuyển khoản thu.
- [ ] Báo cáo tách mục đang giữ, lần gọi, công việc hoàn tất và mục hủy; chuyển A1→A2 không tăng công việc, không đặt lại mốc chờ hoặc tự đóng kết quả/lượt.

## Ghi nhớ

Một đặc tả hàng đợi hữu dụng phải trả lời được ba câu hỏi ở mọi thời điểm: **đang chờ làm việc gì, ai chịu trách nhiệm tiếp theo, và bằng chứng nào cho phép chuyển sang bước kế tiếp?** Khi ba câu trả lời này rõ ràng, việc gọi số mới gắn được với đúng người, đúng công việc và đúng trách nhiệm tài chính mà không lộ dữ liệu không cần thiết.

## Tài liệu tham khảo

Các liên kết dưới đây là tài liệu gốc HL7 FHIR R4, dùng để phân biệt các khái niệm hồ sơ và công việc, không phải căn cứ cho mức ưu tiên, tỷ lệ chi trả hoặc toàn bộ mô hình hàng đợi nội bộ của bài.

- [HL7 FHIR R4 – Appointment](https://hl7.org/fhir/R4/appointment.html): tra cứu lịch đặt sự kiện vào thời gian dự kiến; phân biệt việc có lịch với việc đã đến và được phục vụ.
- [HL7 FHIR R4 – Encounter](https://hl7.org/fhir/R4/encounter.html): tra cứu ngữ cảnh lượt tương tác thực tế và ranh giới với lịch hẹn; không suy toàn bộ lượt hoàn tất chỉ từ một mục chờ.
- [HL7 FHIR R4 – Task](https://hl7.org/fhir/R4/task.html): tra cứu theo dõi trạng thái công việc, chủ sở hữu và tập công việc chờ; các trạng thái hàng đợi trong bài vẫn là thiết kế nội bộ giả lập.
- [HL7 FHIR R4 – Location](https://hl7.org/fhir/R4/location.html): tra cứu khái niệm địa điểm vật lý; hỗ trợ tách điểm phục vụ khỏi hàng đợi logic và cơ cấu tổ chức.
- [HL7 FHIR R4 – HealthcareService](https://hl7.org/fhir/R4/healthcareservice.html): tra cứu dịch vụ được tổ chức cung cấp tại địa điểm và quan hệ với lịch khả dụng; có địa điểm không tự bảo đảm đủ năng lực nhận việc trong ca.
