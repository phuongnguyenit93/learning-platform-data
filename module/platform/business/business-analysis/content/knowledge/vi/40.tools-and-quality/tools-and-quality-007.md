# Kiểm tra sự nhất quán giữa văn bản, sơ đồ và dữ liệu

## Mục tiêu bài học

Sau bài này, bạn có thể:

- Biến yêu cầu viết bằng lời thành các điều kiện có thể đối chiếu trên sơ đồ và dữ liệu.
- Phát hiện khác biệt về phạm vi, thứ tự xử lý, ngưỡng tiền, trạng thái và cách đo.
- Thiết kế bộ ca kiểm tra để chứng minh một quy tắc được diễn đạt đúng ở nhiều nơi.
- Ghi nhận và xử lý mâu thuẫn mà không tự chọn một tài liệu làm đúng chỉ vì tài liệu đó mới hơn.

Trong công việc Business Analysis, cùng một nghiệp vụ thường xuất hiện trong biên bản khảo sát, đặc tả, BPMN, bảng quyết định DMN, tiêu chí nghiệm thu và dữ liệu vận hành. Bài học thuộc nhóm **Công cụ và chất lượng**, tập trung vào việc giữ nguyên ý nghĩa nghiệp vụ khi chuyển qua các cách biểu diễn này.

## 1. Nhất quán về ý nghĩa, không chỉ giống từ ngữ

Giả sử văn bản ghi: “Giám đốc duyệt từ 20 triệu đồng”, bảng quyết định ghi “lớn hơn 20 triệu đồng”, còn màn hình hiển thị nhãn “Duyệt cấp cao”. Ba nơi có thể trông hợp lý khi đọc riêng, nhưng phiếu đúng 20 triệu đồng chưa có một kết quả thống nhất.

Cần phân biệt bốn dạng kiểm tra:

| Dạng kiểm tra | Câu hỏi cần trả lời | Ví dụ lỗi |
|---|---|---|
| Thuật ngữ và định danh | Các nơi có nói về cùng đối tượng không? | “Ngày duyệt” ở báo cáo thực ra là ngày phân công |
| Cấu trúc và phạm vi | Đã biểu diễn đủ bước, đầu vào và đầu ra chưa? | Sơ đồ không có nhánh trả lại phiếu thiếu chứng từ |
| Ngữ nghĩa nghiệp vụ | Với cùng đầu vào, có ra cùng kết quả và đi đúng thứ tự không? | Chọn cấp duyệt trước khi kiểm tra chứng từ |
| Dữ liệu thực thi và đo lường | Kết quả ghi nhận có tuân thủ quy tắc và đo đúng điều cần đo không? | Lấy thời điểm gửi phiếu để tính thời gian chờ phân công dù phiếu còn thiếu chứng từ |

Nhất quán không đòi hỏi mọi tài liệu đều chứa mọi chi tiết. BPMN thể hiện luồng công việc và trách nhiệm; DMN thể hiện logic quyết định; từ điển dữ liệu mô tả trường dữ liệu; báo cáo tổng hợp kết quả. Mỗi tài liệu phải có đường dẫn truy vết đến phần ý nghĩa mà nó chịu trách nhiệm biểu diễn.

Dữ liệu thực tế cũng không tự động là “sự thật chuẩn” về yêu cầu. Một dòng dữ liệu có thể là bằng chứng hệ thống đang làm sai, dữ liệu cũ, hoặc bản ghi bị thiếu. Phải phân biệt **quy tắc được chấp thuận** và **hành vi đang quan sát**.

## 2. Tình huống xuyên suốt: phân cấp duyệt phiếu chi

### 2.1. Quy tắc được dùng trong bài

Doanh nghiệp xử lý phiếu chi bằng đồng Việt Nam, không có phần lẻ của đồng. Quy tắc đã được chấp thuận:

