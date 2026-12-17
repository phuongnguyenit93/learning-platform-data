# Xử lý nhãn cũ và nhãn mới cùng được quét sau khi đổi mã

> **Trọng tâm bài học:** Phân tích các lượt quét nhãn cũ và nhãn mới để nhận diện đúng một kiện vật lý trong từng nghĩa vụ bàn giao hoặc lần giao. **Nguyên tắc cốt lõi:** Giữ nguyên mã quét và bằng chứng gốc, chỉ công nhận mỗi tác động hợp lệ một lần; quan hệ thay nhãn không tự cấp quyền chuyển trạng thái, chuyển trách nhiệm hoặc tăng tiền thu hộ.

## Mục tiêu học tập

- Phân biệt gửi lại cùng sự kiện, hai nhãn trong cùng nghĩa vụ và các thao tác hợp lệ khác nhau của cùng kiện.
- Thiết lập hồ sơ đổi nhãn với định danh kiện ổn định, quyền xác nhận, mốc hiệu lực và phạm vi dùng nhãn cũ.
- Phân loại lượt quét thành chấp nhận, quan sát bổ sung, chỉ ghi lịch sử, chặn tác động hoặc chờ đối chiếu dựa trên bằng chứng.
- Thiết kế quy tắc và tiêu chí nghiệm thu khi hai nhãn được quét đồng thời, sự kiện đến sai thứ tự hoặc thiết bị mất kết nối.
- Tính số kiện giao hợp lệ và chênh lệch COD mà không nhân đôi theo số nhãn hoặc số lượt gửi lại.

Một kiện hàng đã được đổi nhãn tại kho. Nhân viên nhận hàng quét nhãn mới, nhưng thiết bị của người bàn giao vẫn gửi lên một lượt quét nhãn cũ. Nếu hệ thống coi hai mã là hai kiện khác nhau, bảng kê có thể thừa hàng. Nếu hệ thống loại mọi lượt quét nhãn cũ, một bàn giao thực sự có thể mất bằng chứng. Nếu cả hai lượt quét đều làm tăng số lượng, cùng một kiện có thể bị ghi nhận nhận kho hoặc giao thành công hai lần.

Bài học này tập trung vào cách phân tích nghiệp vụ khi **hai nhãn của cùng một kiện vật lý cùng xuất hiện trong nhật ký quét sau một lần đổi mã được phép**. Mục tiêu không phải làm mã cũ biến mất, mà là giữ một dòng theo dõi liên tục, ghi đúng số kiện, đúng trách nhiệm và không nhân đôi tác động trạng thái hoặc tiền thu hộ.

Các mã, thời điểm và ngưỡng trong ví dụ dưới đây là dữ liệu giả định để luyện phân tích, không phải quy định chung của mọi doanh nghiệp. Phạm vi là hàng hóa thông thường, đổi nhãn minh bạch theo quyền được giao; không bao gồm thay đổi nhãn nhằm che giấu nguồn gốc, né kiểm soát hoặc chuyển hướng hàng trái phép.

## 1. Nhận diện đúng đối tượng trước khi xử lý mã

### 1.1. Đơn hàng, kiện hàng, vận đơn và lần giao không đồng nhất

| Đối tượng | Ý nghĩa trong bài toán | Điều không được suy ra chỉ từ việc đổi nhãn |
|---|---|---|
| Đơn hàng | Yêu cầu thương mại gồm các mặt hàng và nghĩa vụ giao nhận | Đổi nhãn không tạo thêm một đơn hàng |
| Kiện hàng | Đơn vị hàng vật lý được đóng gói và kiểm đếm | Hai nhãn không đương nhiên có nghĩa là hai kiện |
| Vận đơn | Hồ sơ hoặc mã tham chiếu cho dịch vụ vận chuyển, theo mô hình của doanh nghiệp | Không mặc định quan hệ một vận đơn luôn bằng một kiện |
| Lần giao | Một lần thực hiện giao cho người nhận, có kết quả và bằng chứng riêng | Quét lại một nhãn không tự tạo thêm lần giao |
| Nhãn | Vật mang mã và thông tin nhận diện; có thể bị hỏng hoặc được thay thế | Nhãn mới không phải bằng chứng rằng một kiện mới đã xuất hiện |
| Sự kiện quét | Một quan sát: ai, ở đâu, lúc nào, dùng mã nào, phục vụ thao tác gì | Quét được mã không đồng nghĩa đã hoàn thành một bàn giao hoặc thu tiền |

Ví dụ: đơn `DH-730` có hai kiện `K-730-1` và `K-730-2`; cùng được quản lý dưới hồ sơ vận chuyển `VD-730`. Kiện `K-730-1` đổi từ nhãn `CU-101` sang `MOI-501`. Số kiện của đơn vẫn là hai. Trong dữ liệu, `K-730-1` là định danh kiện ổn định; `CU-101` và `MOI-501` là hai mã nhãn có quan hệ lịch sử với kiện đó.

Nếu doanh nghiệp còn đổi cả mã vận đơn, yêu cầu phải tách rõ hai thay đổi: quan hệ nhãn với kiện và quan hệ hồ sơ vận chuyển cũ với hồ sơ thay thế. Không dùng việc đổi nhãn để mặc nhiên hủy vận đơn cũ, mở lại đơn hàng hoặc đặt lại số tiền COD.

### 1.2. Bốn tình huống dễ bị gọi chung là “quét trùng”

1. **Gửi lại cùng sự kiện:** thiết bị chưa nhận được phản hồi nên gửi lại cùng mã sự kiện. Không có quan sát mới.
2. **Quét hai nhãn cho cùng một thao tác:** hai nhân viên quét `CU-101` và `MOI-501` khi nhận cùng kiện vào cùng một đợt bàn giao. Có hai quan sát, nhưng chỉ một nghĩa vụ nhận kiện.
3. **Quét cùng kiện ở hai bước hợp lệ:** nhận kho rồi xuất kho. Đây không phải trùng tác động, dù dùng cùng nhãn hoặc hai nhãn khác nhau.
4. **Xung đột nhận diện:** nhãn cũ đang trỏ tới kiện A nhưng nhãn mới lại được gắn trong hồ sơ của kiện B. Không được tự gộp thành một kiện.

Vì vậy, câu hỏi đầu tiên không phải “mã này đã được quét chưa?”, mà là: **mã này nhận diện đối tượng nào, sự kiện thuộc thao tác nào, và thao tác đó đã được ghi nhận chưa?**

## 2. Thiết lập quan hệ nhãn cũ – nhãn mới có kiểm soát

### 2.1. Hồ sơ đổi nhãn phải giải thích được quyết định

Một bản ghi đổi nhãn tối thiểu cần thể hiện được các nội dung sau, dù chúng được lưu ở một hay nhiều hệ thống:

| Nhóm thông tin | Dữ liệu cần làm rõ | Mục đích vận hành |
|---|---|---|
| Nhận diện | Mã kiện ổn định; nhãn cũ; nhãn mới; hồ sơ vận chuyển liên quan | Truy lại đúng kiện, không tạo hàng “ảo” |
| Quyết định | Mã yêu cầu đổi nhãn; lý do; người thực hiện; người phê duyệt khi cần | Xác định đổi mã có được phép hay không |
| Thời gian | Thời điểm có hiệu lực; thời điểm ghi nhận; quy tắc xử lý sự kiện đến muộn | Phân biệt sự kiện xảy ra trước và sau khi đổi nhãn |
| Phạm vi | Kho, công đoạn, tuyến hoặc ca được phép dùng nhãn cũ; hạn kết thúc nếu có | Tránh một cơ chế chuyển tiếp bị áp dụng vô thời hạn |
| Bằng chứng | Tham chiếu kiểm đếm, ảnh nhãn/kiện nếu quy trình yêu cầu, chứng từ hoặc xác nhận tại điểm đổi nhãn | Đối chiếu khi nhãn và hàng không khớp |
| Hậu xử lý | Kết quả vô hiệu hóa nhãn cũ; nơi còn bản in; trạng thái đồng bộ thiết bị | Cho biết nhãn cũ còn có thể xuất hiện ở đâu |

Không phải mọi ca đổi nhãn đều cần hai cấp duyệt. BA cần chốt quyền tương ứng với rủi ro thực tế, chẳng hạn nhân viên được in lại nhãn cùng mã, nhưng đổi sang mã khác cần một vai trò được phân quyền xác nhận quan hệ thay thế. Không yêu cầu thao tác vượt quyền để “cho hàng chạy trước”.

### 2.2. Tách ba loại trạng thái

