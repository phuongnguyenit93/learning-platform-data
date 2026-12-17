# Tạm dừng giao khi điều kiện thanh toán hoặc bảo lãnh chưa đủ

> **Trọng tâm bài học:** Đặc tả hàng đợi đối chiếu thanh toán/bảo lãnh bằng đối tượng, phiên bản chứng từ, lý do chưa rõ và người chịu trách nhiệm xử lý. **Nguyên tắc cốt lõi:** Chỉ giữ việc bàn giao phiếu xác nhận hành chính khi thiếu căn cứ; không biến trạng thái tài chính thành điều kiện cấp thuốc hoặc chăm sóc, không coi bảo lãnh là tiền đã nhận hay tự quy phần chênh lệch cho một bên.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Xác định đúng đối tượng hành chính được tạm dừng và chỉ ra các hoạt động nằm ngoài tác động của nó.
2. Tách trạng thái chứng từ, phân bổ, khoản thu và công việc đối chiếu trong một ca giả lập.
3. Tính phần chênh lệch chưa xác định, không tự quy khoản đó thành nghĩa vụ của người bệnh hoặc bên bảo hiểm.
4. Mô tả điều kiện chuyển trạng thái, vai trò xác nhận và dữ liệu lưu vết khi căn cứ thay đổi.
5. Viết các tình huống kiểm chứng cho chứng từ trùng, bản bảo lãnh thay thế, hủy dịch vụ và điều chỉnh kết quả có phiên bản.

> **Phạm vi bài học:** Trong bài này, “tạm dừng giao” chỉ là tạm dừng **bàn giao một phiếu xác nhận hành chính về đối chiếu thanh toán/bảo lãnh** giữa các bộ phận nội bộ. Đối tượng được giữ trong hàng đợi là công việc và chứng từ giả lập, không phải thuốc, người bệnh hoặc dịch vụ chăm sóc. Trạng thái này không được dùng để trì hoãn, ngăn cấp thuốc hay chăm sóc. Bài không chỉ dẫn người bệnh phải làm gì, không quyết định nghĩa vụ pháp lý của bên bảo hiểm, không hướng dẫn kê đơn, lựa chọn thuốc hoặc điều trị.

## 1. Vấn đề nghiệp vụ cần phân tích

Trong chương Cấp phát thuốc của miền nghiệp vụ vận hành cơ sở y tế, bộ phận đối chiếu có thể nhận một bộ chứng từ chưa đủ căn cứ: khoản thu chưa khớp, xác nhận bảo lãnh còn là bản nháp, hoặc hai bộ phận đang dùng hai phiên bản phân bổ viện phí khác nhau. Nếu bộ chứng từ vẫn được đánh dấu “đã đối chiếu” rồi chuyển sang bước tổng hợp tài chính, người nhận sau có thể tưởng mọi số tiền và trách nhiệm chi trả đã được xác nhận.

Bài học dùng một hàng đợi hành chính tách biệt để mô tả tình huống đó. Khi thiếu căn cứ, nhân viên ghi nhận việc chưa thể bàn giao **phiếu xác nhận đối chiếu**, chỉ rõ phần thiếu, người xử lý và lần rà soát tiếp theo. Không suy trạng thái chăm sóc từ hàng đợi này và không thiết lập điều kiện tài chính để quyết định cấp thuốc.

Cần phân biệt ba kết luận:

- **Chưa đủ chứng từ:** hồ sơ hành chính chưa chứng minh được một khoản hoặc một phân bổ.
- **Chưa xác định bên chịu khoản chênh lệch:** cần đối chiếu thêm, không mặc nhiên chuyển sang người bệnh.
- **Chưa nhận tiền từ một bên:** trạng thái dòng tiền, có thể khác trạng thái xác nhận của chứng từ bảo lãnh.

Cả ba đều phải có tên rõ ràng. Không gộp thành một nhãn mơ hồ như “không hợp lệ” hoặc “chặn giao”.

## 2. Đối tượng nào đang được theo dõi?

Các mã bên dưới chỉ là dữ liệu học tập, không đại diện cho hồ sơ hay giao dịch thật.

| Đối tượng | Ý nghĩa trong bài | Không được đồng nhất với |
|---|---|---|
| Hồ sơ người bệnh `PERSON-SIM-07` | Tham chiếu định danh giả lập để gắn chứng từ đúng đối tượng | Một lần đến cơ sở hoặc một khoản nợ |
| Lịch hẹn `APPT-SIM-21` | Thông tin thời gian dự kiến | Bằng chứng đã có lượt khám hoặc đã phát sinh khoản thu |
| Lượt khám `ENC-SIM-14` | Ngữ cảnh vận hành của lần tiếp nhận giả lập | Toàn bộ hồ sơ người bệnh |
| Tham chiếu chỉ định `ORD-SIM-18` | Liên kết tới nghiệp vụ đã được ghi nhận ở luồng khác; bài không mô tả nội dung chuyên môn | Chứng từ thu tiền hoặc quyền yêu cầu bên khác thanh toán |
| Tham chiếu kết quả `RES-SIM-09/v2` | Liên kết phiên bản kết quả để truy nguyên khi có điều chỉnh | Căn cứ tự động thay đổi viện phí |
| Bảng phân bổ `ALLOC-SIM-07/v1` | Cách ghi nhận tạm thời phần của từng bên và phần chưa xác định | Kết luận pháp lý về quyền lợi bảo hiểm |
| Biên nhận `RCPT-SIM-31` | Bằng chứng một khoản thu đã được đối chiếu trong ví dụ | Xác nhận rằng mọi bên đã trả đủ |
| Chứng từ bảo lãnh `GUAR-SIM-06/v1` | Bằng chứng được bộ phận có thẩm quyền kiểm tra trong mô phỏng | Tiền đã về hoặc cam kết pháp lý do hệ thống tự quyết định |
| Công việc `ADMIN-SIM-42` | Công việc chuẩn bị và bàn giao phiếu xác nhận đối chiếu nội bộ | Phiếu cấp thuốc, lệnh chăm sóc hoặc quyền tiếp cận dịch vụ |

Một hồ sơ có thể có nhiều lịch hẹn và lượt khám. Một lượt khám có thể liên kết nhiều chứng từ tài chính. Vì vậy, đối chiếu phải dùng đúng chuỗi tham chiếu, không chỉ dựa vào tên hiển thị hoặc mã hồ sơ người bệnh.

**Ranh giới thiết kế bắt buộc:** trạng thái của `ADMIN-SIM-42` không cập nhật trạng thái cấp thuốc, không khóa dịch vụ và không phát sinh hướng dẫn cho người bệnh. Mọi nhận định về chăm sóc thuộc quy trình chuyên môn riêng, ngoài bài học này.

## 3. “Đủ điều kiện” là đủ cho việc gì?

