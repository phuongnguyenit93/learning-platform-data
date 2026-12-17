# Gắn đích chia chọn với phiên bản mạng tuyến đang áp dụng

> **Trọng tâm bài học:** Gắn mỗi quyết định chia của từng kiện với đúng phiên bản mạng tuyến, sơ đồ cửa và mốc áp dụng có thể truy lại. **Nguyên tắc cốt lõi:** Giữ nguyên bằng chứng quyết định cũ; chỉ đổi luồng xuất khi đã kiểm soát cả điều kiện bàn giao lẫn việc di chuyển kiện thực tế.

## Mục tiêu học tập

- Phân biệt đích giao cuối, vùng phát, điểm đi tiếp và cửa chia trong cùng một hành trình kiện.
- Xác định đúng phiên bản mạng theo phạm vi, khoảng hiệu lực và mốc chốt đã thỏa thuận.
- Lập bộ dữ liệu quyết định chia để truy lại quy tắc, thời điểm và bằng chứng vật chứa.
- Thiết kế luồng chuyển tuyến cho kiện chưa bàn giao mà không ghi đè lịch sử hoặc tạo hai quan hệ bao đang hiệu lực.
- Viết tiêu chí nghiệm thu cho quét trùng, sự kiện sai thứ tự và chỉ dẫn ngoại tuyến, đồng thời bảo toàn kết quả giao và COD ngoài phạm vi chia chọn.

## Bối cảnh nghiệp vụ

Một kiện hàng được quét vào hub cần được chỉ đến đúng cửa chia, lồng hoặc khu tập kết để đi tiếp. Địa chỉ người nhận có thể không đổi nhưng đích chia chọn vẫn thay đổi: mở hub mới, chuyển vùng phục vụ, điều chỉnh điểm trung chuyển, thay lịch kết nối hoặc tạm ngưng một chặng. Vì vậy, câu trả lời “kiện này đi cửa nào?” phải gắn với mạng tuyến áp dụng cho quyết định đó, không chỉ với địa chỉ nhận hàng.

Ví dụ, cùng một vùng phát `Z17`, hôm trước hàng đi từ `HUB-A` qua `HUB-B`, còn sau thời điểm chuyển mạng hàng phải đi qua `HUB-C`. Nếu phần mềm cập nhật tuyến nhưng bảng cửa chia, nhãn bao và danh sách xuất chuyến vẫn dùng dữ liệu cũ, kiện có thể được chia đúng theo màn hình mà vẫn lên sai chuyến. Ngược lại, tự động đổi tất cả kiện đang nằm trong bao cũ theo mạng mới có thể làm mất dấu trách nhiệm bàn giao.

Bài học này tập trung vào cách phân tích mối liên hệ giữa **kiện hàng, quyết định chia chọn, phiên bản mạng tuyến và bằng chứng vận hành tại hub**. Các mã, mốc giờ và chính sách trong ví dụ đều là dữ liệu học tập giả định, không phải quy định chung của doanh nghiệp logistics.

## 1. Xác định đúng đối tượng được gắn đích

### 1.1. Không lấy đơn hàng làm đơn vị chia chọn vật lý

| Đối tượng | Ý nghĩa trong bài toán | Điều không nên suy diễn |
|---|---|---|
| Đơn hàng | Yêu cầu mua bán hoặc giao nhận của khách, có thể tạo nhiều kiện | Một đơn không nhất thiết chỉ có một đích chia tại cùng một thời điểm |
| Kiện hàng | Đơn vị vật lý có mã nhận diện để quét, đưa vào bao, lồng và chuyến | Hai kiện cùng đơn không mặc nhiên đã cùng đến hub hoặc cùng được xuất đi |
| Vận đơn | Hồ sơ vận chuyển; quan hệ một hay nhiều kiện tùy mô hình doanh nghiệp | Không mặc định mã vận đơn luôn là mã kiện duy nhất |
| Lần giao | Một lần thực hiện giao đến người nhận, thường có kết quả và bằng chứng riêng | Quét chia chọn không phải bằng chứng giao thành công và không tạo thêm lần giao |
| Bao, lồng hoặc pallet | Vật chứa tập hợp nhiều kiện để xử lý và bàn giao | Đổi đích của vật chứa không tự chứng minh toàn bộ kiện bên trong đã được chuyển sang vật chứa khác |
| Quyết định chia chọn | Kết quả xác định nơi kiện phải đi tiếp tại một lần xử lý cụ thể | Không đồng nhất với toàn bộ hành trình hay trạng thái giao cuối cùng |

Nếu một vận đơn chứa nhiều kiện, hệ thống phải xác định kiện cụ thể trước khi cho vào vật chứa. Khi chỉ quét được mã vận đơn mà chưa phân biệt được kiện, cần luồng nhận diện bổ sung hoặc xử lý ngoại lệ. Không tự áp kết quả cho tất cả kiện của vận đơn chỉ vì chúng có chung người nhận.

Một kiện quay lại khu chia sau khi bị nhầm cửa có thể phát sinh một vòng xử lý mới. Đây không nhất thiết là quét trùng. Cần phân biệt **mã kiện** với **lần kiện đi qua công đoạn chia chọn**.

### 1.2. Bốn lớp đích cần tách biệt

Giả sử hành trình dự kiến là:

```text
HUB-A → HUB-C → Bưu cục D17 → Người nhận tại vùng Z17
```

- **Đích giao cuối:** người nhận hoặc địa điểm nhận đã được xác nhận.
- **Vùng/bưu cục phát:** vùng `Z17`, do bưu cục `D17` phụ trách theo mạng đang xét.
- **Điểm đi tiếp:** `HUB-C`, nơi nhận bàn giao tiếp theo từ `HUB-A`.
- **Vị trí chia tại hub hiện tại:** cửa `L09`, hoặc khu tập kết tương ứng tại `HUB-A`.

Thay đổi cửa từ `L04` sang `L09` có thể chỉ là đổi mặt bằng trong hub. Thay `HUB-B` bằng `HUB-C` lại là thay chặng tiếp theo. BA cần hỏi rõ phiên bản đang quản lý cả mạng tuyến và sơ đồ cửa chia hay hai cấu hình này có vòng đời riêng.

Nếu tách riêng, quyết định chia cần lưu cả `network_version_id` và `sort_plan_version_id`. Hai mã có thể khác nhau nhưng phải thuộc một tổ hợp đã được xác nhận tương thích. Cửa `L09` không có ý nghĩa đầy đủ nếu thiếu hub và phiên bản sơ đồ cửa.

## 2. Phiên bản mạng tuyến phải thể hiện điều gì?

Một phiên bản mạng tuyến là một tập quy tắc được nhận diện rõ, đã được phê duyệt và có phạm vi áp dụng. Nội dung có thể gồm:

- Các hub, điểm trung chuyển và điểm phát được phép sử dụng.
- Các chặng đi tiếp giữa những điểm đó.
- Ánh xạ vùng đích, loại dịch vụ và chiều hàng sang điểm đi tiếp.
- Các điều kiện khai thác được dùng khi chọn chặng, nếu doanh nghiệp có áp dụng.
- Thời gian hiệu lực và cách chuyển tiếp đối với hàng đang xử lý dở.

Không nên mô tả phiên bản chỉ bằng tên “mạng mới”. Mã phiên bản phải truy lại được đúng tập quy tắc đã dùng tại thời điểm ra quyết định.

### 2.1. Phân biệt ba loại thời điểm

| Thời điểm | Ý nghĩa | Ví dụ sai nếu nhầm |
|---|---|---|
| Phê duyệt/công bố | Đơn vị có thẩm quyền cho phép chuẩn bị hoặc phân phối cấu hình | Công bố hôm nay không có nghĩa mọi kiện phải dùng ngay hôm nay |
| Bắt đầu/kết thúc hiệu lực | Khoảng thời gian quy tắc được phép dùng trong phạm vi đã định | Thiết bị có sẵn phiên bản ngày mai nhưng không được dùng sớm |
| Ghi nhận vào hệ thống | Lúc máy chủ nhận được sự kiện hoặc lúc thiết bị nhận cấu hình | Quét lúc trước chuyển mạng nhưng đồng bộ sau đó không mặc nhiên trở thành quét sau chuyển mạng |