1. Trước tiên kiểm tra số tiền là **số nguyên dương**.
2. Nếu số tiền không hợp lệ, báo lỗi số tiền; không chọn cấp duyệt.
3. Nếu số tiền hợp lệ nhưng thiếu chứng từ, trả lại để bổ sung; chưa chọn cấp duyệt.
4. Nếu số tiền hợp lệ và đủ chứng từ:
   - Dưới 20.000.000 đồng: trưởng bộ phận duyệt.
   - Từ 20.000.000 đồng: giám đốc duyệt.

Trong ví dụ này, “đủ chứng từ” là kết quả kiểm tra đã được xác định rõ, nhận một trong hai giá trị có/không. Không suy ra “đủ” chỉ từ việc có ít nhất một tệp đính kèm. Các loại chứng từ bắt buộc và cách xác minh chúng phải được quy định riêng nếu đưa vào hệ thống thật.

Bốn kết quả xử lý được chuẩn hóa:

| Mã kết quả | Ý nghĩa | Có chọn người/cấp duyệt không? |
|---|---|---|
| `INVALID_AMOUNT` | Số tiền không phải số nguyên dương | Không |
| `RETURN_FOR_DOCUMENTS` | Số tiền hợp lệ, thiếu chứng từ | Không |
| `ROUTE_DEPARTMENT_HEAD` | Đủ điều kiện, chuyển trưởng bộ phận | Có |
| `ROUTE_DIRECTOR` | Đủ điều kiện, chuyển giám đốc | Có |

“Chuyển cấp duyệt” không có nghĩa là “đã được duyệt chi”. Sau bước phân công còn có thể có hành động duyệt hoặc từ chối. Bài này kiểm tra đến **kết quả phân luồng ban đầu**, không mô tả toàn bộ vòng đời thanh toán.

### 2.2. Tách câu chữ thành các mệnh đề nhỏ

Thay vì đối chiếu cả đoạn văn với một sơ đồ dài, hãy gắn mã cho từng nghĩa vụ:

| Mã | Mệnh đề có thể kiểm tra | Bằng chứng cần thấy |
|---|---|---|
| R01 | Số tiền phải là số nguyên dương | Trường tiền có miền giá trị; ca 0, âm và có phần lẻ bị báo lỗi |
| R02 | Kiểm tra tiền trước kiểm tra chứng từ và chọn cấp | Sơ đồ đặt kiểm tra tiền trước các bước còn lại |
| R03 | Hợp lệ nhưng thiếu chứng từ thì trả bổ sung | Nhánh trả lại kết thúc lượt phân luồng; cấp duyệt để trống |
| R04 | Hợp lệ, đủ chứng từ, tiền < 20.000.000 thì chọn trưởng bộ phận | Điều kiện ở bảng quyết định và ca biên khớp |
| R05 | Hợp lệ, đủ chứng từ, tiền ≥ 20.000.000 thì chọn giám đốc | Phiếu đúng 20.000.000 không bị rơi vào cấp thấp |
| M01 | Đo thời gian chờ phân công và tỷ lệ sai cấp theo định nghĩa chung | Trường thời gian, quần thể tính, công thức và thời điểm chốt dữ liệu rõ ràng |

R02 là yêu cầu về **thứ tự**, không thể kiểm chứng chỉ bằng việc thấy sơ đồ có đủ ba ô “kiểm tra tiền”, “kiểm tra chứng từ” và “chọn cấp”.

## 3. Tạo một bộ biểu diễn chuẩn để đối chiếu

### 3.1. Sơ đồ luồng phải bảo vệ điều kiện đi trước

Sơ đồ logic sau minh họa thứ tự cần có. Đây là sơ đồ Mermaid để đọc nhanh, không phải tệp BPMN có thể nhập trực tiếp vào công cụ mô hình hóa.