- **Trạng thái nhãn:** đang dùng chính thức, đã được thay thế, bị thu hồi do sai, hoặc chờ xác minh.
- **Trạng thái quan hệ mã:** quan hệ đã xác nhận, chưa đồng bộ đến điểm sử dụng, hoặc có xung đột.
- **Trạng thái kiện:** đã đóng gói, đã nhận kho, đang trung chuyển, đang giao, giao thành công, hoàn hàng… theo mô hình doanh nghiệp.

Nhãn cũ ở trạng thái “đã thay thế” không có nghĩa kiện bị hủy. Nhãn mới ở trạng thái “đang dùng” không có nghĩa kiện đã đến kho nhận. Một sự kiện đổi nhãn thường chỉ cập nhật nhận diện; chỉ chuyển trạng thái vận hành nếu quy trình có quy tắc riêng và đủ bằng chứng cho thao tác đó.

### 2.3. Những nguyên tắc không được phá vỡ

- Mỗi lần đổi nhãn phải xác định được kiện gốc và người có quyền thực hiện.
- Tại một thời điểm hiệu lực, trong phạm vi nhận diện đã quy định, một mã nhãn không được đồng thời nhận diện hai kiện đang lưu thông khác nhau.
- Việc thay thế nhãn không làm tăng số kiện, số lần giao, khối lượng thực tế hoặc khoản phải thu.
- Nhật ký giữ mã thực sự đã được quét. Không sửa tất cả lượt quét `CU-101` thành `MOI-501` rồi mất dấu lịch sử.
- Có thể tra cứu kiện bằng nhãn cũ nhưng **quyền tra cứu khác quyền thực hiện một thao tác mới** bằng nhãn cũ.
- Sau nhiều lần thay nhãn, chẳng hạn A → B → C, tra cứu A vẫn phải tìm được đúng kiện và chuỗi thay thế; không được có vòng A → B → A.
- Không tái cấp phát ngay mã nhãn cũ cho kiện khác trong khoảng còn có thể nhận sự kiện đến muộn hoặc cần đối soát. Nếu doanh nghiệp có tái sử dụng mã, phải có quy tắc phạm vi và thời kỳ đủ phân biệt; nếu không phân biệt chắc chắn thì chuyển ngoại lệ, không đoán.

Quan hệ nhãn có thể được biểu diễn đơn giản như sau:

```text
Kiện K-730-1
  CU-101  : nhãn trước đó, đã thay thế
  MOI-501 : nhãn chính thức từ 09:10
  đổi nhãn: DN-008, được xác nhận tại Kho A

Đơn DH-730 vẫn có: K-730-1 và K-730-2
```

## 3. Chốt chính sách nhãn cũ sau thời điểm đổi mã

Không có một câu “mã cũ luôn hợp lệ” hoặc “mã cũ luôn bị chặn” phù hợp cho tất cả quy trình. Cần tách chính sách theo thao tác và bằng chứng.

### 3.1. Ba lựa chọn cần phân biệt

| Chính sách | Khi quét nhãn cũ để thực hiện thao tác mới | Trường hợp có thể phù hợp |
|---|---|---|
| Ngừng dùng ngay | Hiển thị kiện và quan hệ thay thế, nhưng không cho hoàn tất thao tác bằng nhãn cũ | Mã cũ in sai thông tin có rủi ro; cần buộc kiểm tra nhãn mới |
| Chuyển tiếp có giới hạn | Cho phép một số thao tác trong thời hạn, địa điểm hoặc đợt bàn giao đã chỉ định | Hàng đã rời điểm dán nhãn, thiết bị hợp lệ chưa cập nhật kịp |
| Chỉ ghi nhận lịch sử | Tiếp nhận quan sát hoặc bằng chứng đã phát sinh trước thời điểm thay thế, không cấp quyền dùng nhãn cũ cho thao tác mới | Sự kiện lưu trên thiết bị mất mạng gửi lên sau |

Một kiện có thể đồng thời áp dụng “ngừng dùng ngay” cho việc xuất kho mới và “chỉ ghi nhận lịch sử” cho lượt nhận kho trước đó. Đây không phải mâu thuẫn nếu điều kiện được ghi rõ.

Nếu chọn chuyển tiếp, phải xác định thời điểm bắt đầu, kết thúc, thao tác được phép, điểm được áp dụng, người xử lý khi hết hạn và cách ngăn việc tiếp tục in nhãn cũ. Không dùng “cho phép trong vài giờ” mà bỏ trống mốc tính từ lúc nào.

### 3.2. Hai đồng hồ và một mốc hiệu lực

Giả sử nhãn mới có hiệu lực lúc 09:10:

- **Thời điểm xảy ra:** thiết bị ghi nhận người dùng quét lúc 09:08.
- **Thời điểm tiếp nhận:** máy chủ nhận sự kiện lúc 09:22.
- **Thời điểm hiệu lực đổi nhãn:** quyết định nhãn mới bắt đầu áp dụng lúc 09:10.

Sự kiện trên đến sau khi đổi mã nhưng có thể là một thao tác trước khi đổi mã. Không được chỉ so 09:22 với 09:10 rồi kết luận dùng nhãn sai. Ngược lại, không được tin tuyệt đối giờ trên thiết bị nếu thiết bị lệch giờ hoặc thông tin không đủ tin cậy.

Yêu cầu cần nêu rõ nguồn thời gian, mức tin cậy, mã ca/đợt bàn giao và bằng chứng hỗ trợ. Khi thứ tự chưa chắc chắn, lưu sự kiện vào nhóm chờ đối chiếu, không tự lùi trạng thái kiện hoặc chấp nhận một bàn giao thiếu điều kiện.

## 4. Luồng xử lý một lượt quét sau đổi nhãn

### 4.1. Thứ tự kiểm tra nghiệp vụ

```mermaid
flowchart TD
    A["Tiếp nhận lượt quét và ngữ cảnh"] --> B{"Mã sự kiện đã tồn tại?"}
    B -->|"Có, nội dung giống"| R["Trả kết quả cũ; không lặp tác động"]
    B -->|"Có, nội dung khác"| X["Giữ dấu vết xung đột; chuyển đối chiếu"]
    B -->|"Chưa"| C{"Mã xác định duy nhất một kiện?"}
    C -->|"Không"| X
    C -->|"Có"| D{"Quyền, điểm thao tác và hiệu lực phù hợp?"}
    D -->|"Không"| Z["Lưu quan sát; chặn tác động không đủ điều kiện"]
    D -->|"Có"| E{"Nghĩa vụ đã có kết quả?"}
    E -->|"Có"| J{"Quan sát thống nhất với kết quả đã có?"}
    J -->|"Có"| F["Liên kết quan sát bổ sung; không tăng số kiện"]
    J -->|"Không hoặc chưa rõ"| X
    E -->|"Chưa"| G{"Đủ trạng thái, bằng chứng và thứ tự?"}
    G -->|"Chưa"| X
    G -->|"Đủ"| H["Ghi nhận duy nhất một tác động được phép"]
```

Nếu nhận lại cùng mã sự kiện nhưng nội dung đã thay đổi, đó không phải một lần gửi lại bình thường. Cần giữ dấu vết mâu thuẫn và xử lý ngoại lệ, không lấy nội dung mới ghi đè lên nội dung cũ chỉ vì trùng mã sự kiện.

### 4.2. Chống lặp phải dựa trên kiện và nghĩa vụ, không chỉ chuỗi mã

Hai lớp kiểm tra phục vụ hai câu hỏi khác nhau:

1. **Nhận diện lần gửi:** sự kiện thiết bị `EV-01` đã được xử lý chưa? Gửi lại `EV-01` không được làm chạy lại tác động.
2. **Nhận diện tác động nghiệp vụ:** với kiện `K-730-1`, nghĩa vụ nhận hàng trong đợt bàn giao `BG-18` đã được hoàn tất chưa? Hai sự kiện khác nhau, một quét mã cũ và một quét mã mới, vẫn có thể cùng nhắm vào một nghĩa vụ.

Ngữ cảnh nghĩa vụ thường cần mã kiện ổn định, loại thao tác và mã đợt bàn giao, chuyến hoặc lần giao phù hợp. Không nên coi một tổ hợp trường bất kỳ là công thức dùng chung cho mọi bước. Ví dụ “mỗi kiện chỉ được quét nhận một lần mỗi ngày” sẽ chặn sai kiện được nhận lại hợp lệ sau một lượt xuất hoặc hoàn hàng cùng ngày.