Đề xuất mô tả khoảng hiệu lực dưới dạng **bao gồm đầu, không bao gồm cuối**: `[effective_from, effective_to)`. Đây là một quy ước thiết kế cần thống nhất, không phải quy tắc sẵn có ở mọi hệ thống. Phải ghi múi giờ; “14:00” thiếu ngày và múi giờ chưa đủ làm điều kiện nghiệm thu.

Hai phiên bản có thể đồng thời được khai thác ở các phạm vi khác nhau. Ví dụ, hub này chuyển mạng trước hub khác. Vấn đề cần ngăn là hai phiên bản cùng đủ điều kiện cho **cùng phạm vi và cùng thời điểm chọn**, nhưng không có quy tắc phân định đã được phê duyệt.

### 2.2. Phạm vi và trạng thái phiên bản

Phạm vi có thể gồm hub xuất, chiều hàng đi/hoàn, dịch vụ và vùng đích. Một phiên bản dành cho hàng đi không được tự áp cho hàng hoàn. Nếu có chính sách theo khách hàng hoặc loại kiện, các điều kiện đó phải được nêu rõ và có dữ liệu đáng tin để đánh giá.

Vòng đời tham khảo:

```text
Soạn thảo → Kiểm tra → Phê duyệt → Công bố → Đủ điều kiện áp dụng
                                                   ↓
                                           Hết hiệu lực/Thu hồi
```

“Đã tải xuống thiết bị” và “đủ điều kiện áp dụng” là hai chuyện khác nhau. Một thiết bị có thể giữ nhiều phiên bản để chuẩn bị chuyển mạng và phục vụ đối soát, nhưng chỉ được dùng phiên bản thỏa điều kiện của công việc đang thực hiện.

Sau khi phiên bản đã được dùng cho quyết định vận hành, không sửa âm thầm nội dung dưới cùng một mã. Cần bản thay thế hoặc bản sửa có mã nhận diện riêng để bảo toàn dấu vết. Thu hồi phiên bản cũng không xóa những quyết định lịch sử đã sử dụng nó.

## 3. Chốt quy tắc chọn phiên bản trước khi viết luồng xử lý

Câu “dùng phiên bản mới nhất” chưa đủ. Mới nhất theo ngày tải, ngày công bố, ngày hiệu lực hay thời điểm kiện vào hub có thể cho bốn kết quả khác nhau.

BA phải làm rõ ít nhất năm câu hỏi:

1. **Chốt phiên bản ở đâu?** Khi quét nhận vào chia, mở đợt chia, đóng bao hay chuẩn bị xuất chuyến?
2. **Dùng mốc thời gian nào?** Giờ máy chủ xác nhận thao tác trực tuyến, giờ thực hiện đã được kiểm chứng hay giờ bắt đầu đợt khai thác?
3. **Một phiên bản được giữ trong bao lâu?** Cho một quyết định, một đợt hay đến khi hoàn tất bàn giao?
4. **Đổi mạng có buộc đổi quyết định cũ không?** Nếu có, những kiện ở trạng thái vật lý nào được chuyển tự động, những kiện nào cần thao tác tại hiện trường?
5. **Khi không xác định được phiên bản, ai quyết định và hàng đi đâu trong lúc chờ?**

Không trộn hai chính sách “giữ phiên bản theo đợt” và “chọn theo từng lần quét” mà không có ranh giới. Nếu doanh nghiệp giữ theo đợt, phải nêu đợt nào được mở bằng phiên bản cũ, hạn nhận thêm kiện, hạn đóng bao và điều kiện xuất chuyến. Một đợt mở mãi không thể là lý do dùng mãi một mạng tuyến đã bị ngừng.

### Chính sách dùng trong phần ví dụ của bài

Để có thể tự kiểm tra kết quả, các ví dụ tiếp theo dùng chung chính sách giả định:

- Quyết định chia mới tại `HUB-A` chọn phiên bản theo thời điểm máy chủ xác nhận thao tác quét trực tuyến, gọi là `t_ref`.
- Phải có đúng một phiên bản đã được phép dùng, đúng phạm vi và có khoảng hiệu lực chứa `t_ref`.
- Mỗi quyết định đã được chấp nhận lưu cố định phiên bản và dữ kiện đầu vào. Thay đổi về sau tạo quyết định thay thế có liên kết, không ghi đè lịch sử.
- Đích gợi ý từ thao tác ngoại tuyến chưa đủ để cho phép xuất chuyến. Phải xác nhận lại khi có kết nối.
- Trước đóng bao hoặc xuất chuyến phải kiểm tra điều kiện tiếp nhận của chặng và chính sách chuyển tiếp. Phiên bản cũ hết thời gian chọn cho quyết định mới không tự chứng minh hàng đã chia theo nó phải đổi ngay, cũng không tự cho phép hàng tiếp tục đi.

Các doanh nghiệp có thể chọn mốc chốt khác. Khi thay chính sách, cần thay cả luồng ngoại tuyến, tiêu chí kiểm thử và cách giải thích lịch sử cho nhất quán.

## 4. Từ dữ liệu kiện đến đích chia cụ thể

### 4.1. Đầu vào có ý nghĩa nghiệp vụ

| Nhóm dữ liệu | Dữ kiện điển hình | Cần làm rõ |
|---|---|---|
| Nhận diện | Mã kiện, tham chiếu vận đơn, mã vòng xử lý tại hub | Mã quét có đủ phân biệt đúng kiện không? |
| Vị trí và công đoạn | Hub hiện tại, khu chia, chiều hàng đi/hoàn | Kiện có thực sự có mặt và đang được phép chia không? |
| Đích đã chuẩn hóa | Mã vùng phát, điểm phát, phiên bản thông tin địa chỉ | Địa chỉ mới đã được xác nhận hay mới là yêu cầu sửa? |
| Dịch vụ | Dịch vụ vận chuyển và các ràng buộc khai thác liên quan | Có áp nhầm tuyến thường cho dịch vụ khác không? |
| Thời gian | Thời điểm thao tác, thời điểm nhận sự kiện, `t_ref` | Mốc nào có thẩm quyền chọn phiên bản? |
| Ngữ cảnh cấu hình | Phiên bản mạng tuyến, sơ đồ cửa tương thích | Đích đi tiếp và cửa hiển thị có cùng một tổ hợp hợp lệ không? |

Sửa địa chỉ chưa được xác nhận không nên tự chuyển đích chia. Ngược lại, một địa chỉ đã sửa hợp lệ nhưng dữ liệu kiện còn dùng bản cũ cần được phát hiện trước khi tiếp tục xếp hàng. Quyết định cần cho biết nó sử dụng bản thông tin đích nào.

### 4.2. Chuỗi quyết định tham khảo

```mermaid
flowchart TD
    A["Nhận mã quét và xác định kiện, vòng xử lý"] --> B{"Đúng quyền, vị trí và công đoạn?"}
    B -->|Không| X["Giữ kiện có quản lý và lập ngoại lệ"]
    B -->|Có| C{"Sự kiện đã được chấp nhận?"}
    C -->|Cùng mã và nội dung| D["Trả quyết định cũ, không tăng số đếm"]
    C -->|Cùng mã nhưng khác nội dung| X
    C -->|Chưa| E["Chốt dữ kiện đầu vào và t_ref trực tuyến"]
    E --> F{"Đúng một phiên bản và một quy tắc phân định được?"}
    F -->|Không| X
    F -->|Có| G["Xác định điểm đi tiếp và sơ đồ cửa tương thích"]
    G --> H{"Điều kiện khai thác cho phép?"}
    H -->|Không| X
    H -->|Có| I["Lưu quyết định và bằng chứng nguồn"]
    I --> J["Hiển thị hoặc in đích chia"]
    J --> K["Quét xác nhận kiện vào vật chứa phù hợp"]
    D --> L["Kiểm tra lại điều kiện trước khi tiếp tục xuất"]
    K --> L
```