Trong mô hình giả lập, đủ điều kiện nghĩa là đủ căn cứ để nhân viên có thẩm quyền xác nhận **một phiên bản bộ chứng từ hành chính**, sau đó bàn giao phiếu xác nhận cho nhóm tổng hợp tài chính. Nó không có nghĩa là được phép cấp thuốc hay người bệnh có nghĩa vụ trả một số tiền cụ thể.

### 3.1. Nhóm kiểm tra chứng từ và khoản thu

Công việc đối chiếu cần biết:

- Biên nhận có liên kết đúng lượt khám và đúng khoản đang xem xét không?
- Khoản thu có ở trạng thái đã được đối chiếu, hay mới là thông báo tiếp nhận dữ liệu?
- Có sự kiện hủy, hoàn hoặc điều chỉnh nào ảnh hưởng tới số tiền đang được dùng không?
- Một thông báo gửi lại có bị tính thành khoản thu thứ hai không?
- Các bộ phận có đang đọc cùng phiên bản bảng phân bổ không?

“Đã có biên nhận” và “đã đối chiếu biên nhận” là hai dữ kiện khác nhau. Một tệp đính kèm chưa được kiểm tra không đủ để tự đổi trạng thái công việc.

### 3.2. Nhóm kiểm tra chứng từ bảo lãnh

Trong bài, người kiểm tra hành chính xác nhận các thuộc tính của chứng từ giả lập: nguồn, mã tham chiếu, phạm vi ghi trên chứng từ, phiên bản, hiệu lực tại mốc rà soát và trạng thái bị thay thế hoặc thu hồi nếu có. Hệ thống chỉ ghi nhận kết quả kiểm tra của người được phân công.

Không suy từ những dữ kiện yếu hơn:

| Dữ kiện hiện có | Kết luận không được tự rút ra |
|---|---|
| Có thông tin tham gia bảo hiểm | Mọi khoản trong lượt khám đều được chi trả |
| Đã gửi yêu cầu xác nhận | Đã được chấp nhận |
| Có bản nháp bảo lãnh | Có thể ghi là đã xác nhận |
| Có số tiền xác nhận trên một phiên bản | Đó là số tiền đã nhận vào tài khoản |
| Chứng từ chưa rõ phạm vi | Phần chưa rõ chắc chắn do người bệnh chịu |
| Quá mốc rà soát nội bộ | Có thể tự chấp nhận hoặc tự từ chối bảo lãnh |

Các quy tắc hợp đồng, pháp luật và thẩm quyền thực tế không được xác lập trong bài này. Nếu một tranh chấp cần kết luận như vậy, công việc hành chính chỉ ghi nhận nội dung chưa rõ và chuyển tới vai trò có thẩm quyền theo quy trình đã được tổ chức phê duyệt.

### 3.3. Nhóm kiểm tra phân bổ

Để không giấu phần chưa rõ, bảng phân bổ có một dòng riêng:

```text
Tổng giá trị chứng từ đang đối chiếu
= Phần phân bổ cho người bệnh trong mô phỏng
+ Phần phân bổ cho bên bảo lãnh trong mô phỏng
+ Phần chưa xác định bên chịu
```

Đây là đẳng thức kiểm tra tổng của **một phiên bản**, không phải công thức tính quyền lợi bảo hiểm. Khi các bên chưa xác nhận, nhãn “tạm tính” phải đi cùng số tiền và phiên bản nguồn. Không lấy phần chênh lệch làm yêu cầu thu thêm tự động.

## 4. Mô hình công việc hành chính

### 4.1. Các trạng thái có tên hẹp, rõ nghĩa

| Trạng thái | Ý nghĩa | Hành động hành chính kế tiếp |
|---|---|---|
| `ADMIN_REVIEW` | Đang đối chiếu bộ chứng từ | Ghi nhận kết quả kiểm tra của từng căn cứ |
| `ADMIN_HOLD` | Chưa bàn giao phiếu xác nhận đối chiếu vì thiếu căn cứ | Ghi lý do, giao người xử lý, đặt mốc rà soát nội bộ |
| `ADMIN_RECHECK` | Đã có căn cứ mới hoặc có thay đổi cần đánh giá lại | So sánh với phiên bản đang được dùng |
| `ADMIN_READY` | Người được phân quyền đã xác nhận bộ chứng từ cho phiên bản cụ thể | Chuẩn bị phiếu xác nhận đối chiếu |
| `ADMIN_HANDED_OFF` | Nhóm nhận đã tiếp nhận phiếu xác nhận có phiên bản | Lưu bằng chứng bàn giao hành chính |
| `ADMIN_CANCELLED` | Công việc này không còn đối tượng hành chính hợp lệ để tiếp tục | Ghi lý do đóng; không tự hủy lượt khám hay chứng từ nguồn |