Hai lượt quét gần nhau chưa đủ chứng minh trùng. Hai lượt cách xa nhau cũng chưa chắc là hai tác động hợp lệ. Khoảng thời gian chỉ là dấu hiệu hỗ trợ, không thay thế mã nghĩa vụ và trạng thái nghiệp vụ.

### 4.3. Kết quả trả về phải giúp nhân viên hành động

| Kết quả nghiệp vụ | Tác động | Thông tin nên hiển thị |
|---|---|---|
| Chấp nhận mã chính thức | Hoàn tất đúng thao tác nếu đủ điều kiện | Kiện, đợt thao tác và kết quả vừa ghi nhận |
| Chấp nhận nhãn cũ trong phạm vi chuyển tiếp | Tác động như một thao tác hợp lệ, không tạo kiện mới | Cảnh báo nhãn đã thay, mã mới và hướng xử lý nhãn theo quy trình |
| Đã ghi nhận thao tác này | Không cộng số kiện, không chuyển trạng thái lần nữa | Lần ghi nhận trước, đợt bàn giao và người/điểm thực hiện trong phạm vi được phép xem |
| Chỉ bổ sung lịch sử | Không lùi trạng thái hiện tại | Sự kiện đã được lưu, không phải một thao tác mới |
| Chờ đối chiếu | Chưa công nhận tác động đang tranh chấp | Lý do, mã ngoại lệ, nhóm chịu trách nhiệm và bước kiểm tra tiếp theo |
| Không cho dùng nhãn cũ cho thao tác này | Chặn thao tác tương ứng | Mã cũ đã thay thế; cần đối chiếu và dùng nhãn hợp lệ |
| Xung đột nhận diện | Không tự gộp, không tự bàn giao tiếp | Vị trí đưa kiện vào luồng ngoại lệ và người được quyền giải quyết |

Không trả một tiếng báo “thành công” chung cho cả “vừa nhận kiện” và “đã nhận từ trước”. Nhân viên có thể dựa vào âm báo để xếp hàng; phản hồi không rõ sẽ tạo sai sót vật lý dù dữ liệu cuối cùng không bị nhân đôi.

## 5. Sản phẩm mẫu: hai nhãn trong một đợt nhận kho

### 5.1. Dữ kiện và chính sách của ví dụ

Đơn `DH-730` có hai kiện. Chỉ kiện `K-730-1` cần đổi nhãn vì bản in nhòe; `K-730-2` không đổi. Kiện `K-730-1` có nhãn cũ `CU-101`, nhãn mới `MOI-501`. Yêu cầu `DN-008` được người có quyền xác nhận tại Kho A và có hiệu lực lúc 09:10.

Trong ví dụ này, doanh nghiệp cho phép dùng `CU-101` để đối chiếu và nhận kiện trong đợt bàn giao `BG-18` tại Kho B đến trước 10:00 cùng ngày. Không cho dùng mã cũ để tạo một lượt xuất kho mới. Quy định chuyển tiếp này là giả định riêng của ca học tập.

Trước khi bàn giao, hệ thống và bảng kê đều thể hiện `BG-18` có hai kiện kỳ vọng: `K-730-1` và `K-730-2`. Việc đổi nhãn không sửa số lượng kỳ vọng.

### 5.2. Nhật ký quan sát và kết quả cần có

| Sự kiện | Xảy ra | Tiếp nhận | Quan sát | Kết quả nghiệp vụ |
|---|---|---|---|---|
| `EV-11` | 09:08 | 09:24 | Kho A quét `CU-101` khi xác nhận xuất trong `BG-18`; thiết bị mất mạng tạm thời | Đối chiếu như sự kiện xuất xảy ra trước đổi nhãn nếu bằng chứng hợp lệ; không biến thành lượt xuất mới lúc 09:24 |
| `EV-12` | 09:10 | 09:10 | Xác nhận đổi `CU-101` → `MOI-501` | Cập nhật quan hệ nhãn, không cộng kiện |
| `EV-13` | 09:20 | 09:20 | Kho B quét `MOI-501` để nhận `K-730-1` trong `BG-18` | Nếu bằng chứng xuất/bàn giao chưa đủ do `EV-11` chưa đến, lưu chờ đối chiếu; không giả định thiếu vật lý chỉ vì thiếu sự kiện |
| `EV-14` | 09:21 | 09:21 | Kho B quét `CU-101` để nhận cùng kiện trong `BG-18` | Cùng nghĩa vụ nhận như `EV-13`; không tạo dòng kiện thứ hai, liên kết thành quan sát bổ sung |
| `EV-11` gửi lại | 09:08 | 09:25 | Thiết bị gửi lại nguyên sự kiện xuất | Trả kết quả trước đó, không lặp tác động xuất |
| `EV-15` | 09:26 | 09:26 | Kho B quét nhãn của `K-730-2` để nhận trong `BG-18` | Một nghĩa vụ nhận khác; kiểm tra và ghi nhận độc lập |
| `EV-16` | 09:40 | 09:40 | Kho B quét `CU-101` để xuất kiện sang đợt `BG-19` | Không cho xuất bằng mã cũ vì ngoài phạm vi chuyển tiếp của thao tác này; hướng dẫn dùng nhãn mới sau đối chiếu |

Giả sử khi `EV-11` đến lúc 09:24, các bằng chứng của `BG-18` đều đủ và không có tranh chấp. Hệ thống hoàn tất nghĩa vụ nhận `K-730-1` đúng một lần và liên kết cả hai quan sát `EV-13`, `EV-14` với nghĩa vụ đó. Việc hoàn tất có thể được thực hiện tự động theo quy tắc đã duyệt hoặc qua người đối chiếu; yêu cầu phải chỉ rõ lựa chọn nào áp dụng.

Sau khi `EV-15` cũng đủ điều kiện:

- Số kiện kỳ vọng của `BG-18`: **2**.
- Số kiện được nhận hợp lệ: **2**, không phải 3.
- `K-730-1` có hai quan sát nhận hàng nhưng chỉ một kết quả nhận trong `BG-18`.
- Sự kiện xuất đến muộn được đặt đúng vào lịch sử; không làm trạng thái hiện tại quay từ “đã nhận Kho B” về “đã xuất Kho A”.
- Lượt xuất bằng nhãn cũ ở `EV-16` không được tính thành một lần chuyển trách nhiệm hợp lệ.

### 5.3. Tác động đến trách nhiệm bàn giao

Mã quét là một phần bằng chứng, không tự xác nhận bên nào đang giữ hàng. Hồ sơ bàn giao cần thể hiện bên giao, bên nhận, đợt bàn giao, kiện và điều kiện xác nhận theo quy trình. Khi `EV-13` đang chờ, màn hình nên phân biệt “đã quan sát hàng tại Kho B” với “đã chốt nhận trách nhiệm trong BG-18”.

Nếu kiểm đếm vật lý chỉ thấy một kiện nhưng có hai lượt quét nhãn cũ/mới, không được tạo thêm một kiện thiếu để cân bảng kê. Nếu kiểm đếm vật lý thấy hai kiện cùng mang một mã, cũng không được gộp ngay thành một kiện: cần đưa cả hai vào luồng kiểm tra nhãn và chứng từ, vì đó là vấn đề nhận diện khác với hai lượt quét của cùng kiện.

### 5.4. Sản phẩm đầu ra hoàn chỉnh để nghiệm thu ca mẫu

Với bộ dữ kiện ở mục 5.1–5.2, sản phẩm yêu cầu gồm hồ sơ nhận diện, bảng quyết định xử lý và kết quả đối soát dưới đây. Riêng ca mẫu này chọn **người đối chiếu có quyền xác nhận** sau khi `EV-11` đến lúc 09:24; người này kiểm tra bằng chứng rồi chốt nghĩa vụ nhận đang chờ. Đây là lựa chọn thiết kế của ca, không phải mặc định cho mọi kho.