Không khớp quy tắc và khớp nhiều quy tắc là hai loại ngoại lệ khác nhau. Cả hai đều không được giải bằng cách chọn tùy ý dòng đầu tiên. Nếu nghiệp vụ có thứ tự ưu tiên, phải có quy tắc rõ, chẳng hạn tuyến riêng cho dịch vụ được ưu tiên hơn tuyến chung; đồng thời phải phát hiện hai tuyến cùng mức ưu tiên cùng khớp.

Kết quả “đã xác định đích” cũng chưa chứng minh kiện đã vào đúng bao. Nếu luồng có bước quét đưa kiện vào vật chứa, chỉ bước đó mới xác nhận quan hệ vật lý theo bằng chứng đã thu nhận.

## 5. Sản phẩm mẫu: chuyển mạng tại một hub

### 5.1. Dữ kiện

Tất cả giờ dưới đây thuộc ngày **12/08/2026, múi giờ UTC+07:00**. Phạm vi là hàng đi dịch vụ `STANDARD`, xuất từ `HUB-A`. Các vùng và điểm khai thác đều là mã giả định.

| Phiên bản mạng | Khoảng hiệu lực cho quyết định mới | Vùng đích | Điểm đi tiếp | Sơ đồ cửa | Cửa chia |
|---|---|---|---|---|---|
| `NET-17` | Từ 00:00 đến trước 14:00 | `Z17` | `HUB-B` | `SORT-17` | `L04` |
| `NET-17` | Từ 00:00 đến trước 14:00 | `Z25` | `HUB-D` | `SORT-17` | `L06` |
| `NET-18` | Từ 14:00 trở đi trong ngày ví dụ | `Z17` | `HUB-C` | `SORT-18` | `L09` |
| `NET-18` | Từ 14:00 trở đi trong ngày ví dụ | `Z25` | `HUB-D` | `SORT-18` | `L06` |

Hai dòng của mỗi phiên bản là hai quy tắc trong cùng một phạm vi phiên bản, không phải hai phiên bản xung đột. `NET-18` đã công bố trước thời điểm chuyển mạng. Thiết bị nhận được cả hai cấu hình từ 13:30.

Chính sách chuyển tiếp riêng của ví dụ quy định: **từ 14:00 không phát hành bàn giao mới cho chặng `HUB-A → HUB-B` đối với vùng `Z17`; không có khoảng gia hạn**. Bao đã đóng nhưng chưa bàn giao cũng phải dừng để xử lý theo quy trình mở lại hoặc giữ chờ. Các kiện đã bàn giao trước 14:00 tiếp tục được đối soát theo bàn giao đã thực hiện, không bị đổi lịch sử sang `HUB-C`.

### 5.2. Quyết định mới ở hai phía thời điểm chuyển mạng

| Kiện | Thời điểm máy chủ xác nhận quét | Vùng | Kết quả |
|---|---|---|---|
| `P001` | 13:58:00 | `Z17` | Tạo `DEC-001`, dùng `NET-17` + `SORT-17`, đi `HUB-B`, cửa `L04` |
| `P002` | 14:00:00 | `Z17` | Dùng `NET-18` + `SORT-18`, đi `HUB-C`, cửa `L09` |
| `P003` | 14:02:00 | `Z25` | Dùng `NET-18` + `SORT-18`, đi `HUB-D`, cửa `L06` |

`P003` vẫn phải lưu `NET-18` dù tên điểm đi tiếp và số cửa không đổi. Kết quả giống nhau không có nghĩa nguồn quy tắc giống nhau.

Không được chọn `NET-18` cho `P001` chỉ vì thiết bị đã tải nó. Cũng không chọn `NET-17` cho `P002` chỉ vì màn hình còn mở từ trước 14:00.

### 5.3. Kiện đã chia nhưng chưa xuất

Giả sử `P001` đã được quét vào bao mở `BAG-07` đi `HUB-B`, nhưng đến 14:03 bao vẫn chưa được bàn giao. Theo chính sách không gia hạn của ví dụ, không thể xuất `P001` trên chặng cũ.

Cách xử lý có kiểm soát:

1. Tạm giữ bao hoặc kiện thuộc phạm vi ảnh hưởng, ngăn thao tác xuất tiếp.
2. Kiểm tra kiện còn thực tế trong `BAG-07`, chưa có bằng chứng bàn giao ra khỏi hub.
3. Lập yêu cầu chuyển tuyến với lý do chuyển mạng và người có thẩm quyền theo quy định nội bộ.
4. Quét đưa `P001` ra khỏi `BAG-07`; giữ dấu vết thao tác và cập nhật số lượng bao cũ.
5. Tạo quyết định thay thế `DEC-001-R1` theo dữ kiện hiện tại, dùng `NET-18`, đích `HUB-C`, cửa `L09`; liên kết với quyết định cũ.
6. Thu hồi hoặc đánh dấu không còn hiệu lực nhãn cũ theo quy trình, tránh tồn tại hai nhãn cùng có thể dẫn đường.
7. Quét đưa kiện vào vật chứa đi `HUB-C`; đối soát danh sách và số lượng vật chứa mới.
8. Chỉ cho xuất sau khi khớp quyết định hiện hành, vật chứa thực tế, chặng và danh sách bàn giao.

Trong quá trình chuyển, kiện có thể ở trạng thái “đang xử lý chuyển tuyến”, không thuộc một bao sẵn sàng xuất. Không cho phép nó đồng thời là thành viên đang có hiệu lực của hai bao. Nếu chỉ cập nhật cửa trên màn hình mà không lấy kiện ra khỏi bao cũ, hệ thống đã thay ý định chứ chưa thay thực tế.

Nếu bao đã đóng, phải theo quy trình mở lại có thẩm quyền và dấu vết niêm phong mới nếu có. Nếu đã bàn giao, không giả lập một lần lấy kiện ra tại `HUB-A`; cần xử lý ngoại lệ tại điểm đang chịu trách nhiệm thực tế.

### 5.4. Hồ sơ đầu ra hoàn chỉnh cho ca chuyển tuyến P001

Để hoàn tất ca ở mục 5.3, giả định bổ sung `BAG-07` ban đầu chứa đúng một kiện là `P001`, bao mới `BAG-09` đi `HUB-C` đang rỗng. Người có thẩm quyền đã duyệt yêu cầu `CHG-01` lúc 14:04; chặng mới đang nhận hàng. Đây là phần tiếp nối riêng của `P001`, không cộng `P002` hay `P003` vào số lượng hai bao.

| Bằng chứng | Thời điểm trong ngày ví dụ | Nội dung được chấp nhận | Trạng thái có thể đối soát |
|---|---|---|---|
| `SCAN-8901` / `DEC-001` | 13:58:00 | Chốt `P001`, vòng `CYCLE-A-01`, đích `Z17`, `NET-17` / `SORT-17`, `HUB-B` / `L04` | Quyết định gốc được giữ nguyên |
| `IN-07-01` | 13:58:30 | Quét `P001` vào `BAG-07` theo `DEC-001` | Bao cũ có 1 kiện; hub vẫn giữ trách nhiệm |
| `HOLD-01` | 14:03:00 | Chặn bàn giao theo chính sách không gia hạn; kiểm tra kiện còn trong bao mở | Không có bàn giao sang `HUB-B` |
| `CHG-01` / `OUT-07-01` | 14:04:00 / 14:04:30 | Duyệt đổi tuyến, sau đó xác nhận quét kiện ra khỏi bao cũ | Bao cũ còn 0; kiện ở khu chuyển tuyến có quản lý |
| `DEC-001-R1` | 14:05:00 | Quyết định thay thế liên kết `DEC-001`, dùng `NET-18` / `SORT-18`, quy tắc `NET-18-Z17-STANDARD`, `HUB-C` / `L09`; giữ đích đã xác nhận `ADDR-03` | Quyết định hiện hành là bản thay thế; nhãn cũ bị vô hiệu hóa trước quét vào bao mới |
| `IN-09-01` / `CLOSE-09` | 14:06:00 / 14:08:00 | Quét vào `BAG-09`, đối chiếu danh sách rồi đóng bao | Bao mới có 1 kiện; `P001` không còn thuộc bao cũ |
| `HANDOVER-09` | 14:10:00 | Kiểm tra chặng đang nhận, danh sách có `P001` theo `DEC-001-R1`, xác nhận bên nhận trách nhiệm theo bàn giao chuyến đi `HUB-C` | Lưu bên giao, bên nhận và thời điểm; không coi đây là giao cho người nhận cuối |