```mermaid
flowchart TD
    A["Nhận phiếu"] --> B{"Số tiền là số nguyên dương?"}
    B -->|Không| C["Báo lỗi số tiền; không chọn cấp"]
    B -->|Có| D{"Đủ chứng từ?"}
    D -->|Không| E["Trả lại bổ sung; không chọn cấp"]
    D -->|Có| F{"Số tiền dưới 20.000.000 đồng?"}
    F -->|Có| G["Chuyển trưởng bộ phận"]
    F -->|Không: từ 20.000.000| H["Chuyển giám đốc"]
    C --> I["Kết thúc lượt phân luồng"]
    E --> I
    G --> I
    H --> I
```

Khi chuyển ý này sang BPMN:

- Biểu diễn các bước kiểm tra và nhánh loại trừ nhau một cách rõ ràng.
- Chỉ cho phép đi đến bước chọn cấp sau khi cả điều kiện tiền và chứng từ đều đạt.
- Nhánh báo lỗi và nhánh trả bổ sung không được chạy tiếp đến tác vụ duyệt trong cùng lượt.
- Ghi đúng vai trò chịu trách nhiệm ở các lane hoặc trong mô tả công việc.
- Nếu thêm vòng bổ sung rồi gửi lại, phải chỉ rõ điểm kiểm tra lại. Không mặc định dùng kết quả kiểm tra từ phiên bản phiếu cũ.

Một mô hình có đường nối đẹp nhưng cho phép nhánh “thiếu chứng từ” đi thẳng vào “giám đốc duyệt” vẫn sai nghiệp vụ.

### 3.2. Bảng quyết định phải phủ hết miền áp dụng

Bảng sau là biểu diễn chuẩn hóa để kiểm tra logic. Khi triển khai bằng DMN, có thể tách kiểm tra hợp lệ và quyết định cấp duyệt thành các quyết định liên quan; kết quả tổng thể vẫn phải tuân thủ bảng này.

| Quy tắc | Tiền hợp lệ? | Chứng từ | Khoảng tiền | Kết quả |
|---|---|---|---|---|
| D01 | Không | Không đánh giá tiếp | Không áp dụng | `INVALID_AMOUNT` |
| D02 | Có | Thiếu | Bất kỳ số nguyên dương | `RETURN_FOR_DOCUMENTS` |
| D03 | Có | Đủ | < 20.000.000 | `ROUTE_DEPARTMENT_HEAD` |
| D04 | Có | Đủ | ≥ 20.000.000 | `ROUTE_DIRECTOR` |

“Không đánh giá tiếp” khác “thiếu chứng từ”. Phiếu có tiền không hợp lệ và đồng thời thiếu chứng từ vẫn nhận kết quả D01 trong lượt này vì kiểm tra tiền được ưu tiên.

Các hàng được thiết kế để mỗi bộ đầu vào thuộc miền đã định chỉ khớp một kết quả. Nếu dùng bảng DMN với hit policy **Unique**, cần kiểm tra không có hàng chồng lấn và không có khoảng trống. Không dùng thứ tự hàng để che việc cùng một phiếu khớp nhiều kết quả vốn phải loại trừ nhau.

Đặc biệt, bảng quyết định cuối cùng chỉ chứa hai hàng cấp duyệt cũng có thể hợp lệ nếu có tiền điều kiện rõ ràng: “chỉ gọi khi tiền hợp lệ và đủ chứng từ”. Khi đó phải kiểm tra cả nơi gọi bảng. Một bảng đúng không cứu được một luồng gọi sai thời điểm.

### 3.3. Từ điển dữ liệu phải giữ nguyên đơn vị và ý nghĩa