| Thành phần đầu ra | Kết quả cuối sau khi xử lý đến `EV-16` |
|---|---|
| Hồ sơ nhận diện | `DN-008` nối `CU-101` → `MOI-501` trên đúng `K-730-1`; giữ thời điểm hiệu lực 09:10 và quyền nhận chuyển tiếp tại Kho B trong `BG-18` đến trước 10:00 |
| Nghĩa vụ xuất `K-730-1 / BG-18` | Một kết quả hợp lệ, có `EV-11` xảy ra 09:08; lần gửi lại 09:25 tham chiếu kết quả cũ |
| Nghĩa vụ nhận `K-730-1 / BG-18` | Một kết quả hợp lệ sau đối chiếu; liên kết cả `EV-13` và `EV-14`, giữ nguyên mã đã quét của mỗi sự kiện |
| Nghĩa vụ nhận `K-730-2 / BG-18` | Một kết quả hợp lệ từ `EV-15`; không gộp với kiện đã đổi nhãn |
| Yêu cầu xuất bằng nhãn cũ `EV-16` | Lưu quan sát và lý do chặn; không phát sinh kết quả xuất trong `BG-19`, hướng dẫn đối chiếu rồi dùng nhãn chính thức |
| Bảng kê `BG-18` | Kỳ vọng 2 kiện; nhận hợp lệ 2 kiện; thiếu 0 kiện theo giả định cả hai nghĩa vụ đã đủ điều kiện; không đếm hai nhãn của `K-730-1` thành hai dòng hàng |
| Trạng thái và trách nhiệm | Hai kiện đã được xác nhận nhận tại Kho B trong `BG-18`; lịch sử xuất Kho A vẫn truy được, không lùi trạng thái khi tiếp nhận muộn |
| Tiền thu hộ | Không có tác động COD chỉ do nhận kho hoặc thay nhãn; muốn ghi khoản thu cần nghĩa vụ và xác nhận thu riêng |

Bảng này là kết quả mong đợi có thể đối chiếu với báo cáo kiểm đếm, nhật ký sự kiện và lịch sử quyết định. Khi `EV-13` vừa đến mà chứng từ xuất chưa đủ, chỉ được hiển thị “đã quan sát, chờ đối chiếu”, không được hiển thị sớm kết quả cuối nói trên.

### 5.5. Vì sao chọn thiết kế này và xử lý biên thế nào?

1. **Định danh kiện ổn định thay vì lấy chuỗi nhãn làm đơn vị đếm:** quan hệ hai mã được quy về `K-730-1`, nên bảng kê vẫn phản ánh hàng vật lý dù nhân viên dùng nhãn khác nhau.
2. **Tách mã sự kiện khỏi nghĩa vụ bàn giao:** gửi lại `EV-11` và hai quan sát `EV-13`/`EV-14` là hai dạng lặp khác nhau; cần cả hai lớp để không bỏ sót hoặc nhân đôi tác động.
3. **Giữ trạng thái chờ và người có quyền chốt:** dữ liệu xuất đến muộn không đồng nghĩa hàng chưa tới. Tách quan sát khỏi công nhận trách nhiệm giúp nhân viên biết việc gì đã thấy, việc gì còn phải đối chiếu.
4. **Giới hạn chuyển tiếp theo công đoạn, nơi và thời điểm:** quyền nhận bằng nhãn cũ không lan sang quyền xuất hoặc thu tiền, nên `EV-16` không làm trách nhiệm chuyển tiếp chỉ vì hệ thống tra cứu được kiện.

**Nhánh biên:** nếu một thao tác nhận mới bằng `CU-101` xảy ra đúng 10:00, quyền “đến trước 10:00” đã hết. Vẫn lưu và tra cứu được mã cũ, nhưng không chốt nhận dựa trên quyền đó. Nếu một quan sát xảy ra 09:59 mà đến sau 10:00, chỉ xem xét theo thời điểm xảy ra khi nguồn giờ và bằng chứng đủ tin cậy; nếu chưa chắc thì giữ chờ đối chiếu, không tự gia hạn. Nếu phát hiện hai kiện vật lý cùng mang một nhãn, dừng kết luận “hai nhãn, một kiện” và mở ngoại lệ nhận diện theo mục 6.3.

## 6. Các nhánh ngoại lệ cần đưa vào yêu cầu

### 6.1. Thiết bị chưa biết quan hệ thay nhãn

Thiết bị ngoại tuyến có thể còn danh sách cũ hoặc không tra được mã mới. Cần tách **đã lưu quan sát trên thiết bị** khỏi **đã được hệ thống chấp nhận nghiệp vụ**. Màn hình không nên báo đã chốt bàn giao khi mới lưu cục bộ và chưa kiểm tra được điều kiện bắt buộc.

Khi đồng bộ lại, giữ mã quét gốc, mã sự kiện ổn định, người dùng, thiết bị, thời điểm và ngữ cảnh đợt thao tác. Không yêu cầu nhân viên quét lại hàng loạt để thay thế toàn bộ lịch sử. Nếu một lượt phải được làm lại về nghiệp vụ, cần phân biệt đó là thao tác mới được yêu cầu với việc gửi lại dữ liệu cũ.

Tại nơi bắt buộc xác minh trực tuyến trước xuất hàng, mất mạng phải đi theo quy trình chờ hoặc ngoại lệ đã được cho phép. Việc thiếu kết nối không tự cấp quyền bỏ qua kiểm soát.

### 6.2. Hai điểm cùng nhận một kiện

Kho B nhận bằng nhãn mới trong `BG-18`, còn Kho C gửi một lượt nhận bằng nhãn cũ trong một đợt khác. Cả hai mã có thể cùng trỏ đúng kiện nhưng ngữ cảnh trách nhiệm mâu thuẫn. Không dùng quy tắc chống lặp để âm thầm xóa một bên, cũng không công nhận cả hai nơi đang giữ cùng kiện.

Cần xem tuyến đã duyệt, chứng từ bàn giao, thời gian, thiết bị, người thực hiện và kiểm đếm thực tế. Trong lúc chưa rõ, giữ cả hai quan sát, đánh dấu tranh chấp trách nhiệm, chặn tác động tiếp theo có rủi ro theo quy trình và giao một nhóm chịu trách nhiệm đối chiếu.

### 6.3. Đổi nhầm nhãn hoặc gắn nhãn vào sai kiện

Nếu `MOI-501` thực tế bị dán lên kiện khác, quan hệ dữ liệu đúng về hình thức vẫn chưa đủ. Người xử lý cần đối chiếu các đặc điểm được phép sử dụng như mã kiện ổn định, bảng kê, thông tin đóng gói và chứng từ tại điểm đổi nhãn. Không chỉ dựa vào việc hai mã được nhập cạnh nhau.

Khi quan hệ đổi nhãn đã phát sinh tác động sau đó, không xóa bản ghi đổi nhãn rồi tạo lại như chưa từng có chuyện gì. Cần có quyết định sửa sai có dấu vết, xác định các bàn giao và nghĩa vụ liên quan phải rà soát. Nếu phải điều chỉnh kết quả, lưu tham chiếu tới kết quả bị điều chỉnh và người có quyền xác nhận.

### 6.4. Nhãn mới cũng đã được thay tiếp

Với chuỗi `CU-101` → `MOI-501` → `MOI-801`, lượt quét `CU-101` phải tra được toàn bộ chuỗi và kiện gốc. Tuy nhiên, một quyền chuyển tiếp dành cho `CU-101` không tự được gia hạn vì có nhãn thứ ba. Mỗi quyết định cần xác định phạm vi hiệu lực; hệ thống không được khôi phục một mã đã bị thu hồi do sai chỉ vì tìm được đường liên kết tới kiện.

### 6.5. Thay nhãn không phải chia kiện hoặc gộp kiện

Một kiện bị tách thành hai kiện mới là thay đổi cấu trúc hàng vật lý, cần quan hệ cha–con, số lượng, khối lượng, bảng kê và nghĩa vụ giao phù hợp. Không biểu diễn hai kiện con bằng cách coi cả hai mã là nhãn thay thế của một kiện. Tương tự, gộp kiện cần quy trình riêng. Quy tắc “hai nhãn, một kiện” chỉ đúng khi đã xác nhận vẫn là cùng đơn vị vật lý.

## 7. Giao một phần, bằng chứng giao hàng và COD

### 7.1. Kết quả giao ở cấp nào phải được xác định trước

Tiếp tục ví dụ `DH-730` có hai kiện: `K-730-1` đã đổi nhãn, `K-730-2` chưa giao được. Nếu người giao quét cả `CU-101` lẫn `MOI-501`, đó vẫn chỉ là một kiện được quan sát trong cùng lần giao. Không được suy ra đã giao đủ hai kiện của đơn.

Để ghi nhận kết quả của lần giao `LG-04`, cần theo dõi các kiện dự kiến, kết quả từng kiện, phần hàng được phép giao và bằng chứng giao hàng theo chính sách. Nếu thiếu bằng chứng hoặc nhãn cũ không được phép cho thao tác giao, kết quả phải chờ xử lý tương ứng; quan hệ thay nhãn không thay thế bằng chứng giao hàng.

Khi nhận được hai sự kiện giao thành công cho cùng kiện trong `LG-04`, hệ thống cần kiểm tra bằng chứng và cùng nghĩa vụ giao. Nếu chúng thống nhất, giữ các quan sát và công nhận một kết quả. Nếu một sự kiện nói “không gặp người nhận”, sự kiện kia nói “đã giao”, đây là xung đột kết quả cần xác minh, không phải lượt trùng có thể tự bỏ.