Kết quả nghiệm thu: truy vấn lịch sử vẫn trả `DEC-001` đi `HUB-B` tại 13:58; truy vấn quyết định hiện hành trả `DEC-001-R1` đi `HUB-C`. Nhật ký vật chứa chứng minh số lượng `BAG-07: 1 → 0`, `BAG-09: 0 → 1`; bàn giao mới chỉ chứa đích đang được phép xuất. Không phát sinh lần giao đến người nhận, bằng chứng giao thành công hoặc bút toán COD từ chuỗi chuyển tuyến này.

Ba điểm phân tích thiết kế:

1. **Tách quyết định và chuyển động vật lý:** `DEC-001-R1` giải thích đích mới, còn `OUT-07-01` và `IN-09-01` chứng minh kiện đã rời/nhập đúng bao. Tách hai lớp giúp phát hiện trường hợp sửa màn hình nhưng hàng còn ở bao cũ.
2. **Tách điều kiện tạo quyết định và điều kiện bàn giao:** `DEC-001` hợp lệ lúc tạo nhưng không vượt qua cổng xuất sau 14:00. Nhờ vậy không cần sửa lịch sử để chặn một chặng đã ngừng nhận.
3. **Giữ chuỗi thay thế có thẩm quyền:** `CHG-01` và liên kết giữa hai quyết định cho biết ai cho chuyển, vì sao chuyển và hồ sơ nào bị thay thế. Cơ chế gửi lại sự kiện vẫn trả kết quả ban đầu, không biến thành một lệnh đổi tuyến ngầm.

Nhánh ngoại lệ: nếu lúc 14:03 đã tìm thấy bằng chứng `P001` bàn giao hợp lệ trước 14:00, dừng chuỗi quét ra/vào tại `HUB-A`. Giữ quyết định gốc, xác minh đơn vị đang giữ kiện và mở xử lý với điểm chịu trách nhiệm đó; không tạo các quét vật lý giả cho ca mẫu. Nếu chưa xác minh được đã bàn giao hay chưa, giữ hồ sơ ở trạng thái chờ đối soát, chưa xác nhận chuyển bao mới.

## 6. Hợp đồng dữ liệu của quyết định chia chọn

Không cần lưu toàn bộ mạng tuyến vào từng bản ghi kiện, nhưng phải đủ khả năng truy lại đúng nguồn quy tắc. Có thể phân tích tối thiểu các nhóm sau:

| Nhóm | Dữ liệu cần giữ | Giá trị vận hành |
|---|---|---|
| Danh tính quyết định | Mã quyết định, mã kiện, mã vòng xử lý, tham chiếu vận đơn | Tránh nhập nhằng giữa kiện và lần xử lý |
| Ngữ cảnh chọn | Hub, chiều hàng, dịch vụ, vùng đích và bản thông tin đích đã dùng | Giải thích vì sao quy tắc khớp |
| Tham chiếu thời gian | `t_ref`, thời điểm quét, thời điểm tiếp nhận, cơ sở chọn `t_ref` | Xử lý chuyển mạng và sự kiện muộn |
| Nguồn quy tắc | Mã phiên bản mạng, mã quy tắc, mã sơ đồ cửa, dấu kiểm tra nội dung nếu có | Phân biệt sai cấu hình, sai chọn phiên bản và sai ánh xạ |
| Kết quả | Điểm đi tiếp, cửa/khu chia, điều kiện khai thác liên quan | Hướng dẫn thao tác và kiểm tra chặng tiếp theo |
| Bằng chứng | Mã sự kiện quét, thiết bị, người thao tác, bằng chứng vào/ra vật chứa | Đối soát phần mềm với hàng thực tế |
| Vòng đời quyết định | Đang áp dụng, bị thay thế, đang chờ xử lý; mã quyết định trước/sau, lý do | Bảo toàn lịch sử khi chuyển tuyến |
| Chấp thuận ngoại lệ | Người duyệt, phạm vi duyệt, thời hạn, lý do, tác động tới bao/chuyến | Ngăn biến sửa tay thành một đường đi không kiểm soát |

Ví dụ bản ghi rút gọn, chỉ minh họa dữ kiện nghiệp vụ:

```json
{
  "decision_id": "DEC-001",
  "parcel_id": "P001",
  "processing_cycle_id": "CYCLE-A-01",
  "hub_id": "HUB-A",
  "flow": "OUTBOUND",
  "service": "STANDARD",
  "destination_zone": "Z17",
  "destination_revision": "ADDR-03",
  "reference_time": "2026-08-12T13:58:00+07:00",
  "reference_time_basis": "SERVER_CONFIRMED_ONLINE_SCAN",
  "network_version_id": "NET-17",
  "routing_rule_id": "NET-17-Z17-STANDARD",
  "sort_plan_version_id": "SORT-17",
  "next_hub_id": "HUB-B",
  "sort_lane_id": "L04",
  "source_scan_event_id": "SCAN-8901"
}
```

Bản ghi trên không tự xác nhận kiện đã vào bao, đã lên xe hay đã giao thành công. Các thao tác đó có sự kiện và bằng chứng riêng. Khi `DEC-001` bị thay thế, vẫn phải truy vấn được nội dung gốc và quan hệ với quyết định mới.

## 7. Kiểm soát đổi phiên bản trong vận hành

### 7.1. Trước thời điểm áp dụng

Những việc BA cần đưa thành yêu cầu vận hành, thay vì chỉ coi là thao tác tải cấu hình:

- Xác nhận vùng nào đổi điểm đi tiếp, vùng nào chỉ đổi cửa và vùng nào không đổi kết quả.
- Kiểm tra tuyến đích và điểm nhận có thể tiếp nhận theo thời điểm chuyển mạng.
- Xác nhận sơ đồ cửa, biển chỉ dẫn, nhãn in và màn hình cùng tham chiếu một tổ hợp cấu hình hợp lệ.
- Thống kê thiết bị hoặc khu chia chưa nhận đủ cấu hình; nêu rõ được tiếp tục công đoạn nào và phải dừng công đoạn nào.
- Phân loại hàng đang chờ chia, đã chia vào bao mở, đã đóng bao và đã bàn giao.
- Công bố chính sách chuyển tiếp theo từng nhóm, người chịu trách nhiệm và đường xử lý ngoại lệ.
- Chuẩn bị khả năng dừng phát hành quyết định mới mà vẫn giữ được ghi nhận hàng đang có mặt tại hub.

Không nên thiết kế điều kiện “100% thiết bị đã tải” một cách máy móc. Điều kiện cần là mọi điểm được phép thực hiện công đoạn liên quan đều có cấu hình hợp lệ; thiết bị chưa đạt phải bị chặn công đoạn đó hoặc có luồng dự phòng được duyệt.

### 7.2. Trong và sau chuyển mạng

Tại mốc hiệu lực, cần tránh tình trạng máy quét dùng mạng mới nhưng máy in hoặc hệ thống đóng bao dùng mạng cũ. Tối thiểu phải kiểm tra sự tương thích giữa quyết định của kiện với vật chứa trước khi xác nhận đưa kiện vào bao.

Sau chuyển mạng, giám sát các dấu hiệu:

- Quyết định mới vẫn dùng phiên bản cũ trong phạm vi đã chuyển.
- Kiện đi vào cửa không phù hợp với quyết định hiện hành.
- Kiện đã bị thay quyết định nhưng vẫn nằm trong bao theo quyết định trước.
- Bao bị chặn khi xuất do khác chặng hoặc chính sách chuyển tiếp.
- Số kiện chờ xử lý tăng theo một vùng, dịch vụ hay thiết bị cụ thể.

Nếu phải quay lui, không đơn giản sửa nội dung `NET-18` thành giống `NET-17`. Cần một quyết định vận hành được phê duyệt và cấu hình có nhận diện rõ cho giai đoạn quay lui, kèm chính sách cho hàng đã đi theo mạng mới. “Khôi phục cấu hình” không tự đưa các kiện đã bàn giao trở về hub cũ.

## 8. Ngoại lệ làm lộ sai sót trong yêu cầu

### 8.1. Quét trùng và thử lại sau lỗi kết nối

Nếu cùng `source_scan_event_id` được gửi lại với cùng nội dung, kết quả nghiệp vụ phải là kết quả đã chấp nhận của lần đầu. Không tạo thêm quyết định, thêm thành viên bao hoặc thêm số đếm. Một sự kiện được chấp nhận trước chuyển mạng không bị tính lại theo mạng mới chỉ vì bản gửi lại đến sau 14:00.

Cùng mã sự kiện nhưng nội dung khác cần được giữ để điều tra xung đột, không ghi đè bản đã chấp nhận. Hai mã sự kiện khác nhau cùng quét một kiện lại cần kiểm tra vòng xử lý và trạng thái thực tế; không thể chỉ dùng khoảng cách vài giây để kết luận là trùng. Kiện được lấy ra để chia lại hợp lệ phải có dấu vết đưa ra và vòng xử lý tương ứng.

### 8.2. Mất kết nối đúng lúc chuyển mạng

Giả sử thiết bị chỉ có `NET-17`, quét một kiện lúc 14:02 nhưng máy chủ nhận sự kiện lúc 14:12. Thiết bị hiển thị `L04` không làm cho kết quả đó trở thành quyết định hợp lệ.

Theo chính sách ví dụ:

- Thiết bị có thể ghi nhận thao tác ngoại tuyến và chỉ dẫn tạm theo chức năng đã được cho phép, nhưng phải thể hiện rõ chưa xác nhận.
- Nếu không chứng minh được cấu hình đang đủ điều kiện, không cho dùng chỉ dẫn tạm để xuất hàng. Hàng cần vào khu chờ được quản lý, không mặc định chảy theo cửa cũ.
- Khi đồng bộ, giữ riêng giờ thao tác và giờ tiếp nhận. Kiểm tra độ tin cậy đồng hồ, phiên bản thực tế trên thiết bị và vị trí hiện tại của kiện.
- Xác nhận lại theo quy trình trực tuyến. Nếu kiện thực sự còn ở khu chờ, tạo quyết định hợp lệ theo thời điểm xác nhận hiện tại. Không lùi giờ chấp nhận để hợp thức hóa `NET-17`.
- Nếu kiện đã bị đưa vào bao hoặc đã bàn giao sai quy trình, tạo ngoại lệ cần đối soát và xử lý vật lý; không chỉ sửa lại cửa rồi coi như chưa có sai lệch.

Nếu doanh nghiệp cho phép thiết bị quyết định ngoại tuyến chính thức, phải có chính sách khác đủ cụ thể: phiên bản đã được phân phối hợp lệ, thời hạn dùng, phạm vi, độ tin cậy thời gian, quyền xuất và cách giải quyết khi cấu hình bị thu hồi trong lúc mất kết nối. Không mặc định khả năng tải một bản mạng là quyền dùng bản đó vô thời hạn.

### 8.3. Sự kiện đến muộn hoặc sai thứ tự

Một sự kiện lấy kiện ra khỏi bao có thể đến máy chủ sau sự kiện đưa vào bao mới. Cần căn cứ chuỗi tham chiếu nghiệp vụ, quan hệ nhân quả và trạng thái đã chấp nhận, không lấy thứ tự nhận gói tin làm hành trình vật lý.

Sự kiện cũ vẫn có thể được bổ sung vào nhật ký, nhưng không tự kéo vị trí hiện hành của kiện trở về cửa cũ hoặc khôi phục một quyết định đã bị thay thế. Nếu thiếu sự kiện tiền đề, hệ thống cần chờ đối soát hoặc chặn xác nhận quan hệ mới, tùy quy tắc đã thống nhất. Không cho kiện đồng thời có hai quan hệ bao đang hiệu lực để “chờ đồng bộ sau”.

### 8.4. Không có tuyến, nhiều tuyến hoặc tuyến đột ngột ngừng nhận

| Tình huống | Phản ứng nghiệp vụ cần mô tả |
|---|---|
| Không có phiên bản đúng phạm vi/thời gian | Giữ kiện tại vị trí chờ có quản lý; báo rõ thiếu phiên bản, không suy đoán bằng bản tải gần nhất |
| Có nhiều phiên bản cùng đủ điều kiện | Chặn quyết định mới trong phạm vi xung đột; thông báo chủ quản cấu hình |
| Phiên bản hợp lệ nhưng không có quy tắc khớp kiện | Phân biệt lỗi vùng đích/dịch vụ với thiếu quy tắc; tạo ngoại lệ có chủ xử lý |
| Nhiều quy tắc cùng khớp và không phân định được | Không chọn ngẫu nhiên; ghi lại các quy tắc xung đột để sửa nguồn |
| Đúng quy tắc nhưng điểm tiếp theo tạm ngừng nhận | Chặn bàn giao theo điều kiện khai thác; chỉ chuyển sang tuyến dự phòng đã được duyệt |
| Có yêu cầu chuyển thủ công | Ghi nhận thẩm quyền, lý do, đích thay thế, hiệu lực và tác động tới kiện/bao/chuyến |

Mạng tuyến mô tả đường đi được phép hoặc dự kiến. Nó không tự bảo đảm chuyến thực tế còn chỗ hay điểm tiếp theo còn nhận hàng. Nếu lựa chọn chuyến chịu ràng buộc năng lực, phải xác định ranh giới giữa “đã có đích chia” và “đã được xác nhận lên chuyến”.

### 8.5. Giao một phần và COD không được biến đổi theo việc chia lại

Một đơn có hai kiện, một kiện đã giao còn kiện kia được chia lại tại hub. Thay phiên bản mạng cho kiện còn lại không được đổi trạng thái kiện đã giao, không tạo lại lần giao và không xóa bằng chứng giao hàng.

Tương tự, chuyển từ `HUB-B` sang `HUB-C` không tự làm thay đổi số tiền COD phải thu hoặc số tiền đã thu. Nếu phát hiện lệch COD, phải đối chiếu bảng kê và bằng chứng thu theo quy trình tài chính liên quan. Nhật ký chia chọn chỉ hỗ trợ xác định hành trình và trách nhiệm giữ kiện; nó không thay thế bằng chứng giao hàng hay chứng từ thu tiền.

## 9. Dấu vết, trách nhiệm và cách điều tra một kiện đi sai

Khi kiện đến nhầm điểm, câu hỏi “đang dùng phiên bản nào?” phải được trả lời ở cấp quyết định cụ thể. Một báo cáo chỉ ghi phiên bản hiện tại của hệ thống không đủ giải thích sự việc hôm trước.

Có thể lần theo chuỗi:

```text
Dữ kiện đích đã xác nhận
  → Phiên bản và quy tắc đã chọn
  → Quyết định chia hiển thị/in cho nhân viên
  → Quét đưa vào/ra vật chứa
  → Đóng bao, danh sách kiện và dấu niêm phong nếu có
  → Kiểm tra chặng trước xuất
  → Bàn giao thực tế và bên nhận trách nhiệm
```