| Trường | Ý nghĩa trong bài | Ràng buộc đối chiếu |
|---|---|---|
| `amount_vnd` | Giá trị tiền yêu cầu, đơn vị đồng | Phải xác thực là số nguyên dương trước khi chọn cấp |
| `documents_complete` | Kết quả kiểm tra đủ bộ chứng từ | Có/không; không thay bằng số tệp |
| `request_id` | Mã phiếu | Phân biệt các phiếu |
| `routing_attempt_id` | Mã lượt xử lý phân luồng của một phiên bản phiếu | Phân biệt gửi lại với trùng bản ghi |
| `request_version` | Phiên bản nội dung phiếu dùng khi quyết định | Nối đúng tiền và chứng từ tại lúc phân luồng |
| `rule_version` | Phiên bản quy tắc được áp dụng | Không đánh giá bản ghi lịch sử bằng ngưỡng không áp dụng lúc đó |
| `ready_at` | Lúc xác nhận phiếu hợp lệ và đủ chứng từ | Mốc bắt đầu chờ phân công |
| `routed_at` | Lần phân công cấp duyệt đầu tiên của lượt | Mốc kết thúc chờ phân công, kể cả khi phân sai cấp |
| `actual_level` | Cấp đã thực sự được phân công | Trưởng bộ phận/giám đốc; để trống nếu chưa phân công |

Giá trị hiển thị “20 triệu” không được so trực tiếp với trường lưu đơn vị đồng nếu chưa chuyển đơn vị. `20`, `20.000` và `20.000.000` có thể mang ba nghĩa khác nhau tùy quy ước. Cần ghi rõ kiểu dữ liệu, đơn vị và cách nhập, không đoán từ dấu phân cách.

Dữ liệu đầu vào sai định dạng phải được kiểm tra trước khi chuyển sang kiểu tiền nghiệp vụ. Không tự làm tròn 0,5 đồng thành 1 đồng để vượt qua kiểm tra số nguyên. Trong dữ liệu tích hợp thật, giá trị chứng từ chưa biết cũng không được âm thầm đổi thành “đủ”.

## 4. Quy trình kiểm tra nhất quán theo sáu bước

### Bước 1: Chốt bộ tài liệu và phạm vi

Ghi rõ phiên bản văn bản, mô hình, bảng quyết định, dữ liệu trích xuất và thời điểm chốt. Chọn cùng một phạm vi, ví dụ “phân luồng ban đầu của phiếu chi nội bộ, đơn vị VND”.

Nếu văn bản đã đổi ngưỡng nhưng sơ đồ đang là phiên bản cũ được lưu để tham khảo, đó là vấn đề quản lý phiên bản, chưa đủ bằng chứng hệ thống hiện tại làm sai. Cần xác định bản nào thực sự được sử dụng.

### Bước 2: Chuẩn hóa thuật ngữ và điều kiện

Lập danh sách các từ có thể bị dùng lẫn:

- “Gửi phiếu” khác “đủ điều kiện vào hàng chờ duyệt”.
- “Phân công” khác “được phê duyệt”.
- “Có chứng từ” khác “đủ chứng từ”.
- “Từ 20 triệu” tương đương ≥ 20.000.000, không tương đương > 20.000.000.
- “Phiếu” khác “lượt gửi lại của phiếu”.

Mỗi thuật ngữ cần một nghĩa trong phạm vi bài toán và có trường dữ liệu hoặc sự kiện tương ứng nếu cần đo.

### Bước 3: Lập ma trận truy vết hai chiều

| Mệnh đề | Văn bản | Sơ đồ | Quyết định/dữ liệu | Ca kiểm tra |
|---|---|---|---|---|
| R01–R02 | Điều kiện tiền và thứ tự | Cổng kiểm tra tiền đầu tiên | Kiểm tra hợp lệ trước D02–D04 | Tiền bằng 0 và thiếu chứng từ |
| R03 | Trả bổ sung trước chọn cấp | Nhánh thiếu chứng từ kết thúc lượt | D02; cấp duyệt rỗng | 25.000.000, thiếu chứng từ |
| R04 | Dưới 20 triệu | Nhánh đến trưởng bộ phận | D03 | 19.999.999, đủ chứng từ |
| R05 | Từ 20 triệu | Nhánh đến giám đốc | D04 | 20.000.000, đủ chứng từ |
| M01 | Định nghĩa chỉ số | Điểm vào hàng chờ, điểm phân công | `ready_at`, `routed_at`, `actual_level` | Chưa phân công và phân sai cấp |