### 7.2. COD không được tính theo số lượt quét

Giả sử chính sách của ca học tập cho phép giao từng kiện và đã phân bổ rõ nghĩa vụ COD:

| Kiện | Nghĩa vụ COD đã được phê duyệt |
|---|---:|
| `K-730-1` | 400.000 đồng |
| `K-730-2` | 200.000 đồng |
| Tổng đơn | 600.000 đồng |

Trong `LG-04`, chỉ `K-730-1` được giao hợp lệ, có bằng chứng nhận hàng và xác nhận đã thu 400.000 đồng. Quét thêm nhãn còn lại của cùng kiện không được làm số tiền đã thu thành 800.000 đồng. Đơn cũng chưa được đánh dấu đã thu đủ 600.000 đồng chỉ vì hai mã đều có kết quả quét.

Đây là số liệu giả định với phân bổ đã có sẵn. Nếu doanh nghiệp chỉ lưu COD ở cấp đơn và chưa có quy tắc thu khi giao một phần, BA phải nêu khoảng trống cần quyết định; không tự chia đều tiền theo số kiện hoặc theo số nhãn.

Đối với tiền, cần phân biệt:

- Nghĩa vụ phải thu theo điều kiện giao được phép.
- Khoản nhân viên xác nhận đã thu, có tham chiếu thu tiền riêng.
- Khoản đã kê trên bảng kê bàn giao COD.
- Khoản tài chính đã xác nhận nhận được hoặc đối soát xong.

Đổi mã và gộp lượt quét chỉ giải quyết nhận diện hàng. Không tự xóa một dòng thu tiền có bằng chứng độc lập vì nhìn giống một lượt quét trùng. Nếu có hai bản ghi thu 400.000 đồng nhưng chưa rõ là gửi lại một xác nhận hay thực thu hai lần, cần đối chiếu mã thu tiền, lần giao, chứng từ và bảng kê; không tự báo đã cân tiền.

Ví dụ nhân viên kê đã thu 400.000 đồng nhưng bàn giao thực nhận 350.000 đồng, chênh lệch là **50.000 đồng** cần xử lý riêng. Nhận diện `CU-101` và `MOI-501` cùng một kiện không làm chênh lệch đó biến mất.

## 8. Chuyển thành quy tắc và tiêu chí nghiệm thu kiểm thử được

### 8.1. Bộ quy tắc nghiệp vụ mẫu

| Mã | Quy tắc |
|---|---|
| QN-01 | Đổi nhãn chỉ hoàn tất khi có quan hệ kiện–nhãn đã xác nhận và không tạo xung đột nhận diện trong phạm vi áp dụng |
| QN-02 | Khi tra cứu bằng nhãn cũ, phải hiển thị được kiện và lịch sử thay thế; khả năng tra cứu không cấp quyền thực hiện mọi thao tác |
| QN-03 | Hai mã khác nhau cùng trỏ một kiện phải được đối chiếu trên cùng nghĩa vụ nghiệp vụ trước khi phát sinh tác động |
| QN-04 | Gửi lại cùng sự kiện hợp lệ trả lại kết quả trước đó, không tăng số lượng hoặc tiền lần nữa |
| QN-05 | Nhãn cũ chỉ được tạo tác động mới trong đúng phạm vi chuyển tiếp đã phê duyệt, nếu có |
| QN-06 | Sự kiện đến muộn được kiểm tra theo thời điểm xảy ra và bằng chứng tin cậy; không tự làm lùi trạng thái hiện tại |
| QN-07 | Xung đột kiện, địa điểm giữ hàng, kết quả giao hoặc dữ liệu sự kiện phải đi vào luồng đối chiếu, không tự xử lý bằng “bỏ trùng” |
| QN-08 | Số lượng nhận, giao và COD tổng hợp từ các kết quả hợp lệ của đúng đối tượng, không từ số mã hoặc số lần quét |
| QN-09 | Điều chỉnh sai sót phải giữ quan sát gốc và dấu vết quyết định; không xóa lịch sử để làm số liệu khớp |

### 8.2. Tiêu chí nghiệm thu theo tình huống

**AC-01: Đổi nhãn không tạo thêm kiện**

- Cho trước `DH-730` có hai kiện, `CU-101` thuộc `K-730-1` và chưa có xung đột nhận diện.
- Khi người có quyền xác nhận đổi sang `MOI-501`.
- Thì đơn vẫn có hai kiện; tra cứu hai mã đều thấy đúng `K-730-1` và trạng thái hiệu lực từng nhãn; không có bàn giao hoặc khoản thu mới chỉ do đổi mã.

**AC-02: Nhãn cũ và mới trong cùng nghĩa vụ nhận**

- Cho trước cả hai mã đều được phép dùng để nhận trong `BG-18`, với đủ bằng chứng cần thiết.
- Khi hai sự kiện khác nhau quét hai nhãn để nhận `K-730-1` trong `BG-18`, kể cả được tiếp nhận gần như đồng thời.
- Thì chỉ có một kết quả nhận hợp lệ, số kiện nhận tăng một; cả hai quan sát còn truy xuất được và lượt thứ hai có phản hồi “đã ghi nhận” phù hợp.

**AC-03: Gửi lại sự kiện**

- Cho trước `EV-11` đã được xử lý.
- Khi thiết bị gửi lại nguyên `EV-11` nhiều lần sau khi kết nối trở lại.
- Thì kết quả nghiệp vụ không thay đổi, không xuất hiện thêm tác động hoặc nghĩa vụ mới. Nếu nội dung gửi lại khác bản gốc, hệ thống nêu ngoại lệ thay vì âm thầm ghi đè.

**AC-04: Đến muộn nhưng xảy ra trước đổi mã**

- Cho trước nhãn mới có hiệu lực 09:10, sự kiện xuất bằng nhãn cũ xảy ra 09:08 và đến 09:24, có ngữ cảnh đáng tin cậy.
- Khi đối chiếu đủ điều kiện xuất và nhận trong `BG-18`.
- Thì sự kiện được liên kết đúng lịch sử, các nghĩa vụ được hoàn tất tối đa một lần và trạng thái hiện tại không quay lùi. Nếu không xác minh được giờ xảy ra, sự kiện được giữ chờ, kèm lý do và người xử lý.

**AC-05: Cùng kiện nhưng thao tác khác**

- Cho trước nhận kho bằng nhãn mới đã hoàn tất trong `BG-18`.
- Khi kiện được xuất kho hợp lệ bằng nhãn mới trong `BG-19`.
- Thì không bị loại vì kiện đã từng được quét; hệ thống kiểm tra điều kiện của nghĩa vụ xuất mới. Nếu dùng nhãn cũ ngoài chính sách xuất, phải chặn thao tác đó.

**AC-06: Hết hạn chuyển tiếp**

- Cho trước `CU-101` chỉ được dùng để nhận trong `BG-18` đến trước 10:00.
- Khi một thao tác mới bằng mã cũ xảy ra lúc 10:00 hoặc sau đó.
- Thì mã cũ vẫn tra cứu được nhưng không hoàn tất thao tác theo quyền chuyển tiếp đã hết; không tự gia hạn chỉ vì nhãn mới chưa được nhân viên tìm thấy.

**AC-07: Một mã xung đột nhiều kiện**

- Cho trước một mã quét có dữ liệu mâu thuẫn, không xác định duy nhất được kiện trong phạm vi hiện hành.
- Khi nhân viên quét mã để bàn giao.
- Thì không tự chọn kiện theo kết quả tìm kiếm đầu tiên, không tự cộng số lượng; tạo ngoại lệ có đủ thông tin để đối chiếu nhãn, hàng và chứng từ.

**AC-08: Hai nhãn không phải hai kiện đã giao**

- Cho trước `LG-04` dự kiến giao hai kiện, chỉ có bằng chứng giao hợp lệ cho `K-730-1`.
- Khi cả nhãn cũ và nhãn mới của kiện đó được quét trong lần giao.
- Thì chỉ một kiện được ghi nhận giao; `K-730-2` vẫn giữ kết quả riêng; đơn không chuyển thành giao đủ do đếm nhãn.

**AC-09: Không nhân đôi COD**