| Vai trò tham khảo | Trách nhiệm cần phân định |
|---|---|
| Đơn vị quản lý mạng tuyến | Nội dung ánh xạ, phạm vi, hiệu lực, chính sách chuyển tiếp |
| Điều hành hub | Sẵn sàng mặt bằng/cửa chia, xử lý hàng dở, cho phép mở lại bao theo quyền |
| Nhân viên chia chọn | Thực hiện và quét xác nhận đúng kiện, đúng vật chứa, báo chỉ dẫn không khớp thực tế |
| Điều hành trung chuyển/bàn giao | Kiểm tra chặng, chuyến, danh sách và điều kiện xuất |
| Nhóm quản trị hệ thống | Phân phối đúng cấu hình, bảo toàn nhật ký, kiểm soát quyền và cảnh báo |
| Chủ xử lý ngoại lệ | Quyết định cách xử lý kiện đang giữ, tránh ngoại lệ không có người chịu trách nhiệm |

Tên vai trò thực tế tùy doanh nghiệp. Yêu cầu quan trọng là không để trách nhiệm phê duyệt mạng tuyến bị lẫn với quyền quét kiện hoặc quyền xác nhận bàn giao.

Một chuỗi điều tra nên tách bốn khả năng:

1. **Sai dữ kiện đầu vào:** vùng đích chưa cập nhật hoặc xác định sai kiện.
2. **Sai quyết định:** chọn nhầm phiên bản, quy tắc hoặc sơ đồ cửa không tương thích.
3. **Sai thực hiện:** quyết định đúng nhưng kiện vào sai bao, nhãn cũ còn dùng hoặc bị đưa lên sai chuyến.
4. **Sai ghi nhận:** hàng đi đúng nhưng nhật ký thiếu, gửi trùng hoặc cập nhật sai thứ tự.

Cách sửa của bốn loại lỗi khác nhau. Đổi mạng tuyến không sửa được lỗi quét vào nhầm bao; sửa nhật ký cũng không làm kiện thực tế đổi vị trí.

## 10. Tiêu chí nghiệm thu theo bằng chứng vận hành

Các tiêu chí sau dùng chính sách và dữ kiện tại mục 3 và mục 5. Khi triển khai thực tế, cần thay các mã, thời hạn và quyền thao tác bằng quyết định của doanh nghiệp.

| Mã | Điều kiện và thao tác | Kết quả cần quan sát |
|---|---|---|
| AC01 | Quét trực tuyến kiện `Z17` tại `HUB-A` lúc 13:58, đúng dịch vụ `STANDARD` | Tạo một quyết định dùng `NET-17`/`SORT-17`, đi `HUB-B`, cửa `L04`; lưu `t_ref` và mã sự kiện |
| AC02 | Cùng điều kiện, xác nhận quét đúng 14:00 | Chỉ `NET-18` đủ điều kiện; đi `HUB-C`, cửa `L09`, không phụ thuộc màn hình đã mở từ lúc nào |
| AC03 | Thiết bị có `NET-18` từ 13:30, quét lúc 13:40 | Không dùng sớm `NET-18`; phiên bản tải xuống không thay thế điều kiện hiệu lực |
| AC04 | Quét `Z25` lúc 14:02, cửa vẫn là `L06` | Lưu `NET-18` và quy tắc thuộc bản đó, không giữ `NET-17` chỉ vì kết quả giống nhau |
| AC05 | Gửi lại sau 14:00 cùng sự kiện đã được chấp nhận lúc 13:58, nội dung không đổi | Trả lại kết quả cũ; không tạo quyết định mới, không tăng số kiện và không tự chuyển tuyến |
| AC06 | Cùng mã sự kiện nhưng đổi mã kiện hoặc vùng đích | Phát hiện xung đột; không ghi đè quyết định đã chấp nhận, có dấu vết để xử lý |
| AC07 | Hai phiên bản cùng đủ điều kiện cho một phạm vi và thời điểm | Không phát hành quyết định mới tùy ý; hiển thị lỗi cấu hình và giữ kiện có quản lý |
| AC08 | Một phiên bản đúng nhưng có hai quy tắc cùng ưu tiên cùng khớp | Chặn kết quả không phân định được; ghi nhận các quy tắc liên quan |
| AC09 | Sau 14:00, xuất bao đi `HUB-B` có kiện `Z17` chưa bàn giao | Chặn theo chính sách chuyển tiếp không gia hạn; không coi quyết định trước 14:00 là giấy phép xuất hiện tại |
| AC10 | Chuyển `P001` từ bao cũ sang bao đi `HUB-C` | Có quét ra/vào, quyết định thay thế và liên kết lịch sử; số lượng hai bao khớp; kiện không thuộc hai bao đang hiệu lực |
| AC11 | Sự kiện cũ đến sau khi đã hoàn tất chuyển tuyến | Giữ để đối soát nhưng không phục hồi đích cũ hoặc vị trí cũ; không tạo thêm lần xử lý ngoài ý muốn |
| AC12 | Thiết bị chỉ có `NET-17`, quét ngoại tuyến lúc 14:02 rồi đồng bộ 14:12 | Không hợp thức hóa quyết định cũ bằng cách lùi giờ; xác minh vị trí và xác nhận lại trước khi cho xuất |
| AC13 | Quyết định kiện dùng `NET-18`/`SORT-18`, vật chứa chỉ chấp nhận đích khác | Không xác nhận đưa kiện vào vật chứa đó; thông báo bất tương thích đủ để nhân viên chọn đúng luồng |
| AC14 | Đổi địa chỉ đã được xác nhận khi kiện chưa bàn giao | Phát hiện quyết định dùng dữ liệu đích cũ; chỉ thay bằng luồng có lịch sử và kiểm soát vật lý, không sửa âm thầm |
| AC15 | Một đơn có hai kiện, chỉ một kiện đổi tuyến tại hub | Chỉ kiện thuộc phạm vi được xử lý; không đổi trạng thái giao hoặc COD của kiện còn lại |
| AC16 | Một kiện đã bàn giao trước 14:00, sau đó phát sinh truy vấn mạng hiện tại | Truy được phiên bản và đích đã dùng lúc bàn giao; không viết lại lịch sử theo `NET-18` |

Không chỉ kiểm tra màn hình trả về đúng số cửa. Bằng chứng nghiệm thu cần bao gồm quyết định đã lưu, sự kiện quét, quan hệ vật chứa và kết quả kiểm tra trước bàn giao. Với tình huống chuyển tuyến, phải đối chiếu cả số lượng vật chứa cũ lẫn mới.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Chọn bản tải xuống gần nhất thay cho bản đúng hiệu lực | Nhầm phân phối cấu hình với quyền áp dụng; kiện quét trước 14:00 có thể bị đẩy sớm sang `HUB-C` | Sai: đã tải `NET-18` nên dùng ngay. Đúng: lọc phạm vi, trạng thái và khoảng hiệu lực chứa `t_ref`; kiểm thử cả 13:59:59 và 14:00:00 |
| Chỉ lưu `L09`, không lưu hub, mạng và sơ đồ cửa | Cùng số cửa có thể chỉ đích khác nhau sau khi đổi mặt bằng; không giải thích được lịch sử | Lưu `HUB-A`, `NET-18`, `SORT-18`, mã quy tắc và điểm đi tiếp cùng quyết định; giữ cấu hình lịch sử để tra lại |
| Sửa đích ở cấp đơn rồi lan sang mọi kiện | Nhầm hồ sơ tổng hợp với đơn vị xử lý vật lý; kiện đã bàn giao bị viết lại tuyến | Gắn quyết định với mã kiện và vòng xử lý; cấp đơn chỉ tổng hợp. Kiện đã giao phải giữ nguyên lần giao, bằng chứng giao và tham chiếu COD |
| Tính lại tuyến khi nhận bản gửi lại của cùng sự kiện | Dùng thao tác gửi lại như một lần quét mới; vừa tăng đếm vừa thay quyết định mà chưa chuyển hàng | Cùng mã và nội dung thì trả kết quả cũ; khác nội dung thì chặn xung đột. Muốn đổi tuyến phải có quy trình và quyết định thay thế riêng |
| Đổi nhãn/cửa trên màn hình nhưng để kiện trong bao cũ | Không phân biệt chỉ dẫn với bằng chứng vật lý; bao mới có danh sách nhưng thiếu hàng | Giữ xuất, quét ra bao cũ, vô hiệu nhãn cũ, tạo bản thay thế và quét vào bao mới; đối chiếu số lượng cả hai bao trước bàn giao |
| Cho xuất vì bao đóng trước giờ đổi mạng | Nhầm thời điểm đóng bao với thời điểm được phép bàn giao; bỏ qua chính sách không gia hạn | Kiểm tra chính sách chuyển tiếp tại lúc xuất. Bao đóng trước 14:00 nhưng chưa bàn giao phải giữ và mở lại theo quyền nếu cần |
| Lấy giờ nhận đồng bộ làm thứ tự di chuyển hoặc lùi giờ để hợp thức hóa bản cũ | Bỏ qua nhân quả sự kiện và trạng thái ngoại tuyến; kiện có thể bị kéo ngược vị trí hoặc thuộc hai bao | Giữ cả giờ thao tác và giờ tiếp nhận, tham chiếu sự kiện tiền đề; chờ đối soát khi thiếu quét ra. Chỉ xác nhận quyết định trực tuyến theo chính sách, không sửa giờ lịch sử |