Các trạng thái trên chỉ thuộc công việc `ADMIN-SIM-42`. Không tái sử dụng chúng làm trạng thái của người bệnh, chỉ định, thuốc hoặc dịch vụ. Chúng là bộ trạng thái nghiệp vụ tự định nghĩa trong ca học tập, không phải bộ mã `Task.status` của FHIR. Có thể tham khảo cách FHIR mô tả công việc, bên phụ trách và tiến trình hoàn tất ở [HL7 FHIR R4 — Task](https://hl7.org/fhir/R4/task.html); bài không đưa ra ánh xạ triển khai FHIR.

```mermaid
flowchart TD
    A["Đối chiếu bộ chứng từ hành chính"] --> B{"Căn cứ đúng phiên bản và khớp tổng?"}
    B -- Chưa --> C["ADMIN_HOLD: giữ công việc trong hàng đợi"]
    C --> D["Giao người xử lý và mốc rà soát nội bộ"]
    D --> E["Tiếp nhận căn cứ mới hoặc ghi nhận thay đổi"]
    E --> F["ADMIN_RECHECK: kiểm tra lại"]
    F --> B
    B -- Có --> G["Người có thẩm quyền xác nhận phiên bản"]
    G --> H["ADMIN_READY"]
    H --> I["Nhóm nhận tiếp nhận đúng phiếu và phiên bản"]
    I --> J["ADMIN_HANDED_OFF"]
```

Sơ đồ không có nút quyết định cấp thuốc, không có nhánh yêu cầu người bệnh thanh toán, và không điều khiển bất kỳ luồng chăm sóc nào.

### 4.2. Điều kiện chuyển trạng thái cần thể hiện

- `ADMIN_REVIEW → ADMIN_HOLD`: nêu chính xác căn cứ còn thiếu hoặc mâu thuẫn. Không lưu mỗi chữ “chưa đủ”.
- `ADMIN_HOLD → ADMIN_RECHECK`: có sự kiện bổ sung, thay thế hoặc đính chính căn cứ; chỉ tiếp nhận sự kiện, chưa mặc nhiên chấp nhận nội dung.
- `ADMIN_RECHECK → ADMIN_HOLD`: vẫn còn điểm chưa rõ; giữ lịch sử lý do cũ và ghi lý do hiện tại.
- `ADMIN_RECHECK → ADMIN_READY`: người được phân quyền xác nhận các kiểm tra của phiên bản hiện tại đã đạt theo quy tắc giả lập.
- `ADMIN_READY → ADMIN_HANDED_OFF`: chứng minh nhóm nhận đã tiếp nhận đúng phiếu, đúng phiên bản; ghi “đã gửi” thôi chưa đủ. Ngay trước bàn giao, kiểm tra bộ căn cứ vẫn là bộ đã được xác nhận.
- `ADMIN_READY → ADMIN_RECHECK`: có thay đổi căn cứ trước khi nhóm nhận tiếp nhận phiếu; ghi lý do kiểm tra lại và chưa bàn giao phiên bản đã lỗi thời.
- Khi căn cứ thay đổi sau bàn giao: mở lần đối chiếu bổ sung liên kết với lần trước; không sửa ngược phiếu đã được tiếp nhận để làm mất lịch sử.

Việc hết hạn một mốc xử lý chỉ làm nổi bật công việc quá hạn và báo tới người phụ trách nội bộ. Nó không tự đóng hồ sơ, tự xác nhận tài chính hoặc tự tạo tác động tới chăm sóc.

## 5. Sản phẩm mẫu: đối chiếu và bàn giao phiếu xác nhận hành chính

### 5.1. Dữ kiện đầy đủ của ca giả lập

Cơ sở học tập An Bình Mô Phỏng đang đối chiếu bộ chứng từ của lượt `ENC-SIM-14`. Tất cả số tiền là VND, không có thuế, phụ phí, giảm giá hoặc khoản thu khác ngoài dữ kiện dưới đây. Bài không dùng tên thuốc, số lượng thuốc hay dữ liệu chuyên môn.

Bảng phân bổ dự kiến `ALLOC-SIM-07/v1` ghi:

| Khoản | Số tiền | Tình trạng căn cứ ban đầu |
|---|---:|---|
| Tổng giá trị chứng từ | 1.200.000 | Đã được nhóm lập chứng từ xác nhận trong mô phỏng |
| Phần dự kiến cho người bệnh | 300.000 | Đã đối chiếu biên nhận `RCPT-SIM-31` |
| Phần dự kiến cho bên bảo lãnh | 900.000 | Mới là dự kiến, cần chứng từ xác nhận phù hợp |
| Tiền đã nhận từ bên bảo lãnh | 0 | Chưa có sự kiện nhận tiền |

Chứng từ đang có là `GUAR-SIM-06/v1`, đã được bộ phận phụ trách kiểm tra nguồn, nhưng chỉ ghi nhận **700.000 đồng** cho phạm vi trong ca. Không có căn cứ nào trong ví dụ xác định ai chịu 200.000 đồng còn lại. Không có giao dịch thu bổ sung hoặc hoàn tiền.

Mốc rà soát nội bộ do cơ sở giả lập quy định là sau 30 phút kể từ khi đưa công việc vào hàng đợi. Mốc này chỉ phục vụ phân công xử lý chứng từ, không phải hạn thanh toán hoặc quy tắc ảnh hưởng tới chăm sóc.

### 5.2. Ghi nhận lần đối chiếu đầu

Nhân viên không giữ nguyên dòng 900.000 đồng ở trạng thái “đã xác nhận”. Bản đối chiếu phải thể hiện:

```text
Tổng giá trị đang đối chiếu:                         1.200.000
Phần người bệnh trong ví dụ, đã có căn cứ thu:          300.000
Phần theo chứng từ bảo lãnh v1 đã được kiểm tra:        700.000
Phần chưa xác định bên chịu:                           200.000
Tổng kiểm tra: 300.000 + 700.000 + 200.000 =          1.200.000
```

Công việc chuyển sang `ADMIN_HOLD` với lý do `ALLOCATION_UNRESOLVED`. Đây là mã lý do giả lập cho việc chưa thể bàn giao phiếu xác nhận phân bổ hoàn chỉnh. Nhân viên không tự tạo yêu cầu thu 200.000 đồng và không tự kết luận bên bảo lãnh phải chi trả phần đó.

Một bản ghi phù hợp có thể diễn đạt:

```text
Công việc: ADMIN-SIM-42
Đối tượng được giữ: phiếu xác nhận đối chiếu hành chính
Phạm vi tác động: hàng đợi chứng từ nội bộ
Bộ căn cứ: ALLOC-SIM-07/v1; GUAR-SIM-06/v1; RCPT-SIM-31
Lý do: chưa có căn cứ xác định bên chịu 200.000 VND
Người xử lý tiếp: vai trò đối chiếu bảo lãnh
Mốc rà soát: sau 30 phút theo quy ước mô phỏng
Tác động tới cấp thuốc/chăm sóc: không có
```

### 5.3. Căn cứ thay thế và kiểm tra lại

Sau đó bộ phận được phân công tiếp nhận `GUAR-SIM-06/v2`. Trong mô phỏng, người có thẩm quyền kiểm tra và xác nhận rằng v2 thay thế v1 cho đúng phạm vi chứng từ, với giá trị 900.000 đồng. Bản v1 vẫn được lưu, có liên kết `superseded_by` tới v2; không cộng v1 và v2 thành 1.600.000 đồng.

Công việc chuyển sang `ADMIN_RECHECK`. Nhân viên lập `ALLOC-SIM-07/v2`:

| Dòng đối chiếu | Giá trị ở v2 |
|---|---:|
| Tổng giá trị chứng từ | 1.200.000 |
| Phần người bệnh, đã có biên nhận đối chiếu | 300.000 |
| Phần bên bảo lãnh theo căn cứ v2 trong mô phỏng | 900.000 |
| Phần chưa xác định | 0 |

Chỉ sau khi người được phân quyền xác nhận đúng căn cứ và đúng phiên bản, công việc mới sang `ADMIN_READY`. Nhóm tổng hợp tài chính tiếp nhận phiếu `CONF-SIM-42/v1`, trong đó ghi rõ nó tham chiếu `ALLOC-SIM-07/v2` và `GUAR-SIM-06/v2`. Khi có bằng chứng tiếp nhận, ghi `ADMIN_HANDED_OFF`.

### 5.4. Đối chiếu tiền sau bàn giao

Bàn giao phiếu không tạo ra khoản thu. Ngay sau sự kiện trên:

- Tiền đã nhận trong ca: **300.000 đồng**.
- Tiền đã nhận từ bên bảo lãnh: **0 đồng**.
- Phần theo chứng từ bảo lãnh cần tiếp tục theo dõi đối chiếu thanh toán trong mô phỏng: **900.000 đồng**.
- Phần chưa xác định trong bảng phân bổ hiện hành: **0 đồng**.

Dòng 900.000 đồng là số theo dõi hành chính theo giả định của ca, chưa phải tiền mặt và không phải kết luận pháp lý của bài học. Muốn cập nhật tình trạng nhận tiền phải có một sự kiện nhận tiền độc lập và được đối chiếu; không suy ra từ `ADMIN_HANDED_OFF`.

### 5.5. Bộ đầu ra hoàn chỉnh để nghiệm thu ca

Bộ đầu ra gồm bản ghi giữ việc ở mục 5.2, bảng phân bổ mới ở mục 5.3 và phiếu xác nhận dưới đây. Các giá trị đều thuộc cùng một ca; không cộng các phiên bản thay thế. Để hoàn thiện dấu vết mẫu, dùng mốc tương đối T0 là lúc đưa `ADMIN-SIM-42` vào hàng đợi lần đầu; việc kiểm tra v2 và xác nhận kết thúc tại T0 + 20 phút, nhóm nhận tiếp nhận phiếu tại T0 + 22 phút. Các mã nhân sự bên dưới hoàn toàn giả lập.

| Trường trên phiếu đã được tiếp nhận | Giá trị mẫu hoàn chỉnh |
|---|---|
| Phiếu và công việc nguồn | `CONF-SIM-42/v1`; `ADMIN-SIM-42` |
| Đối tượng bàn giao | Xác nhận đối chiếu chứng từ nội bộ, không phải phiếu cấp thuốc |
| Tham chiếu ngữ cảnh | `PERSON-SIM-07`; `ENC-SIM-14` |
| Bộ căn cứ hiện hành | `ALLOC-SIM-07/v2`; `GUAR-SIM-06/v2`; `RCPT-SIM-31` |
| Chuỗi thay thế | Bảo lãnh v1 được thay bằng v2; phân bổ v1 được thay bằng v2; giữ các bản cũ để truy nguyên |
| Phân bổ hiện hành | Người bệnh 300.000 VND; bên bảo lãnh 900.000 VND; chưa xác định 0 VND; tổng 1.200.000 VND |
| Dòng tiền đã đối chiếu | Đã nhận 300.000 VND từ người bệnh; 0 VND từ bên bảo lãnh; không có hoàn tiền |
| Phần theo dõi thanh toán tiếp | 900.000 VND theo căn cứ bảo lãnh v2 trong ca giả lập, chưa phải tiền thực nhận |
| Xác nhận bộ căn cứ | `SIGN-SIM-42`, người xác nhận hành chính `STAFF-SIM-APP-02`, T0 + 20 phút, xác nhận bộ căn cứ v2 nêu trên |
| Bằng chứng nhận phiếu | `ACK-SIM-42`, người nhận `STAFF-SIM-REC-03` thuộc nhóm tổng hợp tài chính, T0 + 22 phút, tiếp nhận đúng `CONF-SIM-42/v1` |
| Trạng thái sau bằng chứng nhận | `ADMIN_HANDED_OFF`; lý do giữ việc trước đó vẫn còn trong lịch sử |
| Phạm vi tác động | Chỉ công việc và phiếu xác nhận hành chính; không thay đổi luồng cấp thuốc/chăm sóc |

`SIGN-SIM-42` và `ACK-SIM-42` minh họa các bằng chứng xác nhận/tiếp nhận ở mục 5.3. Trong từng ca kiểm thử, phải có đúng các sự kiện giả lập tương ứng; không tự lấp dữ liệu còn thiếu để ghi đã bàn giao.

**Bảng tiêu chí chấp nhận Given–When–Then:**

| Mã | Given: dữ kiện trước thao tác | When: sự kiện cần kiểm chứng | Then: kết quả quan sát được |
|---|---|---|---|
| AC-01 | Tổng 1.200.000; biên nhận 300.000; bảo lãnh v1 chỉ có 700.000 | Nhân viên đối chiếu phiên bản đầu | Phần chưa rõ 200.000; `ADMIN_HOLD` với lý do, vai trò xử lý và mốc rà soát; không sinh khoản thu bổ sung |
| AC-02 | Công việc đang giữ; v2 vừa được tiếp nhận nhưng chưa kiểm tra | Ghi sự kiện có căn cứ mới | Sang `ADMIN_RECHECK`; chưa coi 900.000 đã xác nhận, không cộng hai bản bảo lãnh |
| AC-03 | Người có quyền đã kiểm tra v2 và bảng phân bổ v2 khớp tổng | Xác nhận bộ căn cứ hiện hành | Sang `ADMIN_READY`; phân bổ 300.000 + 900.000 + 0; tiền thực nhận vẫn 300.000 |
| AC-04 | Đã chuẩn bị và gửi `CONF-SIM-42/v1` | Chưa có, rồi mới có bằng chứng `ACK-SIM-42` đúng phiên bản | Trước bằng chứng vẫn `ADMIN_READY`; chỉ sau tiếp nhận hợp lệ mới `ADMIN_HANDED_OFF` |
| AC-05 | Đang `ADMIN_READY`, chưa tiếp nhận phiếu | Có thông báo căn cứ hiện hành bị thu hồi cần rà soát | Ghi `ADMIN_RECHECK` và lý do; không bàn giao bản lỗi thời; không tự phân bổ phần thiếu cho người bệnh |
| AC-06 | Phiếu đã bàn giao; hệ thống lại nhận bảo lãnh v1 hoặc cùng tham chiếu khoản thu | Xử lý sự kiện lặp hoặc đến muộn | Lưu dấu tiếp nhận, giữ căn cứ v2; tiền nhận và phân bổ không tăng, không sửa ngược phiếu cũ |
| AC-07 | Tài khoản chỉ có quyền xem phiếu | Yêu cầu đổi sang `ADMIN_READY` | Từ chối thao tác, giữ nguyên trạng thái và số tiền; lưu sự kiện bị từ chối, không hiển thị thêm dữ liệu ngoài quyền |

Ở cả bảy tiêu chí, đối chiếu ảnh chụp trạng thái trước/sau phải chứng minh luồng cấp thuốc/chăm sóc không bị thay đổi bởi công việc này. Nếu sau bàn giao xuất hiện thay đổi hợp lệ, mở lần đối chiếu bổ sung có liên kết; không dùng AC-05 để viết đè lịch sử đã bàn giao.

**Bốn điểm phân tích thiết kế:**

1. **Tách ba trục:** trạng thái công việc, phiên bản phân bổ và tiền thực nhận độc lập. Nhờ vậy có thể hoàn tất bàn giao phiếu mà không tuyên bố đã nhận đủ 1.200.000 đồng.
2. **Giữ phần chưa xác định:** 200.000 đồng có ô riêng và người xử lý, tránh giấu chênh lệch vào phần của người bệnh. Điều kiện đạt là tổng khớp và từng dòng có căn cứ, không chỉ là tổng khớp.
3. **Ràng buộc quyết định với phiên bản:** xác nhận và bằng chứng bàn giao chỉ có ý nghĩa với bộ căn cứ cụ thể. Khi phiên bản đổi trước bàn giao phải kiểm tra lại; sau bàn giao phải có lần bổ sung, vì nhóm nhận đã dùng bản cũ.
4. **Thu hẹp quyền và tác động:** chỉ vai trò hành chính đã phân công được xác nhận phiếu; danh sách chờ không gửi lệnh tới luồng chăm sóc. Điều này kiểm chứng được bằng AC-07 và so sánh trạng thái các đối tượng ngoài phạm vi.

## 6. Dữ liệu tối thiểu và phân quyền

### 6.1. Thông tin cần lưu cho một lần tạm dừng

| Nhóm dữ liệu | Trường cần có trong mô hình | Mục đích |
|---|---|---|
| Định danh công việc | Mã công việc, mã lần rà soát | Phân biệt công việc gốc với lần kiểm tra bổ sung |
| Liên kết nghiệp vụ | Mã giả lập của hồ sơ, lượt khám, bộ chứng từ | Tránh gán khoản thu sang lượt khác |
| Căn cứ phiên bản | Mã và phiên bản phân bổ, bảo lãnh, biên nhận liên quan | Tái hiện được lý do tại thời điểm quyết định |
| Nội dung chưa rõ | Mã lý do, diễn giải, giá trị chưa xác định | Không giấu chênh lệch trong ghi chú chung |
| Trách nhiệm xử lý | Vai trò phụ trách, người nhận, mốc rà soát | Tránh công việc bị bỏ quên |
| Chuyển trạng thái | Trước/sau, người thực hiện, thời điểm, lý do | Giải trình được chuỗi quyết định |
| Bàn giao | Mã phiếu xác nhận, phiên bản, bên nhận, bằng chứng tiếp nhận | Không nhầm gửi với nhận |

Không sao chép nội dung kết quả chuyên môn, thông tin thuốc hoặc dữ liệu nhạy cảm không phục vụ đối chiếu vào hàng đợi tài chính. Trong bài tập chỉ cần các mã giả lập và phiên bản liên quan.

### 6.2. Ma trận quyền giả lập

| Vai trò nội bộ | Được thực hiện | Giới hạn |
|---|---|---|
| Nhân viên đối chiếu khoản thu | Gắn biên nhận đã kiểm tra, ghi chênh lệch, đề nghị rà soát | Không tự xác nhận phạm vi bảo lãnh hoặc đổi số tiền của chứng từ nguồn |
| Nhân viên đối chiếu bảo lãnh | Ghi kết quả kiểm tra chứng từ được giao | Không sửa biên nhận; không tự quyết nghĩa vụ pháp lý của bên bảo hiểm |
| Người xác nhận hành chính | Xác nhận bộ căn cứ và phiên bản trong phạm vi được phân công | Không tạo quyền can thiệp cấp thuốc/chăm sóc từ công việc này |
| Nhóm nhận phiếu | Tiếp nhận phiếu, trả lại yêu cầu làm rõ có lý do | Không sửa nội dung phiên bản đã được xác nhận |
| Người kiểm tra nội bộ | Xem lịch sử trong phạm vi được cấp quyền | Không thay người xử lý để xóa hoặc sửa ngược dấu vết |

Đây là phân công của mô hình học tập, không phải quy định bắt buộc cho mọi cơ sở. Một người có nhiều vai trò vẫn phải được cấp đúng quyền; các bước xác nhận độc lập cần tuân thủ cách phân tách trách nhiệm của quy trình được tổ chức phê duyệt. Không có tài khoản hay nút “bỏ qua kiểm tra”.

## 7. Các nhánh ngoại lệ cần kiểm chứng

### 7.1. Thông báo khoản thu đến muộn hoặc gửi lặp

Nếu chỉ nhận thông báo “đã tiếp nhận giao dịch”, giữ nguyên trạng thái chưa đối chiếu của khoản đó. Khi nhận lại cùng tham chiếu giao dịch, chỉ liên kết về sự kiện đã biết; không tăng tổng tiền đã nhận.

Một thông báo mới đến sau khi công việc đã tạm dừng tạo yêu cầu kiểm tra lại, không tự đưa công việc sang `ADMIN_READY`. Phải xác nhận khoản thu thuộc đúng lượt và chưa bị đảo bởi một sự kiện khác.

### 7.2. Bảo lãnh bị thu hồi hoặc thay thế

Nếu một bản bị thu hồi trước khi phiếu được tiếp nhận, cần ghi nhận thay đổi và đối chiếu lại bộ căn cứ. Nếu thay đổi đến sau bàn giao, tạo lần đối chiếu bổ sung có liên kết tới phiếu đã gửi và ghi nhận việc thông báo nội bộ cho nhóm nhận theo quy trình được duyệt. Không xóa bản cũ, sửa thời điểm cũ hoặc âm thầm thay tệp đính kèm.

Không có chứng từ xác nhận thay thế thì phần chưa rõ vẫn được ghi là chưa xác định. Không tự chuyển thành nghĩa vụ của một bên.

### 7.3. Lịch hẹn trùng và hồ sơ người bệnh trùng

- Hai lịch hẹn giống nhau không chứng minh có hai lượt khám hoặc hai khoản phải thu. Đối chiếu theo mã lượt và chứng từ thực tế trong mô phỏng, không nhân đôi công việc tài chính theo lịch hẹn.
- Khi phát hiện hai hồ sơ giả lập có thể trùng, chỉ đánh dấu nghi vấn và chuyển tới quy trình xác minh định danh có phê duyệt của con người. Công việc hành chính này không tự gộp hồ sơ.
- Nếu quy trình được phép đã phê duyệt việc gộp, giữ ánh xạ mã cũ sang mã hiện hành và lịch sử liên kết. Không cộng lại một biên nhận xuất hiện ở cả hai hồ sơ.

### 7.4. Hủy dịch vụ đã thu tiền

Giả sử một dịch vụ hành chính trong cùng bài tập bị hủy sau khi đã ghi nhận khoản thu. Sự kiện hủy và sự kiện hoàn là hai sự kiện độc lập. Cần bộ chứng từ điều chỉnh có tham chiếu tới khoản gốc, số tiền được duyệt điều chỉnh và bằng chứng hoàn nếu đã xảy ra.

Không sửa biên nhận gốc thành số tiền thấp hơn rồi coi như đã hoàn; không cho rằng đóng công việc đối chiếu đồng nghĩa đã hủy hoặc hoàn tiền. Khi bộ căn cứ thay đổi, lập lần rà soát mới cho phiếu xác nhận hành chính liên quan.

### 7.5. Kết quả được điều chỉnh có lưu vết

Nếu `RES-SIM-09/v2` thay thế v1, công việc đối chiếu chỉ lưu liên kết phiên bản khi cần truy nguyên. Một phiên bản kết quả mới không tự tạo chênh lệch viện phí, không tự thu thêm hoặc hoàn tiền. Chỉ xem xét ảnh hưởng tài chính khi có nghiệp vụ điều chỉnh được phê duyệt và có căn cứ tương ứng; giữ cả liên kết trước và sau.

Bài không đánh giá nội dung kết quả và không suy luận chẩn đoán hoặc điều trị từ thay đổi đó.

## Lỗi thường gặp và cách sửa

| Sai lệch trong đặc tả | Hệ quả về nghiệp vụ | Cách diễn đạt đúng phạm vi |
|---|---|---|
| “Thiếu tiền thì khóa giao” | Không rõ đối tượng bị khóa, dễ tạo tác động không được phép tới chăm sóc | Chỉ giữ phiếu xác nhận đối chiếu trong hàng đợi nội bộ; ghi rõ không tác động cấp thuốc/chăm sóc |
| “Có bảo hiểm là đủ” | Nhầm thông tin tham gia với căn cứ cho khoản cụ thể | Ghi riêng trạng thái chứng từ, phạm vi, phiên bản và người xác nhận |
| “Phần bảo lãnh thiếu chuyển sang người bệnh” | Tự phân định trách nhiệm khi chưa có căn cứ | Ghi phần chưa xác định và giao người có thẩm quyền làm rõ |
| “Đã bảo lãnh = đã thu” | Làm sai số tiền thực nhận | Theo dõi xác nhận chứng từ và dòng tiền bằng hai trạng thái độc lập |
| “Đến giờ tự thông qua” | Che mất điểm chưa được kiểm tra | Đến mốc thì báo quá hạn nội bộ, không tự xác nhận |
| “Sửa trực tiếp bản đã bàn giao” | Nhóm nhận không biết căn cứ đã thay đổi | Lập phiên bản hoặc lần đối chiếu bổ sung, giữ liên kết tới bản cũ |
| “Mọi nhân viên xem toàn bộ hồ sơ” | Hàng đợi tài chính chứa dữ liệu không cần thiết | Giới hạn theo vai trò và mục đích, chỉ hiển thị tham chiếu tối thiểu |

## Bài thực hành

Năm ca sau **độc lập**, không dùng tiền, mã hay trạng thái từ ca mẫu hoặc cộng giữa các bài. Mọi số tiền là VND giả lập; không có khoản thu, thuế, giảm giá hoặc hoàn tiền nào khác ngoài đề bài. Đầu ra chỉ mô tả chứng từ và công việc hành chính.

### Bài 1. Phân bổ phần chưa rõ

**Đầu vào:** Công việc `ADMIN-E01` đang `ADMIN_REVIEW` cho lượt `ENC-E01`. Tổng chứng từ 800.000; biên nhận `RCPT-E01` đã đối chiếu tiền người bệnh nộp 200.000. Bảo lãnh `GUAR-E01/v1` đã kiểm tra ghi 450.000; bên bảo lãnh chưa chuyển tiền. Chưa có căn cứ xác định bên chịu phần còn lại. Vai trò đối chiếu bảo lãnh phụ trách làm rõ, mốc rà soát nội bộ sau 20 phút.

**Đầu ra:** Lập bảng phân bổ ba phần, bảng tiền thực nhận và bản ghi giữ việc có lý do, người phụ trách, mốc rà soát, phạm vi tác động. Giải thích vì sao không tự tạo khoản thu bổ sung.

### Bài 2. Bản cũ đến sau bản mới

**Đầu vào:** Ca `ADMIN-E02` có tổng 600.000, phần người bệnh 100.000 đã thu và đối chiếu. Bảo lãnh `GUAR-E02/v2` ghi 500.000 đã được vai trò có quyền xác nhận thay v1 ghi 400.000 cho cùng phạm vi. Phân bổ hiện hành `ALLOC-E02/v2` có phần chưa xác định bằng 0; công việc đang `ADMIN_READY`, chưa bàn giao. Một thông báo mới nhận chứa v1; không có thu hồi hay điều chỉnh nào khác. Tiền đã nhận từ bên bảo lãnh bằng 0.

**Đầu ra:** Viết bốn dòng kết quả: phiên bản tiếp tục dùng; số phân bổ và tiền thực nhận; cách lưu sự kiện đến muộn; điều kiện còn thiếu để ghi `ADMIN_HANDED_OFF`. Không suy rằng bản vừa nhận là bản mới nhất về nghiệp vụ.

### Bài 3. Trùng lịch và nghi trùng hồ sơ

**Đầu vào:** `APPT-E03-A` và `APPT-E03-B` đều trỏ tới `ENC-E03`. Hai màn hình hồ sơ `PERSON-E03-A` và `PERSON-E03-B` đều hiển thị cùng `RCPT-E03`, tham chiếu giao dịch `TX-E03`, khoản đã thu đối chiếu 150.000. Chỉ có một giao dịch này; chưa có bằng chứng là hai khoản thu. Hai hồ sơ đang bị nghi trùng, chưa được phê duyệt gộp. Sau đó quy trình định danh riêng có phê duyệt của con người xác nhận giữ `PERSON-E03-A` và ánh xạ mã B về A.

**Đầu ra:** Ghi số khoản thu độc lập và tổng tiền duy nhất trước/sau ánh xạ; liệt kê kiểm tra liên kết cần làm. Viết giới hạn thao tác khi chưa có phê duyệt, rồi nêu dấu vết phải giữ sau khi nhận kết quả gộp được phép.

### Bài 4. Điều chỉnh sau bàn giao và hoàn tiền

**Đầu vào:** Phiếu `CONF-E04/v1` đã được tiếp nhận cho tổng 500.000: người bệnh 200.000 đã thu theo `RCPT-E04`, bên bảo lãnh 300.000 chưa trả tiền. Sau đó có yêu cầu hủy một dòng phí hành chính 100.000 thuộc phần người bệnh. Ở mốc A, yêu cầu chưa được phê duyệt. Ở mốc B, người có quyền phê duyệt điều chỉnh giảm tổng và phần người bệnh cùng 100.000, đồng thời duyệt hoàn 100.000 nhưng chưa có bằng chứng hoàn. Ở mốc C, bằng chứng hoàn `RF-E04` trị giá 100.000 đã được đối chiếu. Tham chiếu kết quả `RES-E04/v2` cũng thay v1, nhưng không có quyết định tài chính nào khác dựa trên thay đổi kết quả.

**Đầu ra:** Với từng mốc A/B/C, nêu tổng và phân bổ hiện hành, tiền nhận ròng, khoản hoàn còn chờ bằng chứng và cách lưu phiếu cũ/lần rà soát mới. Nêu ảnh hưởng của phiên bản kết quả; không sửa ngược biên nhận gốc.

### Bài 5. Quá hạn và quyền xác nhận

**Đầu vào:** `ADMIN-E05` được đưa vào `ADMIN_HOLD` lúc 13:00, lý do `MISSING_SCOPE_EVIDENCE`, căn cứ `GUAR-E05/v1` chưa rõ phạm vi. Mốc rà soát giả lập sau 30 phút; hiện là 13:45, chưa có căn cứ mới. Vai trò phụ trách là nhóm đối chiếu bảo lãnh. Nhóm nhận phiếu chỉ có quyền xem đang yêu cầu chuyển thẳng sang `ADMIN_READY`. Quy ước bài tập yêu cầu người phụ trách cập nhật tiếp lúc 14:00.

**Đầu ra:** Lập bản ghi quá hạn có số phút trễ và mốc cập nhật mới; viết hai tiêu chí Given–When–Then cho thời gian quá hạn và thao tác không đủ quyền. Nêu dữ liệu lưu vết và trạng thái nào phải giữ nguyên.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. **Bài 1:** Phân bổ 200.000 cho người bệnh + 450.000 theo bảo lãnh + 150.000 chưa xác định = 800.000. Tiền nhận là 200.000 từ người bệnh, 0 từ bên bảo lãnh. Bản ghi `ADMIN-E01`: `ADMIN_REVIEW → ADMIN_HOLD`; lý do thiếu căn cứ cho 150.000; tham chiếu `ENC-E01`, `RCPT-E01`, `GUAR-E01/v1`; giao vai trò đối chiếu bảo lãnh; rà soát sau 20 phút; tác động chỉ tới phiếu hành chính. Không tạo thu thêm vì phép trừ chỉ tìm phần chưa rõ, không xác lập bên phải chịu.
2. **Bài 2:** (a) Giữ `GUAR-E02/v2` và `ALLOC-E02/v2`; v1 vẫn là bản đã bị thay thế. (b) Phân bổ 100.000 + 500.000 + 0 = 600.000; thực nhận vẫn 100.000, không phải 600.000 hay 1.000.000. (c) Lưu nguồn, mã/phiên bản và thời điểm nhận v1 dưới dạng sự kiện đến muộn, không thay ngược căn cứ hoặc cộng 400.000 với 500.000. (d) Vẫn `ADMIN_READY`, cần bằng chứng nhóm nhận tiếp nhận đúng phiếu/phiên bản và kiểm tra căn cứ chưa đổi trước bàn giao. Thời điểm nhận dữ liệu khác thời điểm hiệu lực nghiệp vụ.
3. **Bài 3:** Có đúng một khoản `TX-E03`, tổng 150.000 trước và sau ánh xạ; số lịch hẹn và màn hình hồ sơ không tạo thêm giao dịch. Kiểm tra mã giao dịch, nguồn biên nhận, lượt liên quan, phiên bản/điều chỉnh nếu có, và công việc đối chiếu hiện hữu. Khi chưa có phê duyệt chỉ đánh dấu nghi trùng và chuyển quy trình định danh, không tự gộp hoặc mở khoản thu mới. Sau phê duyệt, giữ mã cũ, ánh xạ B→A, bằng chứng người phê duyệt/thời điểm và liên kết công việc gốc; vẫn chống đếm lặp bằng tham chiếu giao dịch. Việc gộp định danh không phải sự kiện nhận tiền.
4. **Bài 4:** Ở A, giữ tổng 500.000 = 200.000 + 300.000 + 0; tiền nhận ròng 200.000; yêu cầu hoàn chưa được duyệt nên chưa ghi khoản hoàn đã duyệt hay đã thực hiện. Ở B, sau kiểm tra căn cứ đã duyệt, bảng phân bổ mới là 400.000 = 100.000 + 300.000 + 0; tiền nhận ròng vẫn 200.000, khoản hoàn đã duyệt chờ bằng chứng 100.000. Ở C, phân bổ không đổi; tiền nhận ròng 200.000 − 100.000 = 100.000; khoản hoàn chờ bằng chứng bằng 0. Cả ba mốc giữ `CONF-E04/v1` và bằng chứng tiếp nhận; mở lần rà soát bổ sung liên kết phiếu cũ, từ yêu cầu chờ phê duyệt đến xác nhận bộ căn cứ mới, rồi chỉ bàn giao phiếu bổ sung khi đáp ứng điều kiện. Giữ nguyên biên nhận 200.000, gắn điều chỉnh và `RF-E04` vào chuỗi gốc. `RES-E04/v2` chỉ là tham chiếu truy nguyên, không tạo thêm thay đổi tài chính vì không có căn cứ được duyệt cho việc đó. Không cộng bản phiếu cũ với mới thành doanh số mới.
5. **Bài 5:** Bản ghi: `ADMIN-E05`; hạn 13:30; kiểm tra 13:45, trễ 15 phút; lý do vẫn `MISSING_SCOPE_EVIDENCE` với `GUAR-E05/v1`; nhóm đối chiếu bảo lãnh phụ trách; cập nhật tiếp 14:00; giữ `ADMIN_HOLD` và ghi không ảnh hưởng cấp thuốc/chăm sóc. Tiêu chí thứ nhất: Given chưa có căn cứ mới và đã quá 13:30, When kiểm tra lúc 13:45, Then ghi quá hạn 15 phút và chuyển cảnh báo nội bộ tới vai trò phụ trách, không tự xác nhận hoặc đóng việc. Tiêu chí thứ hai: Given tài khoản nhóm nhận chỉ được xem, When yêu cầu đổi `ADMIN_READY`, Then từ chối, giữ trạng thái/số tiền và lưu định danh tác nhân, quyền kiểm tra, thời điểm, thao tác, đối tượng và lý do từ chối. Thời gian chờ và áp lực xử lý không thay thế căn cứ hoặc thẩm quyền.

</details>

## Câu hỏi tự kiểm tra

1. Phạm vi của `ADMIN_HOLD` có bao gồm trạng thái cấp thuốc hoặc chăm sóc không? Cần kiểm chứng ranh giới này ở đâu?
2. Vì sao bảng phân bổ cộng đúng tổng vẫn có thể chưa đủ căn cứ để bàn giao phiếu xác nhận?
3. Một chứng từ bảo lãnh được xác nhận khác gì một khoản tiền đã nhận và đối chiếu?
4. Khi nào ghi `ADMIN_READY`, khi nào ghi `ADMIN_HANDED_OFF`? Thao tác “gửi thành công” chứng minh điều nào?
5. Vì sao thay đổi căn cứ sau bàn giao cần lần đối chiếu bổ sung, thay vì sửa lại bản đã được tiếp nhận?
6. Dấu vết nguồn/phiên bản và nhật ký truy cập hoặc từ chối thao tác trả lời hai nhóm câu hỏi khác nhau như thế nào?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Câu 1:** Không. Nó chỉ giữ công việc bàn giao phiếu xác nhận hành chính. Cần kiểm chứng cả nhãn giao diện, quyền thao tác và sự kiện liên thông: thay đổi công việc này không làm đổi trạng thái hay chặn luồng cấp thuốc/chăm sóc. Chỉ ghi một câu phạm vi trong tài liệu mà tích hợp vẫn có tác động là chưa đạt.
2. **Câu 2:** Có thể một dòng còn tạm tính, sai phạm vi hoặc dùng bản đã bị thay thế. Khớp tổng chỉ kiểm tra số học; từng phần vẫn cần căn cứ đúng phiên bản và xác nhận của vai trò có quyền, không ép phần chưa rõ sang một bên để làm đẹp tổng.
3. **Câu 3:** Chứng từ ghi nhận căn cứ phân bổ trong mô phỏng; tiền thực nhận cần sự kiện nhận tiền độc lập, đúng tham chiếu và được đối chiếu. Do đó có thể xác nhận phần bảo lãnh trong bảng phân bổ nhưng tiền nhận từ bên đó vẫn bằng 0.
4. **Câu 4:** `ADMIN_READY` cho biết bộ căn cứ hiện hành đã được người có quyền xác nhận, sẵn sàng chuẩn bị/bàn giao phiếu. `ADMIN_HANDED_OFF` cần bằng chứng nhóm nhận đã tiếp nhận đúng phiếu và phiên bản. Gửi thành công chỉ chứng minh phía gửi đã thực hiện thao tác, chưa đủ chứng minh bên nhận tiếp nhận.
5. **Câu 5:** Nhóm nhận có thể đã dùng bản cũ để tổng hợp. Lần bổ sung giữ nguyên điều họ thực sự nhận, đồng thời cho thấy căn cứ mới và người xác nhận; sửa ngược sẽ làm mất khả năng giải trình. Nếu thay đổi xuất hiện trước tiếp nhận thì kiểm tra lại thay vì bàn giao bản lỗi thời.
6. **Câu 6:** Dấu vết nguồn/phiên bản giúp trả lời bản này được tạo hoặc điều chỉnh từ căn cứ nào, bởi ai và liên quan bản nào. Nhật ký truy cập/từ chối giúp trả lời ai đã thử hoặc thực hiện thao tác gì, lúc nào, với kết quả nào. Cần phân quyền cả hai, vì giữ lịch sử tài chính không đồng nghĩa mọi nhân viên được đọc toàn bộ nhật ký hoặc hồ sơ nguồn.

</details>

## Checklist trước khi xuất bản

- [ ] Nhãn và mô hình dữ liệu xác định rõ đối tượng giữ là công việc/phiếu xác nhận hành chính, không phải thuốc hoặc người bệnh.
- [ ] Bộ kiểm thử chứng minh không có thay đổi trạng thái hay lệnh chặn luồng cấp thuốc/chăm sóc từ `ADMIN_HOLD`.
- [ ] Mọi phiếu có đúng mã lượt, chứng từ nguồn và phiên bản; không suy khoản thu từ số lịch hẹn.
- [ ] Bảng phân bổ có phần chưa xác định riêng và khớp tổng; không tự quy phần chênh lệch cho người bệnh hoặc bên bảo lãnh.
- [ ] Chứng từ bảo lãnh, phân bổ và tiền thực nhận có trạng thái độc lập; không ghi tiền đã nhận từ sự kiện bàn giao.
- [ ] Ca chứng từ lặp/bản cũ đến muộn không cộng tiền hai lần hoặc thay ngược phiên bản hiện hành.
- [ ] Trước khi ghi `ADMIN_READY`, kiểm tra đủ căn cứ, quyền xác nhận; trước bàn giao kiểm tra căn cứ chưa thay đổi.
- [ ] Chỉ ghi `ADMIN_HANDED_OFF` khi có bằng chứng nhóm nhận tiếp nhận đúng phiếu/phiên bản; thay đổi sau đó có lần bổ sung liên kết.
- [ ] Ca hủy sau thu giữ biên nhận gốc, tách phê duyệt điều chỉnh và bằng chứng hoàn; kết quả sửa phiên bản không tự đổi viện phí.
- [ ] Quá hạn chỉ tạo dấu vết và cảnh báo xử lý nội bộ; thao tác không đủ quyền bị từ chối và lưu nhật ký.
- [ ] Nghi trùng hồ sơ cần phê duyệt của con người trước gộp; sau ánh xạ vẫn giữ lịch sử và không đếm lại cùng giao dịch.
- [ ] Vai trò tài chính chỉ thấy mã tham chiếu tối thiểu; bài không chứa dữ liệu thật, tên thuốc, hướng dẫn chẩn đoán/điều trị hay kết luận nghĩa vụ pháp lý.

## Tóm tắt áp dụng

Một mô tả nghiệp vụ rõ phải trả lời được: **đang giữ công việc nào, vì thiếu căn cứ nào, ai làm rõ, theo phiên bản nào và bằng chứng nào cho phép bàn giao phiếu xác nhận**. Trong ca giả lập, 200.000 đồng chưa rõ được để thành một phần riêng; khi có bản thay thế đã được kiểm tra, việc bàn giao chứng từ có thể hoàn tất mà số tiền thực nhận vẫn chỉ là 300.000 đồng.

Giữ tách biệt hàng đợi hành chính với luồng cấp thuốc/chăm sóc là điều kiện xuyên suốt của bài. Mọi trạng thái, phân quyền, nhãn giao diện và báo cáo phải bảo toàn ranh giới đó, đồng thời không biến dữ liệu giả lập thành kết luận về nghĩa vụ pháp lý của bất kỳ bên nào.

## Tài liệu tham khảo

Các quy tắc phân bổ, số tiền, mã trạng thái `ADMIN_*` và mốc rà soát là thiết kế giả lập của bài, không phải quy định bảo hiểm hoặc pháp luật. Các nguồn dưới đây dùng để tra cứu mô hình dữ liệu và lưu vết, không tạo điều kiện tài chính cho việc cấp thuốc/chăm sóc.

1. [HL7 FHIR R4 — Task](https://hl7.org/fhir/R4/task.html): Tra cứu Scope and Usage, tiến trình công việc, bên phụ trách và hàng đợi; giúp tách việc đối chiếu hành chính khỏi đối tượng nghiệp vụ khác. Không sao chép các mã `ADMIN_*` thành mã chuẩn của FHIR.
2. [HL7 FHIR R4 — PaymentReconciliation](https://hl7.org/fhir/R4/paymentreconciliation.html): Tra cứu Scope and Usage và Boundaries and Relationships để phân biệt chi tiết đối chiếu khoản chi trả với phản hồi chấp thuận/ủy quyền; phản hồi `ClaimResponse` không chứng minh tiền đã được thanh toán. Không đồng nhất phiếu xác nhận nội bộ trong ca với một tài nguyên FHIR hoàn chỉnh.
3. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): Tra cứu tác nhân, hoạt động và căn cứ tạo/sửa một phiên bản tài nguyên; hữu ích khi mô tả chuỗi thay thế và tham chiếu đúng phiên bản.
4. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): Tra cứu nhật ký sự kiện phục vụ an toàn, quyết định kiểm soát truy cập và bảo vệ dấu vết; giúp phân biệt lịch sử nguồn dữ liệu với nhật ký thao tác và quyền xem nhật ký.