- Cho trước nghĩa vụ COD của `K-730-1` là 400.000 đồng và một xác nhận thu tiền hợp lệ đã được ghi nhận cho `LG-04`.
- Khi nhãn còn lại được quét cho cùng nghĩa vụ giao hoặc cùng xác nhận thu được gửi lại.
- Thì tiền đã thu của nghĩa vụ đó không tăng thêm; bảng kê giữ tham chiếu nhận diện kiện và giao dịch thu tiền. Bản ghi thu tiền khác chưa xác định là trùng phải được đối chiếu riêng.

**AC-10: Sửa quan hệ đổi nhãn sai**

- Cho trước quan hệ thay nhãn sai đã được sử dụng trong một kết quả nhận.
- Khi người có quyền xác nhận điều chỉnh.
- Thì có lịch sử trước/sau, lý do và phạm vi các kết quả bị ảnh hưởng; không mất nhật ký quét gốc, không tự đóng mọi ngoại lệ hoặc coi tiền đã đối soát chỉ vì mã đã được sửa.

### 8.3. Những quyết định cần thống nhất trước khi triển khai

Khi chốt yêu cầu với kho, giao nhận và đối soát, cần có câu trả lời cụ thể cho các điểm sau:

- Ai được đổi mã, ai được sửa quan hệ sai, và bằng chứng nào bắt buộc tại điểm dán nhãn?
- Nhãn cũ còn được tra cứu, đối chiếu hoặc tạo tác động mới trong những phạm vi nào? Ai xử lý kiện khi quét mã cũ bị chặn?
- Mỗi thao tác được xác định là cùng một nghĩa vụ bằng dữ liệu nào? Đợt nhận, đợt xuất và lần giao có được phân biệt rõ không?
- Khi thiết bị mất mạng, phản hồi nào chỉ là lưu tạm và phản hồi nào thật sự chốt trách nhiệm?
- Khi sự kiện đến sai thứ tự, ai có quyền công nhận, từ chối hoặc điều chỉnh kết quả? Hàng chờ được đặt ở đâu và ai theo dõi?
- Báo cáo đếm số kiện vật lý hợp lệ hay số lượt quét? Có hiển thị riêng lượt gửi lại, lượt quét bằng nhãn thay thế và ngoại lệ chưa xử lý không?
- Khi giao một phần, nghĩa vụ COD được xác định thế nào và tham chiếu giao dịch thu tiền có tách khỏi sự kiện quét không?

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Đếm `CU-101` và `MOI-501` thành hai kiện nhận | Lấy nhãn làm danh tính hàng; bảng kê thừa một kiện, trách nhiệm nhận bị nhân đôi | Sai: đếm mã khác nhau. Đúng: quy về `K-730-1`, đối chiếu cùng `BG-18`, giữ hai quan sát nhưng một kết quả nhận |
| Chỉ chống gửi lại bằng mã sự kiện | `EV-13` và `EV-14` có mã sự kiện khác nhau nên vẫn cộng hai lần | Giữ kiểm tra sự kiện, bổ sung kiểm tra cùng kiện–loại thao tác–nghĩa vụ; thử cả hai sự kiện đến đồng thời trong AC-02 |
| Chặn mọi quét nhãn cũ theo giờ máy chủ nhận | Nhầm sự kiện đến muộn với thao tác mới; mất bằng chứng xuất trước lúc đổi nhãn | Sai: 09:24 lớn hơn 09:10 nên bỏ. Đúng: xét 09:08 cùng nguồn giờ, chứng từ và `BG-18`; không chắc thì lưu chờ |
| Coi tra cứu được nhãn cũ là được phép xuất mới | Gộp quyền tra cứu với quyền tác động; hàng rời kho ngoài chính sách | Kiểm tra riêng thao tác và phạm vi chuyển tiếp; `EV-16` chỉ được lưu với lý do chặn, không ghi kết quả xuất |
| Loại mọi lượt quét tiếp theo của kiện trong ngày | Phạm vi chống lặp quá rộng; một lượt xuất hoặc nhận hoàn hợp lệ bị chặn | So theo nghĩa vụ cụ thể. Nhận `BG-18` không ngăn xuất đúng điều kiện trong `BG-19` bằng nhãn mới |
| Ghi đè mã quét gốc hoặc xóa quan hệ đổi nhãn sai | Muốn làm lịch sử “sạch”; mất khả năng xác minh ai quét nhãn nào và điều chỉnh gì | Giữ nhật ký gốc, liên kết định danh kiện và quyết định sửa sai có quyền; rà lại các kết quả bị ảnh hưởng thay vì xóa dấu vết |
| Quét hai nhãn rồi ghi đủ COD của đơn | Lẫn số quan sát với nghĩa vụ tiền; giao một phần bị báo giao đủ hoặc thu trùng | Tổng hợp theo kết quả giao từng kiện và tham chiếu thu tiền. Một kiện có COD 400.000 đồng vẫn chỉ ghi thu 400.000 đồng khi một xác nhận hợp lệ được gửi lại |

## Bài thực hành

Các bài độc lập, dữ liệu giả định; không cộng dồn số kiện hay tiền giữa các bài. Mỗi bài dùng quan hệ đổi nhãn đã được người có quyền xác nhận, trừ khi đề nêu xung đột cần xử lý.

### Bài 1. Phân loại các lượt quét trong một luồng nhận–xuất

Một kiện `K-902` đổi từ nhãn `N-CU` sang `N-MOI` có hiệu lực lúc 14:00. Chính sách cho phép nhận bằng nhãn cũ trong đợt `BG-55` đến trước 15:00, nhưng không cho xuất mới bằng nhãn cũ. Các sự kiện dưới đây có mã sự kiện khác nhau trừ dòng ghi rõ gửi lại:

1. 14:10: quét `N-MOI` để nhận kiện trong `BG-55`; đủ bằng chứng nhận.
2. 14:11: quét `N-CU` để nhận cùng kiện trong `BG-55`.
3. 14:12: gửi lại nguyên sự kiện ở mục 1.
4. 14:20: quét `N-CU` để xuất kiện trong `BG-56`.
5. 14:25: quét `N-MOI` để xuất kiện trong `BG-56`; đủ điều kiện xuất.
6. 15:05: hệ thống nhận một quan sát nhãn cũ được thiết bị ghi lúc 13:55. Quan sát nói kiện được nhận tại một kho khác; chưa có chứng từ hoặc thông tin thời gian đủ tin cậy.

Hãy xác định: có bao nhiêu kết quả nhận và xuất được công nhận; quan sát nào chỉ bổ sung lịch sử; tình huống nào cần ngoại lệ; và trạng thái hiện tại có nên tự quay về “đã nhận kho khác” hay không.

Đầu ra: bảng sáu dòng ghi kết quả xử lý, tác động tăng thêm nếu có, lý do; chốt tổng số kết quả nhận và xuất đang được công nhận.

### Bài 2. Kiểm chứng biên hết hạn và thời điểm xảy ra

Tại Kho D, ba kiện khác nhau `K-915`, `K-916`, `K-917` đều đổi nhãn lúc 08:00. Mỗi nhãn cũ và mới chỉ trỏ đúng kiện của mình. Chính sách riêng cho ba kiện cho phép nhận bằng nhãn cũ trong `BG-60` từ 08:00 đến **trước 09:00**, không cho xuất mới bằng nhãn cũ. Các sự kiện có mã khác nhau, giờ xảy ra đáng tin cậy và đủ bằng chứng cho thao tác, trừ việc phải kiểm tra quyền dùng nhãn cũ; chưa có nghĩa vụ nào đã hoàn tất.

| Sự kiện | Kiện và nhãn | Thao tác | Xảy ra | Tiếp nhận |
|---|---|---|---|---|
| `E-61` | Nhãn cũ của `K-915` | Nhận tại Kho D trong `BG-60` | 08:59:59 | 09:03 |
| `E-62` | Nhãn cũ của `K-916` | Nhận tại Kho D trong `BG-60` | 09:00:00 | 09:00:01 |
| `E-63` | Nhãn cũ của `K-917` | Xuất tại Kho D trong `BG-61` | 08:50 | 08:51 |

Đầu ra: quyết định cho từng sự kiện, số nghĩa vụ nhận/xuất được hoàn tất và một tiêu chí Cho trước–Khi–Thì kiểm tra đúng biên 09:00. Giải thích vì sao sự kiện đến muộn không tự làm quyền chuyển tiếp hết hiệu lực hồi tố.

### Bài 3. Đối soát giao một phần và lệch tiền COD