## Bài thực hành

Tất cả bài dùng ngày **12/08/2026, UTC+07:00**, phạm vi hàng đi `STANDARD` tại `HUB-A`, bảng mạng và chính sách không gia hạn ở mục 5. Mỗi bài là một ca độc lập; không cộng dồn trạng thái hoặc số lượng giữa các bài.

1. **Chọn phiên bản và tách lớp đích.** Ba kiện chưa có quyết định được máy chủ xác nhận trực tuyến: `Q01` vùng `Z17` lúc 13:59:59, `Q02` vùng `Z17` lúc 14:00:00, `Q03` vùng `Z25` lúc 14:01:00. Thiết bị đã tải cả hai bản từ 13:30. Lập bảng ba dòng gồm mã kiện, mạng, sơ đồ cửa, điểm đi tiếp và cửa chia; giải thích vì sao cửa không đổi vẫn phải lưu phiên bản mới.

2. **Gửi lại đúng ranh giới chuyển mạng.** Một kiện `Z17` được quét trực tuyến lúc 13:59:50. Máy chủ đã chấp nhận và trả đích `HUB-B`/`L04`. Do màn hình mất phản hồi, thiết bị gửi lại chính sự kiện đó lúc 14:00:10. Kiện chưa vào bao. Nêu kết quả trả cho lần gửi lại, số quyết định được tạo và điều kiện trước khi tiếp tục đưa kiện vào luồng xuất.

3. **Bao đã đóng nhưng chưa bàn giao.** Một kiện `Z17` đã vào bao đi `HUB-B` lúc 13:58. Bao đóng lúc 13:59, nhưng chuẩn bị bàn giao lúc 14:03. Xác định có thể cho đi hay không; lập chuỗi bằng chứng tối thiểu để đổi sang `HUB-C`, bao gồm thẩm quyền mở lại, quan hệ bao và đối soát số lượng.

4. **Chỉ dẫn ngoại tuyến.** Thiết bị còn `NET-17`, mất kết nối từ 13:50. Nó quét một kiện `Z17` lúc 14:02 và chỉ dẫn cửa `L04`. Đến 14:12 đồng bộ lại; kiện vẫn nằm ở khu chờ. Lập danh sách dữ kiện cần giữ và các bước tạo quyết định được phép sử dụng; chỉ ra trường hợp nào phải chặn xuất dù màn hình đã có chỉ dẫn.

5. **Thiết kế kiểm soát nhiều kiện cùng đơn.** Một đơn có hai kiện đến `Z17`. Kiện thứ nhất đã được bàn giao trước 14:00 theo `NET-17`; kiện thứ hai mới được quét trực tuyến lúc 14:01. Hệ thống dự kiến sửa trường “đích tiếp theo” ở cấp đơn thành `HUB-C`, rồi áp cho cả hai kiện. Chỉ ra sai sót, đề xuất mức dữ liệu quản lý riêng và viết hai tiêu chí Given–When–Then: một về lịch sử bàn giao, một về việc không tạo kết quả giao hoặc biến động COD khi chia chọn.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. **Chọn phiên bản:**

   | Kiện | Mạng | Sơ đồ cửa | Điểm đi tiếp | Cửa chia |
   |---|---|---|---|---|
   | `Q01` | `NET-17` | `SORT-17` | `HUB-B` | `L04` |
   | `Q02` | `NET-18` | `SORT-18` | `HUB-C` | `L09` |
   | `Q03` | `NET-18` | `SORT-18` | `HUB-D` | `L06` |

   Khoảng hiệu lực bao gồm đầu, không bao gồm cuối nên đúng 14:00 chỉ dùng `NET-18`. `Q03` vẫn lưu bản mới để truy đúng nguồn quy tắc; trùng tên cửa không chứng minh trùng cấu hình. Việc tải từ 13:30 chỉ là chuẩn bị, không thay đổi mốc áp dụng.

2. **Gửi lại:** Chỉ có một quyết định đã chấp nhận, dùng `NET-17`; trả lại kết quả cũ và không tăng số đếm. Tuy nhiên, chính sách từ 14:00 cấm phát hành bàn giao mới trên chặng cũ cho `Z17`. Trước khi tiếp tục đưa kiện vào luồng xuất, phải kiểm tra điều kiện hiện tại và chuyển tuyến có dấu vết sang `NET-18` khi phù hợp. Vì cơ chế chống gửi trùng bảo toàn kết quả cũ, nó không phải nơi âm thầm tạo quyết định thay thế.

3. **Bao đã đóng:** Không được xuất; đóng bao trước 14:00 không phải ngoại lệ được duyệt. Cần giữ bao, kiểm tra chưa bàn giao, mở lại theo quyền, ghi dấu niêm phong nếu có, quét kiện ra, tạo quyết định thay thế có lý do, xử lý nhãn cũ, quét vào bao đúng đích, đối soát số lượng hai bao và kiểm tra lại trước xuất. Nếu chỉ biết thời điểm đóng mà chưa rõ đã bàn giao hay chưa, phải xác minh trạng thái trách nhiệm trước khi thao tác. Chuỗi này cần thiết vì thay đích phần mềm không tự di chuyển kiện.

4. **Ngoại tuyến:** Giữ giờ thao tác, giờ tiếp nhận, thông tin đồng hồ và cấu hình trên thiết bị, chỉ dẫn tạm đã hiển thị cùng vị trí thực tế của kiện. Chỉ dẫn `L04` chưa được xác nhận nên không đủ quyền xuất. Sau xác minh kiện còn ở khu chờ, xác nhận trực tuyến theo thời điểm hiện tại để chọn `NET-18` / `SORT-18`, đi `HUB-C`, cửa `L09`; lưu quyết định mới với liên kết tới nhật ký ngoại tuyến. Không sửa giờ để hợp thức hóa `NET-17`, vì như vậy sẽ che mất việc dùng cấu hình cũ lúc mất kết nối.

5. **Nhiều kiện:** Quyết định chia và bằng chứng bàn giao phải gắn với từng kiện, vòng xử lý và mã sự kiện; cấp đơn chỉ tổng hợp tiến độ. Kiện đã bàn giao giữ lịch sử theo `NET-17`; kiện quét lúc 14:01 chọn `NET-18`. Hai tiêu chí có thể viết:
   - **Given** kiện thứ nhất đã bàn giao theo `NET-17`, **When** kiện thứ hai được chốt theo `NET-18`, **Then** truy vấn lịch sử kiện thứ nhất vẫn trả mạng, điểm đi tiếp và bằng chứng bàn giao gốc. Điều này ngăn ghi đè hành trình của kiện không còn tại hub.
   - **Given** hồ sơ giao và COD của đơn đang có các giá trị đã xác nhận, **When** kiện thứ hai chỉ được chia chọn sang `HUB-C`, **Then** không tạo lần giao hoặc bằng chứng giao thành công, không đổi COD phải thu/đã thu; nếu có lệch tiền thì mở đối soát riêng theo bảng kê và chứng từ. Chia chọn chứng minh xử lý tại hub, không chứng minh giao hoặc thu tiền.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cần lưu cả phiên bản mạng và phiên bản sơ đồ cửa khi hai cấu hình có vòng đời riêng?