Kiểm tra chiều ngược lại: mỗi nhánh sơ đồ, hàng quyết định và trạng thái dữ liệu có được giải thích bởi yêu cầu nào không? Nếu xuất hiện “tự duyệt khi dưới 5 triệu” mà không có yêu cầu được chấp thuận, đó là một quy tắc phát sinh cần làm rõ.

Ma trận không phải bằng chứng đúng chỉ vì mọi ô đã được điền. Phải chạy các ca cụ thể qua từng biểu diễn.

### Bước 4: Dùng cùng đầu vào, so cùng đầu ra

Một bộ kiểm tra tối thiểu cần phủ:

| Đầu vào | Chứng từ | Kết quả mong đợi | Điều cần chứng minh |
|---|---|---|---|
| Rỗng, chữ, -1, 0 hoặc 0,5 đồng | Bất kỳ | `INVALID_AMOUNT` | Không bỏ qua xác thực tiền |
| 0 đồng | Thiếu | `INVALID_AMOUNT` | Lỗi tiền được xử lý trước thiếu chứng từ |
| 1 đồng | Đủ | Trưởng bộ phận | Cận dưới của số nguyên dương |
| 19.999.999 đồng | Đủ | Trưởng bộ phận | Ngay dưới ngưỡng |
| 20.000.000 đồng | Đủ | Giám đốc | Đúng ngưỡng |
| 20.000.001 đồng | Đủ | Giám đốc | Ngay trên ngưỡng |
| 25.000.000 đồng | Thiếu | Trả bổ sung, chưa chọn cấp | Chứng từ được kiểm tra trước cấp duyệt |

Có thể viết một hàm tham chiếu đơn giản để sinh kết quả mong đợi:

```text
phan_luong(tien, du_chung_tu):
    neu tien khong phai so nguyen duong:
        tra INVALID_AMOUNT
    neu du_chung_tu = khong:
        tra RETURN_FOR_DOCUMENTS
    neu tien < 20_000_000:
        tra ROUTE_DEPARTMENT_HEAD
    tra ROUTE_DIRECTOR
```

Đây là mã giả, không phải chương trình xử lý mọi kiểu dữ liệu đầu vào. Khi hiện thực, phải xác định cách phân tích giá trị tiền và cách xử lý trường chứng từ ngoài miền có/không.

Với mỗi ca, lần lượt đọc kết quả từ văn bản, đi theo sơ đồ, tra bảng quyết định và so với dữ liệu thực thi. Không sinh kết quả mong đợi bằng chính đoạn logic đang bị kiểm tra vì có thể lặp lại cùng một lỗi.

### Bước 5: Đối chiếu cả trạng thái và lịch sử

Một bản ghi cuối cùng ghi “đã trả bổ sung” không chứng minh hệ thống chưa từng chọn giám đốc trước đó. Muốn kiểm tra thứ tự, cần nhật ký sự kiện hoặc dấu thời gian đủ để xác nhận:

1. Kiểm tra tiền.
2. Nếu hợp lệ, kiểm tra chứng từ.
3. Nếu đủ, phân công cấp duyệt.

Khi dữ liệu không đủ chứng minh, kết luận là **chưa đủ bằng chứng**, không phải “đạt”. Đồng thời kiểm tra dữ liệu thuộc đúng phiên bản phiếu, tránh so số tiền đã sửa với cấp được chọn từ lần gửi trước.

Nếu phát hiện bản ghi trùng, phải xác định khóa duy nhất trước khi đếm. Một sự kiện phân công được lưu hai lần không được tính thành hai lượt phân công.

### Bước 6: Ghi mâu thuẫn và đóng lại bằng kiểm tra hồi quy

Một phát hiện tốt có:

- Mã quy tắc bị ảnh hưởng.
- Hai hoặc nhiều nguồn đang mâu thuẫn, kèm phiên bản.
- Đầu vào tối thiểu tái hiện được khác biệt.
- Kết quả mong đợi, kết quả quan sát và tác động.
- Người có thẩm quyền xác nhận quy tắc, người sửa từng hiện vật.
- Ca kiểm tra cần chạy lại để chứng minh đã sửa.

Không tự sửa tất cả nguồn theo một dòng dữ liệu bất thường. Trước hết xác nhận yêu cầu đang có hiệu lực với người sở hữu nghiệp vụ. Sau đó cập nhật các biểu diễn liên quan cùng với tiêu chí nghiệm thu và bộ kiểm tra, giữ lại bằng chứng thay đổi.

## 5. Đo đúng thời gian chờ và tỷ lệ sai cấp

### 5.1. Đặt tên chỉ số theo đúng khoảng thời gian

Trong bài này, chỉ số là **thời gian chờ phân công cấp duyệt**, không phải thời gian từ gửi phiếu đến được duyệt.

Với một lượt hợp lệ, đủ chứng từ và đã phân công:

```text
thoi_gian_cho = routed_at - ready_at
```

Quy ước dùng thời gian thực trôi qua, tính bằng phút; các mốc cùng múi giờ. Nếu doanh nghiệp muốn chỉ tính giờ làm việc, phải có lịch làm việc, ngày nghỉ và một định nghĩa khác được chấp thuận.

Các trường hợp cần tách riêng:

- Chưa phân công: chưa có thời gian chờ hoàn tất; báo tuổi chờ tại thời điểm chốt.
- Tiền không hợp lệ hoặc thiếu chứng từ: chưa vào quần thể đủ điều kiện chờ phân công.
- `routed_at < ready_at`: có bất thường dữ liệu hoặc thứ tự xử lý; không đổi thành 0 để làm đẹp báo cáo.
- Thiếu mốc thời gian: báo thiếu dữ liệu, không tự coi là chờ 0 phút.

Chỉ báo trung bình của các lượt đã phân công có thể che các lượt đang chờ lâu. Vì vậy cần hiển thị cả số lượt còn chờ và tuổi chờ của chúng.

### 5.2. Chốt mẫu số trước khi tính tỷ lệ sai cấp

Quy ước trong bài:

```text
ty_le_sai_cap =
    so luot hop le, du chung tu, da phan cong nhung sai cap
    / so luot hop le, du chung tu, da phan cong
    × 100%
```

So cấp thực tế với cấp mong đợi tính từ **số tiền của phiên bản phiếu tại lượt phân công**. Dùng lần phân công đầu tiên để không che sai sót ban đầu bằng việc sửa lại sau đó.

Phiếu chưa đủ điều kiện nhưng vẫn bị phân công là **vi phạm điều kiện phân luồng**. Báo riêng thay vì gộp tùy tiện vào tỷ lệ sai cấp. Nếu mẫu số bằng 0, kết quả là “chưa có lượt đủ điều kiện để tính”, không phải 0%.

Hai báo cáo chỉ có thể so sánh khi cùng định nghĩa về lượt, thời gian, phiên bản quy tắc, mẫu số và cách khử trùng.

## 6. Bài thực hành: phát hiện lệch nghĩa giữa ba nguồn

### 6.1. Đề bài

Dùng quy tắc đã chấp thuận ở mục 2. Các tài liệu và dữ liệu dưới đây là giả lập.

**Nguồn A: văn bản đã chấp thuận**

Tiền phải là số nguyên dương; tiền hợp lệ nhưng thiếu chứng từ thì trả bổ sung trước khi chọn cấp. Đủ điều kiện thì dưới 20.000.000 đồng chuyển trưởng bộ phận, từ 20.000.000 đồng chuyển giám đốc.

**Nguồn B: bản nháp sơ đồ**

```text
Nhận phiếu
→ Kiểm tra tiền là số nguyên dương
→ Nếu sai: báo lỗi và kết thúc
→ Nếu đúng: chọn cấp theo bảng C
→ Phân công cấp đã chọn
→ Kiểm tra đủ chứng từ
→ Nếu thiếu: trả bổ sung và kết thúc
→ Nếu đủ: kết thúc lượt
```