Đơn `DH-940` có hai kiện, được phép giao từng kiện với COD đã phân bổ: `K-940-A` là 300.000 đồng, `K-940-B` là 200.000 đồng. Trong `LG-09`, chỉ kiện A giao hợp lệ, có bằng chứng giao hàng và xác nhận thu `TC-91` trị giá 300.000 đồng. Nhân viên quét cả nhãn cũ và mới hợp lệ của A rồi gửi lại nguyên `TC-91`. Kiện B chưa giao và chưa thu tiền. Bảng kê ghi đã thu 300.000 đồng nhưng tài chính xác nhận thực nhận 280.000 đồng cho đúng khoản đó; không có khoản bù trừ khác.

Đầu ra: lập bảng số kiện giao, tiền phải thu theo phần giao lần này, tiền xác nhận đã thu, tiền thực nhận, chênh lệch cần xử lý và phần COD của kiện chưa giao. Viết một tiêu chí nghiệm thu chứng minh gửi lại `TC-91` không nhân đôi tiền, đồng thời không tự xóa chênh lệch thực nhận.

### Bài 4. Thiết kế xử lý chuỗi thay nhãn và dữ liệu mâu thuẫn

Kiện `K-980` đổi nhãn `A-980` → `B-980` lúc 10:00, rồi `B-980` → `C-980` lúc 11:00, cùng ngày; cả hai quyết định hợp lệ. Quyền dùng `A-980` chỉ áp dụng nhận trong `BG-80` tại Kho E từ 10:00 đến trước 10:30, không tự gia hạn. Sau 11:00, `B-980` chỉ dùng tra cứu lịch sử, không có quyền nhận mới. Nhật ký theo thứ tự hệ thống tiếp nhận:

| Dòng | Dữ kiện |
|---|---|
| 1 | `E-802`: quét `C-980` nhận tại Kho E trong `BG-80`, xảy ra và tiếp nhận 11:05; đúng tuyến, đủ bằng chứng và chưa có kết quả nhận |
| 2 | `E-803`: quét `B-980` nhận tại Kho F trong `BG-81`, xảy ra và tiếp nhận 11:06; không có chứng từ đổi tuyến hoặc bàn giao tới Kho F |
| 3 | Gửi lại mã `E-802` lúc 11:07 nhưng đổi nội dung thành xuất Kho E trong `BG-82` |
| 4 | `E-801`: quét `A-980` nhận tại Kho E trong `BG-80` lúc 10:20, đến 11:20; giờ xảy ra tin cậy, đủ bằng chứng và xác nhận vẫn là cùng kiện, cùng nghĩa vụ ở dòng 1 |

Đầu ra: bảng quyết định cho bốn dòng, ba quy tắc chống sai lệch và bốn tiêu chí nghiệm thu tương ứng. Nêu số kết quả nhận đang được công nhận, cách giữ trạng thái hiện tại và ai cần xử lý các quan sát mâu thuẫn; không tự giả định đã có người duyệt điều chỉnh.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Bài 1

| Mục | Kết quả xử lý | Tác động tăng thêm và lý do |
|---|---|---|
| 1 | Chấp nhận nhận bằng `N-MOI` trong `BG-55` | +1 nhận; đúng nhãn, đúng nghĩa vụ và đủ bằng chứng |
| 2 | Quan sát bổ sung cho kết quả ở mục 1 | +0; nhãn cũ còn trong quyền nhận chuyển tiếp nhưng vẫn cùng kiện, cùng nghĩa vụ |
| 3 | Trả kết quả sự kiện đã ghi nhận | +0; gửi lại nguyên sự kiện ở mục 1, không phải lần nhận mới |
| 4 | Chặn tác động xuất bằng `N-CU`, lưu lý do | +0; quyền dùng nhãn cũ không gồm xuất mới |
| 5 | Chấp nhận xuất bằng `N-MOI` trong `BG-56` | +1 xuất; đủ điều kiện, không bị chặn vì mục 4 chưa hề hoàn tất xuất |
| 6 | Chờ đối chiếu địa điểm nhận và nguồn giờ | +0; mâu thuẫn kho và chưa có chứng từ tin cậy, không được coi ngay là lịch sử vô hại |

Tổng đang công nhận: **1 kết quả nhận, 1 kết quả xuất**; mục 1 và 2 là hai quan sát nhận nhưng chỉ một kết quả. Mục 6 không tự thêm kết quả nhận hay làm lùi trạng thái; việc sửa đổi, nếu cần, chỉ đến sau quyết định đối chiếu có quyền.

Mọi quan sát phải tìm lại được dưới `K-902`, kèm mã quét gốc và kết quả xử lý, thay vì mất dấu khi nhãn mới trở thành mã chính thức.

### Bài 2

- `E-61`: được xét và hoàn tất nhận `K-915` theo các giả định đủ bằng chứng vì 08:59:59 vẫn trong phạm vi cho phép; 09:03 là giờ tiếp nhận chứ không phải giờ thao tác mới. Lưu cả hai mốc, không cập nhật ngược một trạng thái cao hơn nếu đã phát sinh.
- `E-62`: lưu quan sát, không hoàn tất nhận theo quyền chuyển tiếp vì thời điểm 09:00:00 đã hết hạn; cần đối chiếu và dùng nhãn hợp lệ hoặc quy trình ngoại lệ có quyền, không tự kéo dài thời hạn.
- `E-63`: lưu và chặn xuất bằng nhãn cũ dù còn trong khoảng giờ nhận, vì chính sách không cấp quyền xuất. Nhãn mới chỉ giúp đáp ứng điều kiện nhận diện, không thay các điều kiện xuất còn lại.
- Tổng: **1 nghĩa vụ nhận, 0 nghĩa vụ xuất** được hoàn tất. Tiêu chí biên: Cho trước quyền nhận bằng nhãn cũ kết thúc trước 09:00; Khi quét nhận xảy ra đúng 09:00 với giờ tin cậy; Thì vẫn truy được kiện nhưng không chốt nhận theo quyền đã hết. Quyết định dựa trên lúc xảy ra đã xác minh nên việc truyền chậm không tự biến một thao tác trước hạn thành thao tác sau hạn.

### Bài 3

| Chỉ tiêu | Kết quả | Giải thích |
|---|---:|---|
| Kiện giao hợp lệ | 1 | Hai nhãn chỉ nhận diện một kiện A trong `LG-09` |
| COD phải thu theo phần giao lần này | 300.000 đồng | Có phân bổ đã duyệt cho A, không lấy tổng đơn 500.000 đồng |
| Xác nhận đã thu | 300.000 đồng | `TC-91` được gửi lại nguyên nội dung, không phải khoản thu mới |
| Tài chính thực nhận | 280.000 đồng | Giữ đúng chứng từ thực nhận, không thay bằng số đã kê |
| Chênh lệch cần đối chiếu | 20.000 đồng thiếu | 300.000 − 280.000; chưa kết luận ai chịu trách nhiệm khi chưa xác minh |
| COD của kiện B chưa giao | 200.000 đồng | Nghĩa vụ chưa được thực hiện, tách khỏi khoản thiếu khi bàn giao COD của A |

Cho trước `TC-91` đã ghi thu 300.000 đồng và chứng từ thực nhận là 280.000 đồng; Khi gửi lại nguyên `TC-91` hoặc quét nhãn còn lại của A trong cùng nghĩa vụ giao; Thì tiền xác nhận đã thu vẫn là 300.000 đồng, đơn chưa giao đủ, và chênh lệch 20.000 đồng vẫn mở cho nhóm đối soát. Lặp dữ liệu không phải bằng chứng đã thu hoặc đã nộp thêm tiền.

### Bài 4

| Dòng | Quyết định và tác động |
|---|---|
| 1 | Chấp nhận một kết quả nhận `K-980 / BG-80` tại Kho E, dùng nhãn chính thức `C-980` và đủ bằng chứng |
| 2 | Giữ quan sát, chặn tác động nhận tại Kho F; mở ngoại lệ vừa ngoài quyền dùng nhãn B vừa mâu thuẫn tuyến/trách nhiệm, không âm thầm bỏ như lượt trùng |
| 3 | Giữ nguyên kết quả gốc của `E-802`, lưu mâu thuẫn nội dung của lần gửi lại; không tạo xuất `BG-82` hoặc ghi đè nhận `BG-80` |
| 4 | Liên kết quan sát bổ sung với nghĩa vụ nhận đã hoàn tất; thời điểm 10:20 còn đúng quyền A đã được xác minh, nhưng cùng nghĩa vụ nên không tạo lần nhận thứ hai và không lùi trạng thái |

Ba quy tắc: (1) Chuỗi A → B → C nối một kiện, không tạo vòng hoặc gia hạn quyền A/B; (2) sự kiện có nội dung bất biến và tác động được đối chiếu theo đúng nghĩa vụ, không chỉ theo nhãn; (3) mâu thuẫn địa điểm hoặc nội dung được lưu có người xử lý, không tự sửa kết quả đã công nhận.