2. Nếu cấu hình có hai phiên bản cùng đủ điều kiện cho một phạm vi tại `t_ref`, có thể chọn mã phiên bản lớn hơn không? Vì sao?
3. Khi nào hai lần quét cùng mã kiện không được coi là quét trùng?
4. Tại sao việc hết hiệu lực chọn cho quyết định mới không đủ để kết luận phải đổi mọi kiện đã chia?
5. Nếu sự kiện vào bao mới đến trước sự kiện ra bao cũ, hệ thống nên làm gì với quan hệ vật chứa hiện hành?
6. Nhật ký chia chọn, bằng chứng giao hàng và bảng kê COD trả lời những câu hỏi khác nhau nào khi một đơn mới giao được một phần?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Phiên bản mạng giải thích điểm đi tiếp, còn phiên bản sơ đồ cửa giải thích vị trí thao tác trong hub. Cần cả hai và quan hệ tương thích vì một mạng đúng đi kèm sơ đồ cửa cũ vẫn có thể chỉ nhân viên tới sai cửa.
2. Không, trừ khi đã có quy tắc phân định được phê duyệt và chứng minh áp dụng được. Nếu bài toán yêu cầu đúng một phiên bản thì đây là xung đột phải chặn trong phạm vi ảnh hưởng; mã lớn hơn không chứng minh được quyền áp dụng.
3. Khi có một vòng xử lý mới hợp lệ, chẳng hạn kiện được quét ra khỏi bao để chia lại, với sự kiện và chuỗi bằng chứng riêng. Dùng mỗi mã kiện hoặc khoảng cách vài giây sẽ nhầm thao tác thật với gửi lại của cùng một sự kiện.
4. Phải xét chính sách chuyển tiếp và việc đã bàn giao hay chưa. Một phiên bản có thể không được chọn cho quyết định mới nhưng hàng đã xử lý vẫn có luồng được duyệt; riêng ví dụ bài này cấm bàn giao mới từ 14:00 nên hàng chưa bàn giao thuộc phạm vi phải giữ lại, không sửa lịch sử hàng đã đi.
5. Giữ nhật ký nhận được nhưng chờ đối soát hoặc chặn xác nhận quan hệ bao mới khi thiếu tiền đề. Chỉ cập nhật quan hệ hiện hành theo chuỗi nhân quả đã kiểm chứng; không tạo hai quan hệ bao đang hiệu lực rồi trông chờ đồng bộ tự sửa.
6. Nhật ký chia cho biết kiện được chỉ đi đâu, vào/ra bao nào và ai giữ trách nhiệm qua bàn giao. Bằng chứng giao cho biết lần giao và kiện nào đã được người nhận nhận; bảng kê COD cùng chứng từ thu giúp đối chiếu tiền phải thu, đã thu và đã nộp theo chính sách. Vì vậy, chia lại kiện chưa giao không thể tự sửa kết quả giao hoặc tiền của kiện đã giao.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Mỗi quyết định xác định được đúng mã kiện và vòng xử lý; mã vận đơn nhiều kiện không bị áp chung khi chưa nhận diện đủ.
- [ ] Phạm vi gồm hub, chiều hàng, dịch vụ và vùng đích được kiểm tra trước khi chọn phiên bản.
- [ ] `t_ref` có ngày, múi giờ, cơ sở chọn; kiểm thử hai phía và đúng ranh giới 14:00 cho kết quả duy nhất.
- [ ] Cấu hình đã tải nhưng chưa hiệu lực không được dùng sớm; thiếu hoặc trùng phiên bản/quy tắc có nơi giữ kiện và chủ xử lý.
- [ ] Quyết định lưu mạng, quy tắc, sơ đồ cửa tương thích và bản dữ kiện đích; cấu hình đã sử dụng vẫn truy được sau thay đổi.
- [ ] Gửi lại cùng mã/nội dung không tăng số quyết định, số kiện hoặc thành viên bao; cùng mã khác nội dung bị báo xung đột.
- [ ] Chỉ dẫn ngoại tuyến được phân biệt với quyết định đã chấp nhận; hàng chưa xác nhận không được dùng chỉ dẫn tạm để xuất.
- [ ] Chuyển tuyến có phê duyệt, quét ra/vào và vô hiệu nhãn cũ; đối soát cả hai bao, không có hai quan hệ bao đang hiệu lực.
- [ ] Sự kiện muộn được giữ để đối soát nhưng không kéo lùi vị trí hoặc khôi phục quyết định đã bị thay thế.
- [ ] Trước bàn giao có kiểm tra chặng và chính sách chuyển tiếp; bao đóng trước giờ chuyển mạng không tự được miễn kiểm tra.
- [ ] Kiện đã bàn giao giữ nguyên nguồn quyết định và bên nhận trách nhiệm; không tạo quét giả ở hub đã giao đi.
- [ ] Chia lại một kiện không sửa lịch sử giao, tạo lần giao hoặc tự điều chỉnh COD của đơn/kiện; lệch tiền chuyển sang đối soát chứng từ riêng.

## Kết luận

Gắn đích chia chọn với phiên bản mạng tuyến là bảo đảm mỗi chỉ dẫn vận hành đều có nguồn quy tắc, mốc áp dụng và bằng chứng thực hiện rõ ràng. Một yêu cầu tốt phải trả lời được đồng thời ba câu: **vì sao kiện được chỉ đến đích này, kiện thực tế đang ở đâu, và còn được phép bàn giao theo đích đó hay không**.

Chỉ đổi bảng ánh xạ chưa đủ. Cần bảo toàn quyết định lịch sử, kiểm soát hàng đang xử lý dở, đồng bộ ý nghĩa giữa cửa chia và chặng tiếp theo, xử lý quét trùng cùng sự kiện muộn, và xác nhận lại bằng quan hệ vật chứa cùng bằng chứng bàn giao.

## Tài liệu tham khảo

1. [GS1 — EPCIS Standard](https://ref.gs1.org/standards/epcis/)
   Tra cứu mô hình sự kiện truy xuất, thời điểm sự kiện và ghi nhận, vị trí cùng sự kiện tập hợp/tách đơn vị logistics để thiết kế dấu vết kiện–bao và đối soát sự kiện đến muộn.
2. [GS1 — Core Business Vocabulary Standard](https://ref.gs1.org/standards/cbv/)
   Tra cứu từ vựng bước nghiệp vụ và tình trạng trong sự kiện EPCIS; hỗ trợ phân biệt thông tin chia chọn, đóng gói và bàn giao thay vì dùng một trạng thái chung không rõ nghĩa.
3. [GS1 — Serial Shipping Container Code (SSCC)](https://www.gs1.org/standards/id-keys/sscc)
   Tra cứu nhận diện đơn vị logistics như kiện, pallet hoặc đơn vị gom hàng; dùng để phân tích khóa nhận diện vật chứa và quan hệ với mã kiện trong nhật ký quét.

Các nguồn trên hỗ trợ chuẩn hóa nhận diện và bằng chứng sự kiện, không quy định doanh nghiệp phải chốt mạng tuyến theo giờ máy chủ hoặc cấm bàn giao từ 14:00. Khoảng hiệu lực, tổ hợp mạng–sơ đồ cửa và chính sách chuyển tiếp trong bài là thiết kế giả định cần được chủ quản khai thác phê duyệt khi áp dụng thực tế.