**Nguồn C: bản nháp bảng quyết định cấp duyệt**

Bảng này chỉ nhằm chọn cấp cho phiếu đã hợp lệ và đủ chứng từ:

| Điều kiện tiền | Cấp được chọn |
|---|---|
| ≤ 20.000.000 đồng | Trưởng bộ phận |
| > 20.000.000 đồng | Giám đốc |

**Dữ liệu quan sát**

Mỗi dòng là một lượt riêng, không có bản ghi trùng. Toàn bộ thời gian trong cùng ngày, cùng múi giờ; chốt báo cáo lúc **09:40**. Số tiền và chứng từ không đổi trong từng lượt. Dấu “—” nghĩa là không có mốc hoặc không có cấp được phân công, không phải số 0.

| Lượt | Tiền (đồng) | Đủ chứng từ? | `ready_at` | `routed_at` | Cấp thực tế / kết quả quan sát |
|---|---:|---|---|---|---|
| P01 | 0 | Có | — | — | Báo lỗi số tiền |
| P02 | 19.999.999 | Có | 09:00 | 09:04 | Trưởng bộ phận |
| P03 | 20.000.000 | Có | 09:05 | 09:11 | Trưởng bộ phận |
| P04 | 25.000.000 | Không | — | 09:13 | Giám đốc |
| P05 | 18.000.000 | Không | — | — | Trả bổ sung |
| P06 | 20.000.001 | Có | 09:20 | 09:28 | Giám đốc |
| P07 | 10.000.000 | Có | 09:25 | — | Chưa phân công |

Nhiệm vụ:

1. Chỉ ra mâu thuẫn giữa A, B và C, kèm mã R01–R05 liên quan.
2. Sửa thứ tự sơ đồ B và điều kiện bảng C bằng mô tả ngắn.
3. Lập kết quả mong đợi cho P01–P07; phân biệt sai cấp, vi phạm điều kiện và còn chờ.
4. Tính thời gian chờ phân công trung bình của các lượt đủ điều kiện đã được phân công.
5. Tính tỷ lệ sai cấp theo mẫu số ở mục 5; báo riêng số lượt vi phạm điều kiện phân luồng và tình trạng còn chờ.
6. Viết một phát hiện có đầu vào tái hiện và một tiêu chí nghiệm thu cho lỗi tại ngưỡng 20 triệu đồng.

Hãy làm trước khi đọc phần tự đối chiếu.

### 6.2. Tự đối chiếu

**Mâu thuẫn ở hiện vật**

- B vi phạm R03 và tiền điều kiện sử dụng bảng C: chọn và phân công cấp trước khi kiểm tra chứng từ. B vẫn có kiểm tra tiền trước, nên không nên quy kết bản nháp này bỏ qua R01 hoặc R02.
- C vi phạm R04–R05 tại đúng 20.000.000 đồng. Quy tắc phải là < 20.000.000 cho trưởng bộ phận và ≥ 20.000.000 cho giám đốc.
- Chỉ sửa C chưa đủ. B vẫn có thể phân công phiếu thiếu chứng từ dù chọn đúng cấp theo tiền.

**Kết quả theo từng lượt**

| Lượt | Kết quả đúng theo A | Đánh giá quan sát |
|---|---|---|
| P01 | `INVALID_AMOUNT` | Khớp kết quả; riêng trạng thái cuối chưa chứng minh mọi thứ tự nội bộ |
| P02 | Trưởng bộ phận | Đúng cấp; chờ 4 phút |
| P03 | Giám đốc | Sai cấp; chờ 6 phút |
| P04 | Trả bổ sung, không phân công | Vi phạm điều kiện phân luồng; không thuộc mẫu tính thời gian chờ đủ điều kiện |
| P05 | Trả bổ sung, không phân công | Khớp kết quả; muốn chứng minh chưa từng chọn cấp cần lịch sử |
| P06 | Giám đốc | Đúng cấp; chờ 8 phút |
| P07 | Trưởng bộ phận khi được phân công | Còn chờ; chưa kết luận sai cấp |