Bốn tiêu chí nghiệm thu:

1. Cho trước C là nhãn hiện hành, chưa nhận `BG-80` và đủ bằng chứng; Khi xử lý dòng 1; Thì có đúng một kết quả nhận tại Kho E và tra A/B/C đều truy về `K-980`.
2. Cho trước không có quyền nhận mới bằng B và không có chứng từ tới Kho F; Khi xử lý dòng 2; Thì không công nhận nhận tại F, giữ ngoại lệ cho nhóm kiểm soát bàn giao và người có quyền đối chiếu.
3. Cho trước `E-802` đã ghi nhận nhập; Khi cùng mã được gửi với nội dung xuất khác; Thì dữ liệu gốc không bị ghi đè, không xuất `BG-82`, lưu dấu vết sai khác cho người có quyền xác minh.
4. Cho trước `BG-80` đã hoàn tất từ dòng 1 và quan sát A lúc 10:20 đáng tin; Khi dòng 4 đến lúc 11:20; Thì liên kết đúng một nghĩa vụ, không tăng số nhận hoặc lùi trạng thái và vẫn giữ mã A cùng giờ gốc.

Tổng đang công nhận: **1 kết quả nhận, 0 kết quả xuất**. Giữ kết quả tại Kho E kèm cờ ngoại lệ cần rà soát theo quy trình; không tự khẳng định vị trí vật lý hiện tại chỉ từ lượt quét. Người có quyền đối chiếu trách nhiệm bàn giao phối hợp Kho E/Kho F xử lý dòng 2; người có quyền xác minh sự kiện kiểm tra dòng 3. Chỉ thay đổi kết quả sau quyết định điều chỉnh có dấu vết.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một nhãn cũ vẫn tra cứu được kiện nhưng có thể không được dùng để hoàn tất thao tác mới?
2. Mã sự kiện khác nhau có đủ để kết luận hai lượt quét tạo hai tác động độc lập không? Còn cùng mã sự kiện nhưng nội dung khác thì sao?
3. Thời điểm xảy ra, thời điểm tiếp nhận và thời điểm hiệu lực đổi nhãn trả lời ba câu hỏi nào?
4. Điều gì xảy ra nếu thiết bị báo “đã nhận hàng” ngay khi chỉ mới lưu lượt quét ngoại tuyến?
5. Hai kiện vật lý cùng mang một mã khác hai nhãn trên cùng một kiện ở điểm nào, và vì sao không thể dùng chung quy tắc gộp?
6. Khi giao một phần, vì sao phải tách khoản xác nhận đã thu khỏi khoản tài chính thực nhận, ngay cả khi quan hệ nhãn đã đúng?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Tra cứu phục vụ nối lịch sử và giải trình; quyền tác động phụ thuộc loại thao tác, địa điểm, thời hạn và quyết định đổi nhãn. Nếu đồng nhất hai quyền, một mã hết hiệu lực có thể gây bàn giao ngoài phạm vi được duyệt.
2. Không. Hai mã sự kiện có thể cùng xác nhận một kiện trong cùng nghĩa vụ nên chỉ một tác động được công nhận. Ngược lại, cùng mã mà nội dung khác là xung đột cần lưu và đối chiếu, không phải gửi lại nguyên vẹn được phép ghi đè.
3. Thời điểm xảy ra cho biết quan sát được thực hiện lúc nào; thời điểm tiếp nhận cho biết hệ thống biết đến nó khi nào; mốc hiệu lực quyết định nhãn/chính sách nào áp dụng. So sánh đúng cần cả độ tin cậy của nguồn giờ và chứng từ, không chỉ một phép so thời gian.
4. Nhân viên có thể cho hàng rời vùng chờ hoặc tin trách nhiệm đã chuyển dù điều kiện chưa được hệ thống kiểm tra. Phản hồi phải phân biệt “đã lưu tạm” với “đã chốt nghiệp vụ”, và nêu bước xử lý khi đồng bộ bị từ chối.
5. Hai nhãn của một kiện là nhiều quan sát quy về một đơn vị vật lý đã xác minh. Hai kiện cùng mã là xung đột nhận diện cần kiểm đếm và đối chiếu chứng từ; tự gộp sẽ làm biến mất một kiện thật trong báo cáo.
6. Quan hệ nhãn chỉ giải quyết nhận diện hàng, không chứng minh tiền đã được bàn giao. Khoản thu khách, khoản kê và khoản tài chính thực nhận có bằng chứng và trạng thái riêng; nếu gộp sẽ che mất lệch tiền hoặc báo đã đối soát dù mới có xác nhận thu.

</details>

## Checklist nghiệm thu

- [ ] Hồ sơ đổi nhãn chỉ ra đúng kiện ổn định, mã cũ/mới, lý do, người có quyền xác nhận và thời điểm hiệu lực.
- [ ] Tra cứu được mọi mã trong chuỗi thay nhãn mà vẫn giữ mã quét gốc; không có vòng hoặc một mã đang trỏ mâu thuẫn nhiều kiện.
- [ ] Quyền dùng nhãn cũ ghi rõ loại thao tác, địa điểm, đợt áp dụng và biên thời gian, có ca kiểm tra đúng lúc hết hạn.
- [ ] Đổi nhãn không tự tăng số kiện, số lần giao, chuyển trách nhiệm hoặc tạo khoản phải thu.
- [ ] Gửi lại nguyên sự kiện không lặp tác động; gửi lại cùng mã nhưng nội dung khác có kết quả ngoại lệ và không ghi đè.
- [ ] Hai sự kiện khác mã quét nhãn cũ/mới cho cùng nghĩa vụ, kể cả đồng thời, chỉ tạo một kết quả hợp lệ và giữ cả quan sát.
- [ ] Kiện thực hiện nghĩa vụ hợp lệ khác, như xuất sau nhận, không bị chặn chỉ vì đã được quét trước đó.
- [ ] Mất mạng có phản hồi lưu tạm riêng; sự kiện đến muộn lưu đủ hai mốc thời gian và không tự làm lùi trạng thái.
- [ ] Nhãn gắn sai kiện, hai kho cùng nhận hoặc giờ chưa tin cậy đều có ngoại lệ, người xử lý và điều kiện công nhận/điều chỉnh rõ ràng.
- [ ] Giao một phần kiểm kết quả và bằng chứng từng kiện; hai nhãn không làm đơn chuyển giao đủ.
- [ ] COD phân biệt phải thu, xác nhận đã thu, bảng kê và thực nhận; gửi lại không nhân đôi và lệch tiền vẫn theo dõi riêng.
- [ ] Sửa quan hệ nhãn sai giữ dấu vết trước/sau, quyền xác nhận và danh sách kết quả liên quan phải rà soát; không xóa lịch sử để cân số.

## Ghi nhớ

**Điểm chốt:** mã nhãn có thể thay đổi, nhưng danh tính kiện, nghĩa vụ bàn giao và bằng chứng phải nối tiếp được. Xử lý đúng không phải bỏ hết lượt quét nhãn cũ; đó là nhận diện cùng một kiện, hiểu đúng ngữ cảnh từng sự kiện, chỉ công nhận mỗi tác động hợp lệ một lần và giữ nguyên khả năng giải trình khi có sai lệch.

## Tài liệu tham khảo

Các nguồn dưới đây là tài liệu chuẩn của GS1; liên kết dẫn tới cổng chính thức để tra đúng tên tài liệu và phiên bản doanh nghiệp áp dụng. Các khoảng chuyển tiếp, quyền xử lý và số tiền trong bài là giả định vận hành của ca học tập, không phải chính sách do GS1 ấn định.

1. [GS1 EPCIS Standard](https://www.gs1.org/) — Tra mô hình sự kiện truy xuất, các mốc thời gian sự kiện/ghi nhận và ngữ cảnh đối tượng, địa điểm, công đoạn để thiết kế nhật ký sau đổi nhãn.
2. [GS1 Core Business Vocabulary (CBV) Standard](https://www.gs1.org/) — Tra từ vựng công đoạn nghiệp vụ và tình trạng đối tượng; hỗ trợ tách loại quan sát, trạng thái hàng và kết quả xử lý trong hệ thống vận hành.
3. [GS1 General Specifications](https://www.gs1.org/) — Tra nguyên tắc nhận diện và mã định danh đơn vị logistics, gồm SSCC khi doanh nghiệp áp dụng; giúp phân biệt đơn vị vật lý với nhãn mang mã và bảo toàn khả năng truy xuất khi thay nhãn.