Có bốn lượt đủ điều kiện: P02, P03, P06 và P07. Trong đó ba lượt đã phân công và một lượt còn chờ.

```text
Thời gian chờ trung bình = (4 + 6 + 8) / 3 = 6 phút

Tỷ lệ sai cấp = 1 / 3 × 100% ≈ 33,33%

Vi phạm điều kiện phân luồng = 1 lượt: P04

Còn chờ tại 09:40 = 1 lượt: P07
Tuổi chờ của P07 = 09:40 - 09:25 = 15 phút
```

P03 vẫn thuộc phép tính thời gian chờ vì đã được phân công lần đầu, dù phân sai cấp. P04 không có thời điểm đủ điều kiện và không được lấy 09:13 trừ một mốc tự đoán. P07 không được gán 0 phút hoặc tính như một lượt đã hoàn tất.

**Ví dụ phát hiện**

> CQ-01: Bảng C dùng “≤ 20.000.000” cho trưởng bộ phận, mâu thuẫn R05 trong nguồn A. Với phiếu hợp lệ, đủ chứng từ và tiền đúng 20.000.000 đồng, bảng C trả trưởng bộ phận thay vì giám đốc. P03 là bằng chứng quan sát phù hợp với dạng sai này, nhưng chưa đủ để khẳng định bảng C là nguyên nhân kỹ thuật. Cần sửa biên và kiểm tra lại nơi gọi quyết định.

**Ví dụ tiêu chí nghiệm thu**

```text
Cho một lượt phiếu có số tiền 20.000.000 đồng,
và kết quả xác thực tiền là hợp lệ,
và chứng từ được xác nhận đầy đủ,
khi phân luồng theo quy tắc đang có hiệu lực,
thì cấp được phân công là giám đốc,
không phải trưởng bộ phận.
```

Bổ sung ca 19.999.999 và 20.000.001 đồng để kiểm tra hai phía của ngưỡng; bổ sung ca thiếu chứng từ để chắc chắn sửa bảng không làm mất điều kiện đi trước.

## 7. Checklist trước khi bàn giao

- [ ] Văn bản, sơ đồ, quyết định và dữ liệu đang thuộc cùng phạm vi và phiên bản áp dụng.
- [ ] Vai trò, trạng thái, đơn vị tiền và các mốc thời gian có một nghĩa rõ ràng.
- [ ] Kiểm tra tiền chạy trước; thiếu chứng từ không dẫn đến chọn cấp.
- [ ] Bảng quyết định không hở và không chồng lấn trong miền đầu vào đã định.
- [ ] Các giá trị ngay dưới, đúng và ngay trên ngưỡng đã được đối chiếu.
- [ ] Ca kiểm tra có cả kết quả cuối và bằng chứng thứ tự khi yêu cầu đòi hỏi.
- [ ] Khóa lượt xử lý và phiên bản phiếu đủ để tránh đếm trùng hoặc so nhầm.
- [ ] Chỉ số có mẫu số, mốc bắt đầu, mốc kết thúc và thời điểm chốt rõ ràng.
- [ ] Phiếu còn chờ, thiếu dữ liệu và vi phạm điều kiện được báo riêng.
- [ ] Mỗi mâu thuẫn có người xác nhận, hiện vật cần sửa và ca kiểm tra hồi quy.

Điểm cốt lõi: dùng cùng một bộ đầu vào và cùng một quy tắc đã chấp thuận để kiểm tra từng cách biểu diễn. Khi câu chữ, luồng xử lý và dữ liệu không khớp, BA cần chỉ ra chính xác chúng khác nhau ở đâu, khác biệt gây hệ quả gì và bằng chứng nào xác nhận việc sửa đã có hiệu lực.
