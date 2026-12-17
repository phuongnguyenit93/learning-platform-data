# Ghi nhận hoàn tất giao khi đủ bằng chứng bắt buộc

> **Trọng tâm bài học:** Chỉ công nhận hoàn tất giao cho đúng kiện và lần giao khi bộ bằng chứng bắt buộc của chính sách dịch vụ đã hợp lệ. **Nguyên tắc cốt lõi:** Tách sự thật bàn giao hàng, tình trạng POD và nghĩa vụ COD; bản tin đến trễ, gửi trùng hoặc phê duyệt thiếu ảnh không được làm sai phạm vi hàng hay khoản tiền đã thu.

## Mục tiêu học tập

- Xác định đối tượng được hoàn tất: kiện hàng, phần hàng được phép tách, hay toàn bộ vận đơn.
- Lập ma trận bằng chứng theo dịch vụ, kết quả giao và nghĩa vụ COD.
- Chuyển yêu cầu “phải có bằng chứng giao hàng” thành các quy tắc kiểm tra cụ thể.
- Tách kết quả bàn giao hàng, tình trạng bằng chứng và tình trạng tiền thu hộ.
- Đặc tả cách xử lý giao một phần, quét trùng, sự kiện sai thứ tự, mất kết nối và chênh lệch COD.
- Viết tiêu chí nghiệm thu có thể kiểm chứng bằng nhật ký quét mã, hồ sơ giao hàng và bảng kê thu hộ.


## 1. Hoàn tất giao là một quyết định nghiệp vụ có căn cứ

Trong chặng giao cuối, một nút “Đã giao” chỉ là yêu cầu cập nhật. Nó không tự chứng minh rằng đúng kiện đã được giao cho đúng người, vào một lần giao hợp lệ và đã xử lý nghĩa vụ thu hộ theo dịch vụ. Nếu cho phép đóng giao chỉ từ thao tác của nhân viên, hệ thống có thể ngừng xử lý một kiện vẫn còn trên xe, báo hoàn tất cả đơn mới giao một phần hoặc ghi nhận đã thu tiền chỉ vì có ảnh giao hàng.

**Ghi nhận hoàn tất giao** là quyết định chấp nhận kết quả giao của một phạm vi hàng cụ thể khi các điều kiện nghiệp vụ và bằng chứng bắt buộc đều đạt. Bài học này tập trung phân tích quyết định đó trong vận hành logistics: nhân viên giao nhận cung cấp gì, hệ thống kiểm tra gì, ai xử lý ngoại lệ và trạng thái nào được phép thay đổi.

Các mã và số tiền trong bài là dữ liệu minh họa. Không có một bộ ảnh, chữ ký hay vị trí bắt buộc chung cho mọi doanh nghiệp; yêu cầu thực tế phải được xác lập trong chính sách dịch vụ của đơn vị vận hành.

## 2. Xác định đúng đơn vị được đóng giao

### 2.1. Không dùng lẫn đơn hàng, kiện hàng, vận đơn và lần giao

| Khái niệm | Ý nghĩa khi xét hoàn tất giao | Sai lầm cần tránh |
|---|---|---|
| Đơn hàng | Nhu cầu mua hoặc giao của khách hàng; có thể được đáp ứng bằng nhiều kiện, nhiều đợt | Một kiện đã giao làm cả đơn chuyển sang hoàn tất |
| Kiện hàng | Đơn vị vật lý được đóng gói, nhận diện và bàn giao | Quét mã một kiện được hiểu là đã bàn giao tất cả kiện cùng đơn |
| Vận đơn | Hồ sơ vận chuyển, chứa phạm vi hàng và cam kết dịch vụ theo mô hình doanh nghiệp | Mặc định vận đơn luôn đồng nghĩa với một kiện |
| Lần giao | Một lần thực hiện giao tại một thời điểm, có người thực hiện và kết quả riêng | Lấy ảnh của lần giao trước để hợp thức hóa lần giao hiện tại |
| Bằng chứng giao hàng, thường gọi là POD | Tập thông tin và tài liệu chứng minh việc bàn giao cho phạm vi hàng đã xác định | Coi có một ảnh bất kỳ là đủ để đóng giao |

Quan hệ vận đơn với kiện phải lấy từ mô hình vận hành đang áp dụng, không đoán theo cách đặt mã. Một hệ thống có thể dùng vận đơn bao nhiều kiện; hệ thống khác có vận đơn riêng cho từng kiện và một mã nhóm chung.

Một lần giao có thể xử lý nhiều kiện, nhưng mỗi kết quả phải chỉ rõ phạm vi áp dụng. Nếu K01 được nhận và K02 bị từ chối, kết quả của cùng lần giao là hai kết quả cấp kiện khác nhau. Trạng thái vận đơn và đơn hàng là kết quả tổng hợp theo quy tắc, không phải sao chép nguyên trạng thái của K01.

### 2.2. Quyết định giao một phần phải có trước khi thiết kế bằng chứng

Cần chốt “một phần” là giao một số kiện nguyên vẹn hay giao một số sản phẩm bên trong kiện. Hai tình huống có cách kiểm soát khác nhau:

- **Giao một số kiện:** từng kiện có mã, kết quả nhận hoặc không nhận và phần tiền COD đã phân bổ.
- **Giao một phần bên trong kiện:** chỉ được hỗ trợ nếu dịch vụ cho phép mở, kiểm, tách hàng và có cách ghi nhận số lượng, tình trạng, phần hàng còn lại cùng trách nhiệm bảo quản. Không tự suy rằng nhân viên có quyền mở kiện.

Trong bài, giao một phần chỉ là giao một số kiện nguyên vẹn. Không có nghiệp vụ mở kiện và không tự tính lại tiền theo lời trao đổi tại điểm giao.

## 3. Tách ba trục trạng thái để phản ánh đúng sự thật

Một trạng thái duy nhất như “Đã giao” không đủ thể hiện mọi vấn đề. Nên đặc tả riêng ba trục:

| Trục | Ví dụ giá trị | Câu hỏi được trả lời |
|---|---|---|
| Kết quả bàn giao hàng | Chưa bàn giao; khai báo đã bàn giao; bàn giao được xác nhận; người nhận từ chối | Hàng đang ở đâu, ai đã nhận trách nhiệm? |
| Tình trạng bằng chứng | Chưa đủ; đang kiểm tra; hợp lệ; không hợp lệ; chờ duyệt ngoại lệ | Hồ sơ có đủ căn cứ để công nhận kết quả không? |
| Tình trạng COD | Không áp dụng; chưa xác nhận thu; đã xác nhận thu; đã bàn giao tiền; có chênh lệch đối soát | Nghĩa vụ thu và luân chuyển tiền đến đâu? |

Ví dụ, nhân viên khai báo đã trao kiện nhưng ảnh bắt buộc chưa đồng bộ. Hệ thống ghi nhận **khai báo đã bàn giao, chờ bằng chứng**, không tuyên bố giao thất bại và cũng chưa công nhận hoàn tất. Trạng thái này phải đưa vào danh sách xử lý, vì tự động giao lại có thể làm phát sinh thu tiền lần hai hoặc tiếp xúc không cần thiết với người đã nhận hàng.

Tương tự, kiện đã được xác nhận giao và thu đủ COD nhưng nhân viên chưa nộp tiền về điểm thu. Đó là **đã giao, đã thu, chưa bàn giao tiền**, không phải chưa giao. Chênh lệch khi nộp tiền sau đó là vấn đề đối soát và trách nhiệm tài chính; không tự đảo kết quả bàn giao hàng đã có bằng chứng hợp lệ.

### Điều kiện quyết định ở cấp kiện

Với chính sách dịch vụ đang có hiệu lực, có thể mô tả:

```text
Được công nhận hoàn tất giao cho kiện K trong lần giao A khi:
  K thuộc phạm vi hợp lệ của A;
  người thực hiện có quyền ghi nhận kết quả cho A;
  việc bàn giao được khai báo theo cách dịch vụ cho phép;
  tất cả bằng chứng bắt buộc của K và A đều hợp lệ;
  nếu có COD: đã xác nhận thu đúng số tiền phải thu của phạm vi được nhận;
  không có xung đột nghiệp vụ chưa được giải quyết;
  hoặc có quyết định ngoại lệ hợp lệ, đúng phạm vi được phép thay thế.
```

Quyết định ngoại lệ không phải quyền bỏ qua mọi điều kiện. Không thể dùng phê duyệt thiếu ảnh để xóa bỏ một khoản COD còn thiếu hoặc xác nhận một kiện chưa được giao.

## 4. Chuyển chính sách POD thành ma trận bằng chứng

### 4.1. Phân biệt có tệp với có bằng chứng hợp lệ

Một hồ sơ có tệp đính kèm chưa có nghĩa là hồ sơ đạt. Với mỗi loại bằng chứng, BA cần mô tả:

1. **Nguồn tạo:** ứng dụng giao nhận, xác nhận từ người nhận, cổng thanh toán hay người kiểm soát.
2. **Phạm vi:** kiện nào, lần giao nào, phần tiền nào.
3. **Nội dung phải có:** ví dụ mã xác nhận đã được kiểm tra hoặc chứng từ thu tiền có số tiền khớp.
4. **Điều kiện sử dụng:** còn hiệu lực, chưa bị thu hồi, không gắn nhầm lần giao.
5. **Tình trạng truy xuất:** tệp đã được nhận và đọc được, không chỉ có đường dẫn chờ tải lên.
6. **Quy tắc thay thế:** khi nào được dùng bằng chứng khác, ai phê duyệt, có cần xác minh bổ sung không.

Ảnh kiện tại một cửa ra vào không tự chứng minh người nhận đã nhận. Nhật ký quét mã chứng minh một thao tác nhận diện, không tự chứng minh bàn giao. Chữ ký điện tử ghi trong ứng dụng có thể là một loại bằng chứng theo dịch vụ, nhưng không nên mặc định đó là yêu cầu pháp lý hay đủ giá trị cho mọi tranh chấp.

### 4.2. Ví dụ ma trận chính sách

Bảng dưới là **chính sách minh họa**, không phải quy định áp dụng cho mọi tuyến giao:

| Kịch bản | Bằng chứng bàn giao yêu cầu | Kiểm tra bổ sung | Kết quả khi thiếu |
|---|---|---|---|
| Giao trực tiếp, không COD | Quét đúng kiện; ghi nhận người nhận theo vai trò cho phép; xác nhận nhận bằng mã hoặc chữ ký theo gói dịch vụ | Gắn đúng lần giao; xác nhận chưa bị dùng sai phạm vi | Chờ bổ sung, chưa công nhận hoàn tất |
| Giao trực tiếp, có COD tiền mặt | Bộ bàn giao như trên; xác nhận số tiền thực thu và bản ghi thu hộ | Số tiền khớp phần COD phải thu; mã giao dịch thu không trùng | Chờ xác minh thu tiền |
| Giao có COD qua phương thức điện tử được hỗ trợ | Bộ bàn giao; tham chiếu giao dịch và xác nhận thành công từ nguồn thanh toán được chấp nhận | Không dùng riêng ảnh chụp màn hình chuyển khoản của người nhận làm kết luận thanh toán thành công | Chờ xác nhận thanh toán |
| Giao một số kiện của vận đơn | Bằng chứng nhận gắn từng kiện được nhận hoặc danh sách kiện được xác nhận rõ ràng | Giao một phần được phép; COD có phân bổ được duyệt; các kiện còn lại có kết quả riêng | Không đóng toàn bộ vận đơn |
| Đặt hàng tại vị trí được chỉ định | Chỉ dẫn giao không tiếp xúc được chấp thuận trước, phạm vi kiện, ảnh tại vị trí cho phép và thông tin khác theo dịch vụ | Không có COD chưa thanh toán; không tự coi vị trí bỏ hàng là người nhận | Từ chối cách hoàn tất này nếu không thuộc dịch vụ |

Nếu gói dịch vụ yêu cầu ảnh, cần nói ảnh phải cho thấy điều gì. “Có ảnh” là yêu cầu yếu; “ảnh thể hiện kiện đã đặt tại vị trí được chỉ định, gắn đúng lần giao, đã tải lên thành công” có thể kiểm tra được hơn. Không yêu cầu chụp khuôn mặt, giấy tờ tùy thân, màn hình ngân hàng hoặc toàn bộ không gian nhà ở chỉ để lấp chỗ trống trong đặc tả.

### 4.3. Quy định rõ các quan hệ AND và OR

“Có mã xác nhận hoặc chữ ký, đồng thời có ảnh” khác hoàn toàn với “có một trong ba”. Có thể diễn đạt chính sách minh họa như sau:

```text
POD hợp lệ =
  quét kiện hợp lệ
  AND người nhận thuộc vai trò được phép
  AND (mã nhận hàng đã kiểm tra OR chữ ký được chấp nhận)
  AND ảnh giao hàng hợp lệ, nếu gói dịch vụ yêu cầu ảnh
  AND bằng chứng COD hợp lệ, nếu phạm vi nhận hàng có COD
```

Mã nhận hàng phải được đối chiếu theo phạm vi thiết kế. Không đưa mã bí mật nguyên văn vào nhật ký hỗ trợ. Nếu một mã xác nhận cho nhiều kiện, màn hình người nhận và bản ghi kết quả phải xác định danh sách kiện; không tự mở rộng mã cho kiện phát sinh thêm sau khi xác nhận.

## 5. Hồ sơ tối thiểu phục vụ quyết định

Không nhất thiết lưu mọi chi tiết vào một bản ghi. Điều quan trọng là liên kết truy vết được, có chủ thể chịu trách nhiệm và không thu thập vượt nhu cầu.

| Nhóm dữ liệu | Nội dung cần xác định trong đặc tả | Mục đích kiểm tra |
|---|---|---|
| Phạm vi hàng | Mã vận đơn, mã kiện, danh sách kiện trong kết quả, số lượng nếu được hỗ trợ | Chống đóng nhầm hoặc đóng vượt phạm vi |
| Lần giao | Mã lần giao, tuyến hoặc nhiệm vụ giao, nhân viên được phân công | Phân biệt các lần giao và trách nhiệm |
| Sự kiện | Mã sự kiện, loại sự kiện, thời điểm xảy ra, thời điểm hệ thống tiếp nhận, nguồn gửi | Xử lý trùng, trễ và sai thứ tự |
| Xác nhận người nhận | Vai trò như người nhận chỉ định hoặc người nhận thay được phép; tham chiếu kết quả xác nhận | Kiểm tra cách nhận được chấp thuận |
| Bằng chứng | Mã bằng chứng, loại, phạm vi, thời điểm thu thập, trạng thái tải và kiểm tra | Không coi tệp chưa nhận hoặc ảnh nhầm là đạt |
| COD | Số phải thu theo phạm vi; số thực thu; phương thức; mã bản ghi thu; kết quả xác minh | Chống thiếu tiền, thu trùng hoặc gắn nhầm giao dịch |
| Quyết định | Kết quả đánh giá; điều kiện chưa đạt; phiên bản chính sách; người duyệt ngoại lệ nếu có | Giải thích vì sao được đóng hoặc bị chặn |
| Điều chỉnh | Tham chiếu bản ghi cũ, lý do, người thực hiện và phê duyệt | Bảo toàn lịch sử khi sửa kết quả |

Tách **thời điểm xảy ra** khỏi **thời điểm tiếp nhận**. Một lần bàn giao diễn ra lúc 10:12 nhưng gửi về lúc 10:33 không nên bị báo là giao lúc 10:33 chỉ vì tuyến mất mạng. Tuy nhiên, thời điểm do thiết bị gửi lên cũng cần kiểm tra hợp lý; không tin tuyệt đối một đồng hồ thiết bị đang sai.

Vị trí GPS, nếu được yêu cầu, cần mô tả ngưỡng chất lượng và cách xử lý khi không đủ độ chính xác. Vị trí chỉ là tín hiệu hỗ trợ; không dùng một tọa độ đơn lẻ làm chứng cứ duy nhất rằng đúng người đã nhận đúng kiện.

## 6. Luồng xử lý từ thao tác giao đến quyết định hoàn tất

```mermaid
flowchart TD
    A["Tiếp nhận khai báo theo kiện và lần giao"] --> B{"Đúng phạm vi và quyền xử lý?"}
    B -->|Không| C["Chặn công nhận và nêu điều kiện sai"]
    B -->|Có| D{"Có kết quả trùng hoặc xung đột?"}
    D -->|Trùng hợp lệ| E["Trả kết quả cũ, không phát sinh hệ quả mới"]
    D -->|Xung đột| F["Giữ lịch sử và chuyển xác minh"]
    D -->|Không| G{"POD và COD bắt buộc đã đạt?"}
    G -->|Chưa| H["Lưu hồ sơ chờ cùng lý do và người phụ trách"]
    H --> I["Bổ sung đúng hồ sơ hoặc duyệt thay thế đúng quyền"]
    I --> D
    G -->|Đạt| J["Công nhận hoàn tất cấp kiện đúng một lần"]
    J --> K["Tổng hợp vận đơn và theo dõi bàn giao COD riêng"]
```

Sơ đồ mô tả quyết định tại trung tâm, không thay thế sự thật đã khai báo ở điểm giao. Nhánh bổ sung phải đánh giá lại cả xung đột phát sinh trong lúc chờ; một quyết định thay thế bằng chứng chỉ làm điều kiện tương ứng đạt, không tự xóa nghĩa vụ COD.

### Bước 1: Xác định phạm vi được giao

Nhân viên mở nhiệm vụ và quét kiện. Hệ thống kiểm tra kiện thuộc nhiệm vụ, chưa bị khóa bởi chuyển hoàn hoặc kết quả xung đột, đồng thời nhân viên có quyền xử lý lần giao đó. Nếu nhân viên đang hỗ trợ tuyến khác, phải có phân công hoặc bàn giao trách nhiệm được ghi nhận, không chỉ biết mã vận đơn là được sửa.

### Bước 2: Ghi nhận kết quả thực tế

Nhân viên chọn kiện được người nhận chấp nhận. Với kiện không nhận, ghi kết quả riêng và lý do theo danh mục. Không bắt người dùng chọn “giao thất bại” cho cả lần giao khi thực tế chỉ một kiện bị từ chối.

### Bước 3: Thu thập bằng chứng theo chính sách

Ứng dụng hiển thị các loại bắt buộc cho chính phạm vi đã chọn. Nếu đổi từ nhận hai kiện sang nhận một kiện, phải đánh giá lại phạm vi xác nhận và số COD, không giữ nguyên tổng tiền hoặc chữ xác nhận cho cả hai nếu không còn phù hợp.

### Bước 4: Ghi nhận thu hộ nếu áp dụng

Số phải thu lấy từ nguồn nghiệp vụ được chấp thuận, không phải trường tự do để nhân viên hạ xuống cho khớp số tiền đang có. Mọi thay đổi hợp lệ về khoản phải thu cần tham chiếu quyết định điều chỉnh và người có thẩm quyền.

Với tiền mặt, ghi nhận thực thu theo quy trình thu hộ và trách nhiệm nhân viên. Với thanh toán điện tử, phải nhận được kết quả theo nguồn xác minh đã thiết kế. Thao tác chọn “đã chuyển khoản” không thay thế kết quả xác minh đó.

### Bước 5: Kiểm tra tính đầy đủ và xung đột

Hệ thống đánh giá tất cả điều kiện bắt buộc. Phản hồi cần cụ thể, ví dụ:

- “Chưa nhận được ảnh bắt buộc cho kiện K01.”
- “Xác nhận nhận hàng đang gắn với lần giao A00, không phải A01.”
- “Phải thu 480.000 đồng, bản ghi thực thu là 450.000 đồng.”
- “Kiện có kết quả chuyển hoàn đang được xử lý, cần điều phối kiểm tra.”

Không trả về chung một thông báo “Dữ liệu không hợp lệ” cho mọi trường hợp, vì nhân viên không biết phải bổ sung gì và điều phối không biết lỗi nào đang gây tồn đọng.

### Bước 6: Công nhận và phát sinh hệ quả đúng một lần

Khi đủ điều kiện, hệ thống ghi quyết định hoàn tất cho kiện, liên kết hồ sơ bằng chứng và cập nhật trạng thái tổng hợp. Các hệ quả như thông báo cho khách, đưa vào bảng kê COD hoặc chốt sản lượng giao thành công chỉ được tạo một lần cho cùng kết quả hợp lệ.

Nếu chưa đủ, lưu hồ sơ chờ với danh sách điều kiện thiếu, người phụ trách và mốc xử lý theo chính sách. Không làm mất kết quả khai báo hoặc buộc nhân viên tạo lại một lần giao giả chỉ để tải thêm ảnh.

## 7. Quy tắc nghiệp vụ cần đặc tả rõ

| Mã | Quy tắc | Hệ quả vận hành |
|---|---|---|
| HT-01 | Chỉ hoàn tất cho phạm vi kiện được nhận và có bằng chứng hợp lệ | Không đóng vượt phạm vi hàng |
| HT-02 | Chính sách bắt buộc được xác định theo dịch vụ và quy tắc hiệu lực đã chốt | Hai người xử lý cùng hồ sơ không áp hai bộ điều kiện tùy ý |
| HT-03 | Bằng chứng phải gắn đúng lần giao và phạm vi hàng | Không mượn POD của lần trước |
| HT-04 | Tệp bắt buộc phải được tiếp nhận, đọc được và đạt kiểm tra quy định | Tải lên đang chờ không được coi là hoàn tất |
| HT-05 | Số COD được xác nhận thu phải khớp số phải thu của phần hàng được nhận | Không lấy tổng COD cả đơn cho một kiện hoặc tự giảm nghĩa vụ |
| HT-06 | Lặp cùng sự kiện không tạo thêm kết quả giao hoặc bản ghi thu | Tránh giao, thu, tính sản lượng hai lần |
| HT-07 | Sự kiện đến trễ không tự ghi đè một kết quả đã xác nhận nếu gây xung đột | Có hàng đợi xác minh thay vì “bản tin cuối thắng” |
| HT-08 | Khai báo bàn giao khi mất mạng chưa đồng nghĩa được hệ thống trung tâm chấp nhận | Người dùng thấy rõ hồ sơ còn chờ |
| HT-09 | Ngoại lệ chỉ thay thế điều kiện đã được cấp quyền thay thế | Không biến phê duyệt thành cách bỏ qua COD hoặc hàng chưa giao |
| HT-10 | Sửa kết quả đã xác nhận phải là điều chỉnh có lịch sử, không xóa dấu vết | Có thể truy trách nhiệm và đối chiếu tranh chấp |
| HT-11 | Chênh lệch nộp COD sau giao được xử lý tài chính riêng | Không tự hoàn tác POD hợp lệ |
| HT-12 | Tổng hợp cấp vận đơn, đơn hàng phải xét toàn bộ phạm vi liên quan | Một kiện thành công không đại diện cho cả đơn |

Với HT-02, BA phải làm rõ mốc áp chính sách: thời điểm nhận nhiệm vụ, thời điểm phát sinh giao hay một mốc nghiệp vụ khác. Hồ sơ cần lưu phiên bản đã dùng. Nếu chính sách đổi khi nhân viên đang ngoài tuyến, hệ thống phải có quy tắc chuyển tiếp; không tùy tiện áp bộ yêu cầu mới cho bằng chứng đã thu trước đó.

## 8. Giao một phần và COD: chốt phạm vi trước khi chốt tiền

Giả sử đơn DH-210 có vận đơn VD-210 gồm hai kiện. Dịch vụ cho phép người nhận nhận từng kiện nguyên vẹn. Nguồn phân bổ COD được duyệt trước lần giao là:

| Kiện | COD phải thu | Kết quả thực tế trong lần giao LG-01 |
|---|---:|---|
| K01 | 480.000 đồng | Người nhận nhận kiện |
| K02 | 320.000 đồng | Người nhận từ chối kiện |
| Tổng | 800.000 đồng | Nhận một phần |

Nếu nhân viên đã thu và xác nhận đủ 480.000 đồng, K01 có thể được công nhận hoàn tất khi bộ POD của K01 đạt. K02 có kết quả từ chối, còn nằm trong trách nhiệm bảo quản và được xử lý tiếp theo quy trình phù hợp. VD-210 thể hiện giao một phần; DH-210 chưa được coi là đã giao toàn bộ.

Không thực hiện những suy diễn sau:

- Thu 480.000 đồng rồi đánh dấu cả 800.000 đồng đã thu.
- Lấy 800.000 đồng chia đều hai kiện vì không tìm thấy phân bổ.
- Ghi COD của K02 bằng 0 để đóng luôn vận đơn.
- Giữ chữ xác nhận “đã nhận K01 và K02” sau khi người nhận đổi ý chỉ nhận K01.

Nếu không có quy tắc phân bổ đáng tin cậy, hệ thống không nên tự cho hoàn tất luồng giao một phần có COD. Hồ sơ cần chuyển điều phối xác định phương án được phép. Nếu hàng đã được trao trước khi phát hiện thiếu quy tắc, vẫn phải ghi trung thực sự kiện và trách nhiệm thực tế; không sửa thành “chưa có giao dịch” để che vấn đề.

Một bằng chứng có thể phục vụ nhiều kiện khi nó xác nhận rõ danh sách kiện và chính sách cho phép. Khi một kiện trong danh sách bị loại khỏi kết quả, phải kiểm tra lại bằng chứng có còn thể hiện đúng phạm vi không. Không mặc định mỗi kiện bắt buộc một ảnh riêng, nhưng cũng không mặc định một ảnh chung luôn đủ cho tất cả.

## 9. Quét trùng, sự kiện sai thứ tự và mất kết nối

### 9.1. Quét trùng không phải giao thêm lần nữa

Có hai loại trùng khác nhau:

- **Gửi lại cùng sự kiện:** thiết bị gửi lại vì chưa nhận phản hồi. Mã sự kiện không đổi; hệ thống trả kết quả đã xử lý, không tạo một bản ghi thu mới.
- **Thao tác mới nhưng nội dung có vẻ trùng:** nhân viên quét K01 thêm lần nữa, sinh mã sự kiện mới. Hệ thống phải xem trạng thái kiện và lần giao để biết đây là quét nhắc lại, bổ sung bằng chứng hay yêu cầu điều chỉnh. Không dựa duy nhất vào mã sự kiện để chống mọi dạng trùng.

Ngược lại, cùng mã kiện trong LG-01 và LG-02 có thể là hai lần giao thật. Chặn tất cả quét lặp theo mã kiện sẽ làm mất lịch sử giao lại hợp lệ. Nếu nội dung của cùng mã sự kiện bị thay đổi, cần báo xung đột thay vì âm thầm coi là bản gửi lại bình thường.

### 9.2. Không dùng thứ tự đến thay cho trình tự nghiệp vụ

Một ví dụ sự kiện đến trễ: bản tin quét “đang đi giao” được tiếp nhận sau khi kết quả giao có POD đã được chấp nhận. Sự kiện quét vẫn có giá trị lịch sử nếu hợp lệ, nhưng không được kéo kiện từ “đã giao” về “đang giao”.

Trường hợp nghiêm trọng hơn là hồ sơ giao ngoại tuyến đến sau khi kiện đã được xác nhận hoàn về điểm khai thác. Hai kết quả không thể cùng đúng cho cùng thời đoạn và phạm vi. Hệ thống giữ dấu vết cả hai, chặn cập nhật tự động và chuyển người có thẩm quyền kiểm tra chuỗi bàn giao. Không chọn kết quả chỉ vì có thời điểm gửi mới hơn hoặc ảnh đẹp hơn.

BA cần xác định các cặp sự kiện được bổ sung lịch sử và các cặp phải tạo xung đột. Không nên gom mọi bản tin đến trễ vào một quy tắc “bỏ qua”.

### 9.3. Luồng ngoại tuyến phải cho biết điều gì chưa được xác nhận

Ứng dụng có thể lưu tạm kết quả, ảnh và bản ghi thu khi mất mạng nếu dịch vụ hỗ trợ. Màn hình nên tách:

- Đã lưu trên thiết bị.
- Đang gửi bằng chứng.
- Đã tiếp nhận, đang kiểm tra.
- Đã được công nhận hoàn tất.
- Cần xử lý vì thiếu hoặc xung đột.

Nếu chính sách yêu cầu mã nhận hàng được kiểm tra trực tuyến, không được bỏ kiểm tra khi mất mạng. Hoặc dịch vụ có phương thức ngoại tuyến được phê duyệt trước, hoặc hồ sơ phải chờ xác minh theo đúng luồng. “Cho phép lưu tạm” không đồng nghĩa “cho phép hạ chuẩn bằng chứng”.

Cần chỉ rõ ai xử lý hồ sơ tồn sau khi nhân viên kết thúc ca, cách tìm kiện liên quan và khi nào báo điều phối. Nếu tệp bị mất trước khi đồng bộ, phải ghi nhận sự cố và xử lý ngoại lệ; không tạo ảnh mới rồi gán thời điểm cũ như thể ảnh được chụp tại lần bàn giao.

## 10. Sản phẩm mẫu: từ giao thực tế đến hoàn tất hợp lệ

Tiếp tục VD-210, lần giao LG-01 do nhân viên NV-08 thực hiện. Chính sách minh họa yêu cầu quét kiện, xác nhận người nhận hợp lệ, ảnh giao hàng và bản ghi thu tiền mặt. Nhận K01, từ chối K02 được phép. Các thời điểm dưới đây cùng múi giờ UTC+07:00, trong một ngày minh họa.

| Thời điểm | Sự kiện và dữ kiện | Cách diễn giải đúng |
|---|---|---|
| 10:10 | NV-08 quét K01 và K02 trong LG-01 | Hai kiện được nhận diện; chưa kiện nào hoàn tất |
| 10:12 | Người nhận nhận K01, từ chối K02; xác nhận chỉ áp dụng K01; NV-08 thu 480.000 đồng | K01 có khai báo bàn giao; K02 có kết quả riêng; không đóng toàn bộ VD-210 |
| 10:13 | Mất kết nối; dữ liệu và ảnh K01 lưu trên thiết bị | Trung tâm chưa thể coi đã đủ POD chỉ từ bộ đếm trên thiết bị |
| 10:30 | Dữ liệu kết quả và thu hộ gửi lên, ảnh vẫn chưa nhận xong | K01 chờ ảnh bắt buộc; không thu tiền lần nữa |
| 10:33 | Ảnh được nhận, đọc được, gắn đúng LG-01 và K01; các điều kiện khác đều đạt | Công nhận K01 hoàn tất; VD-210 là giao một phần; COD đã xác nhận thu là 480.000 đồng |
| 10:34 | Thiết bị gửi lại cùng sự kiện xác nhận K01 | Trả lại kết quả cũ; không nhân đôi giao thành công hoặc khoản thu |
| 10:36 | Bản tin quét đang đi giao từ trước đó mới về | Bổ sung nhật ký nếu hợp lệ; không hạ trạng thái K01 |
| Cuối ca | Bảng kê xác nhận NV-08 phải nộp 480.000 đồng cho khoản thu này nhưng chỉ đối soát được 470.000 đồng | Mở chênh lệch thiếu 10.000 đồng; K01 vẫn đã giao, khoản bàn giao tiền chưa cân |

Nhật ký cho phép trả lời ba câu riêng: K01 đã được trao lúc nào; lúc nào hệ thống đủ căn cứ công nhận; khoản thu nào chưa được nộp đủ. Báo cáo cần ghi rõ dùng thời điểm nào. Không gọi 10:33 là thời điểm người nhận nhận hàng nếu dữ liệu đáng tin cậy cho thấy việc bàn giao xảy ra lúc 10:12.

Với khoản thiếu cuối ca, cần đối chiếu bản ghi thu gốc, bảng kê, các khoản điều chỉnh được duyệt và số thực nhận. Không tự kết luận người nhận thiếu tiền, vì dữ kiện minh họa cho biết người nhận đã trả đủ và chênh lệch phát sinh tại bước bàn giao tiền.

### Hồ sơ quyết định đầu ra của VD-210

Bảng dưới là sản phẩm đặc tả sau xử lý hết chuỗi sự kiện trên. Các tham chiếu POD-01, R-01, QD-01 và BK-01 là mã minh họa liên kết trong cùng hồ sơ; chính sách CS-POD-01 là phiên bản minh họa được áp dụng xuyên suốt LG-01.

| Đối tượng | Kết quả cuối cần lưu | Căn cứ và công việc tiếp theo |
|---|---|---|
| K01 / LG-01 | Bàn giao được xác nhận; POD hợp lệ; hoàn tất theo QD-01 | POD-01 gồm quét K01, xác nhận người nhận chỉ cho K01 và ảnh đã nhận; bàn giao thực tế 10:12, công nhận 10:33; lưu CS-POD-01 |
| K02 / LG-01 | Người nhận từ chối; chưa hoàn tất; không ghi thu 320.000 đồng | Ghi lý do từ chối, NV-08 còn chịu trách nhiệm bảo quản đến khi có bàn giao tiếp theo; điều phối quyết định giao lại hoặc hoàn theo dịch vụ |
| VD-210 / DH-210 | VD-210 giao một phần; DH-210 chưa giao toàn bộ | Tổng hợp cả K01 và K02, không sao chép nhãn hoàn tất của K01 lên cả phạm vi |
| R-01 / K01 | Đã xác nhận thu tiền mặt 480.000 đồng, chỉ một khoản thu | Liên kết NV-08, LG-01 và POD-01; bản gửi lại không tạo khoản thu thứ hai |
| BK-01 / R-01 | Phải nộp 480.000 đồng; thực nhận 470.000 đồng; thiếu 10.000 đồng | Mở hồ sơ chênh lệch cho bộ phận đối soát và người giữ tiền; không quy khoản thiếu cho người nhận |
| Nhật ký quyết định | Giữ bản gửi lại và sự kiện quét đến trễ với kết quả xử lý | Một QD-01 có hiệu lực cho K01, một lần tính sản lượng và một thông báo công nhận; không hạ trạng thái bởi quét cũ |

**Bốn điểm phân tích thiết kế:**

1. **Quyết định cấp kiện trước khi tổng hợp:** K02 không được nhận nên không đủ căn cứ đóng toàn bộ VD-210, dù K01 có POD hoàn chỉnh. Việc giữ kết quả và trách nhiệm K02 riêng giúp điều phối không bỏ sót hàng còn trên tuyến.
2. **Tách hai mốc thời gian:** Lưu 10:12 để phản ánh bàn giao thực tế và 10:33 để giải thích lúc đủ căn cứ công nhận. Nhờ đó không lẫn độ trễ đồng bộ với thời gian nhân viên giao tại điểm nhận.
3. **Liên kết thu tiền và bảng kê thay vì gộp trạng thái:** R-01 chứng minh khoản thực thu, BK-01 chứng minh bước nộp tiền; thiếu 10.000 đồng ở BK-01 không phủ nhận POD-01 hoặc biến khách đã trả đủ thành còn nợ.
4. **Bổ sung trên cùng hồ sơ, hệ quả đúng một lần:** Ảnh đến sau được đánh giá trong LG-01; bản gửi lại và quét trễ chỉ bổ sung dấu vết xử lý. Cách này tránh tạo lần giao giả hoặc báo giao thành công hai lần.

**Nhánh ngoại lệ:** Nếu đến 10:33 tệp ảnh bị lỗi và không đọc được, POD-01 vẫn thiếu điều kiện, QD-01 chưa được phát sinh; hồ sơ phải nêu rõ người phụ trách bổ sung. Nếu ảnh không thể khôi phục, chỉ chuyển sang bằng chứng thay thế khi CS-POD-01 cho phép và có người đúng quyền duyệt; R-01 vẫn được theo dõi như khoản khai báo thu đã có, không yêu cầu người nhận trả lại lần nữa. Trường hợp phát hiện kết quả hoàn kho mâu thuẫn trong lúc chờ thì chuyển xác minh chuỗi bàn giao, kể cả sau khi ảnh đã tới.

## 11. Điều chỉnh và phê duyệt ngoại lệ

Không nên trao quyền “sửa thành đã giao” như một đường tắt chung. Cần phân loại nguyên nhân để chọn cách xử lý:

| Tình huống | Cách xử lý phù hợp | Không được làm |
|---|---|---|
| Ảnh đã chụp nhưng tệp chưa đồng bộ | Gửi lại hoặc khôi phục theo cùng hồ sơ | Tạo lần giao mới chỉ để gắn ảnh |
| Ảnh nhầm kiện, phát hiện trước khi chấp nhận | Đánh dấu bằng chứng không hợp lệ; bổ sung đúng nếu còn có thể xác minh | Chỉ đổi tên tệp để qua kiểm tra |
| Không thể thu thập lại một bằng chứng | Chuyển luồng ngoại lệ có loại bằng chứng thay thế được phép và người duyệt | Cho nhân viên tự bỏ dấu bắt buộc |
| Đã công nhận nhưng phát hiện gắn nhầm K01 với kiện khác | Mở điều chỉnh liên kết hồ sơ, giữ lịch sử, kiểm tra thông báo và trách nhiệm liên quan | Xóa bản ghi hoàn tất cũ khỏi nhật ký |
| Có nghi vấn thu tiền hoặc kết quả bàn giao sai | Khóa điều chỉnh tự động ở phạm vi cần kiểm tra, giao người phụ trách xác minh | Lấy phê duyệt thiếu ảnh để bỏ qua nghi vấn về tiền |

Hồ sơ ngoại lệ tối thiểu cần có điều kiện chưa đạt, lý do không thể bổ sung bình thường, căn cứ thay thế, phạm vi ảnh hưởng, người đề nghị, người quyết định và thời điểm quyết định. Người tạo hồ sơ không nên tự phê duyệt ngoại lệ của mình nếu quy trình yêu cầu kiểm soát độc lập.

Nếu cho phép công nhận theo ngoại lệ, báo cáo cần phân biệt với hồ sơ đạt bộ bằng chứng chuẩn. Nếu không đủ căn cứ, kết quả vẫn chờ hoặc bị từ chối theo chính sách. Phê duyệt không được dùng để viết lại sự thật lịch sử.

## 12. Tiêu chí nghiệm thu theo các ca vận hành

Các ca sau dùng chính sách minh họa của VD-210 trừ khi nêu khác. Có thể dùng để trao đổi với điều phối, giao nhận, vận hành COD và nhóm kiểm thử.

### AC-01: Đủ bằng chứng và thu đủ COD

- **Cho trước:** K01 thuộc LG-01, NV-08 được phân công, phải thu 480.000 đồng, chưa có xung đột.
- **Khi:** quét đúng kiện, xác nhận người nhận hợp lệ, ảnh đã nhận và đạt kiểm tra, bản ghi thu xác nhận 480.000 đồng.
- **Thì:** K01 được công nhận hoàn tất đúng một lần; hồ sơ tham chiếu được bộ POD, chính sách và bản ghi thu. Chưa được đánh dấu đã bàn giao tiền về điểm thu chỉ từ sự kiện này.

### AC-02: Có kết quả nhưng thiếu ảnh bắt buộc

- **Cho trước:** K01 được khai báo đã trao, các điều kiện khác đạt, ảnh còn chờ tải.
- **Khi:** nhân viên gửi yêu cầu hoàn tất.
- **Thì:** K01 ở trạng thái chờ bằng chứng, hiển thị rõ thiếu ảnh; không phát thông báo “giao thành công” như đã được xác nhận. Khi ảnh hợp lệ được bổ sung vào cùng hồ sơ, hệ thống đánh giá lại mà không yêu cầu một lần thu tiền mới.

### AC-03: Nhận một kiện, từ chối một kiện

- **Cho trước:** K01 và K02 có phân bổ 480.000 đồng và 320.000 đồng, giao từng kiện được phép.
- **Khi:** chỉ K01 được nhận, có POD đạt và đã xác nhận thu 480.000 đồng.
- **Thì:** chỉ K01 hoàn tất; K02 giữ kết quả từ chối và trách nhiệm xử lý tiếp; VD-210 là giao một phần; không ghi tổng thu 800.000 đồng.

### AC-04: Thiếu tiền khi khai báo giao

- **Cho trước:** K01 phải thu 480.000 đồng, bằng chứng bàn giao đã có nhưng bản ghi thực thu chỉ 450.000 đồng.
- **Khi:** nhân viên yêu cầu hoàn tất theo luồng chuẩn.
- **Thì:** không công nhận hoàn tất theo luồng chuẩn, hiển thị chênh 30.000 đồng và chuyển xử lý; vẫn giữ sự thật đã khai báo bàn giao. Không tự sửa số phải thu xuống 450.000 đồng.

### AC-05: Gửi trùng kết quả

- **Cho trước:** sự kiện E-01 đã công nhận K01 và khoản thu R-01 là 480.000 đồng.
- **Khi:** thiết bị gửi lại cùng E-01 với cùng nội dung.
- **Thì:** trả kết quả đã có; số lần thành công, khoản thu và thông báo kết quả không tăng thêm. Nếu cùng E-01 có nội dung khác, tạo cảnh báo xung đột thay vì cập nhật ngầm.

### AC-06: Quét lại sau khi đã hoàn tất

- **Cho trước:** K01 đã hoàn tất trong LG-01.
- **Khi:** có lần quét mới với mã sự kiện khác nhưng vẫn cho K01 và LG-01.
- **Thì:** hệ thống giải thích kiện đã có kết quả và không phát sinh thêm giao thành công; nếu cần sửa, người dùng phải đi qua luồng điều chỉnh được cấp quyền.

### AC-07: Sự kiện đến sai thứ tự

- **Cho trước:** K01 đã hoàn tất hợp lệ; bản tin quét đi giao xảy ra trước đó nhưng đến sau.
- **Khi:** hệ thống tiếp nhận bản tin trễ.
- **Thì:** lưu lịch sử hợp lệ nhưng không chuyển K01 ngược về đang giao. Nếu bản tin mới mâu thuẫn với một bàn giao hoàn kho đã xác nhận, hồ sơ vào luồng kiểm tra xung đột, không tự chọn bản tin cuối.

### AC-08: Thiết bị mất kết nối

- **Cho trước:** hồ sơ giao đã lưu tạm theo phương thức ngoại tuyến được cho phép.
- **Khi:** thiết bị chưa gửi được dữ liệu và ảnh lên trung tâm.
- **Thì:** giao diện ghi “đã lưu trên thiết bị” hoặc trạng thái tương đương, không khẳng định trung tâm đã xác nhận. Sau khi đồng bộ, chỉ công nhận nếu mọi điều kiện vẫn đạt; mọi xung đột phát sinh được chuyển xử lý.

### AC-09: Dùng bằng chứng sai lần giao

- **Cho trước:** K01 có ảnh của LG-00; lần đang xét là LG-01.
- **Khi:** ảnh LG-00 được gắn làm POD bắt buộc của LG-01.
- **Thì:** không chấp nhận bằng chứng đó cho việc hoàn tất LG-01; ghi rõ lý do và không thay đổi lịch sử LG-00.

### AC-10: Chênh lệch nộp COD sau khi giao

- **Cho trước:** K01 đã giao hợp lệ, đã xác nhận thu 480.000 đồng; bảng kê nộp ghi nhận thực nhận 470.000 đồng cho khoản này.
- **Khi:** đối soát cuối ca.
- **Thì:** tạo chênh lệch thiếu 10.000 đồng gắn khoản thu và người chịu trách nhiệm theo quy trình; không làm K01 thành giao thất bại, không yêu cầu người nhận trả thêm 10.000 đồng theo suy đoán.

### AC-11: Ngoại lệ không được vượt phạm vi phê duyệt

- **Cho trước:** người kiểm soát được quyền duyệt bằng chứng thay thế cho ảnh nhưng không được thay đổi COD.
- **Khi:** hồ sơ vừa thiếu ảnh vừa thiếu tiền.
- **Thì:** việc duyệt thay ảnh chỉ giải quyết điều kiện ảnh; khoản thiếu tiền vẫn chặn hoàn tất theo luồng chuẩn và phải được xử lý riêng.

## 13. Giám sát hồ sơ tồn mà không làm sai động lực vận hành

Chỉ đo tỷ lệ bấm “Đã giao” sẽ khuyến khích đóng nhanh trước khi đủ chứng cứ. Nên theo dõi thêm các chỉ số có định nghĩa rõ:

| Chỉ số | Cách đọc có ích |
|---|---|
| Số hồ sơ khai báo đã bàn giao nhưng chưa được công nhận | Cho biết rủi ro hàng đã rời trách nhiệm nhân viên nhưng chưa đủ hồ sơ |
| Thời gian từ tiếp nhận khai báo đến đủ bằng chứng | Phân biệt chậm tải tệp, chậm xác minh và hồ sơ bị bỏ quên |
| Tỷ lệ thiếu theo loại bằng chứng | Tìm vấn đề về thao tác, cấu hình dịch vụ hoặc khả năng kết nối |
| Số hồ sơ trễ do mất mạng | Tách thời gian vận hành thực tế khỏi độ trễ đồng bộ |
| Số yêu cầu trùng bị chặn | Đánh giá độ tin cậy ghi nhận, không coi tất cả là lỗi của nhân viên |
| Tỷ lệ công nhận theo ngoại lệ | Phát hiện luồng ngoại lệ đang trở thành đường đi mặc định |
| Chênh lệch COD theo giai đoạn | Phân biệt thiếu lúc thu ở điểm giao với thiếu khi nộp tiền |

Khi tính tỷ lệ hoặc thời gian, phải chốt mẫu số, phạm vi kiện hay lần giao và mốc thời gian dùng để tính. Một lần giao có hai kiện không tự tương đương hai lần giao thành công.

Danh sách tồn nên cho điều phối biết kiện nào, điều kiện nào thiếu, tồn từ khi nào, người phụ trách và hành động tiếp theo. Không cần mở toàn bộ ảnh, địa chỉ chi tiết hoặc dữ liệu người nhận cho mọi người chỉ để hiển thị một bộ đếm.

## 14. Bảo vệ bằng chứng và dữ liệu người nhận

Bằng chứng phục vụ xác nhận bàn giao, không phải thu thập càng nhiều càng tốt. BA cần đưa vào yêu cầu:

- Thu thập tối thiểu theo mục đích dịch vụ; ưu tiên vai trò người nhận và tham chiếu xác nhận thay vì sao chụp giấy tờ không cần thiết.
- Phân quyền xem ảnh, chữ ký, thông tin liên hệ và hồ sơ điều chỉnh theo công việc thực tế.
- Không đưa mã xác nhận bí mật hoặc chi tiết tài khoản thanh toán vào nhật ký hiển thị rộng.
- Quy định thời hạn giữ, hạn chế tải xuống và cách xử lý hồ sơ đang có tranh chấp theo chính sách được phê duyệt.
- Có dấu vết truy cập và thay đổi quan trọng; không cho sửa tệp gốc âm thầm sau khi hồ sơ đã được chấp nhận.
- Dùng dữ liệu giả lập, che thông tin nhận diện không cần thiết trong bài học, kiểm thử và báo cáo chia sẻ.

Nếu phải xác minh khiếu nại, mở đúng phạm vi bằng chứng liên quan. Không xuất toàn bộ POD của tuyến cho một yêu cầu chỉ liên quan một kiện.

## Lỗi thường gặp và cách sửa

| # | Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|---|
| 1 | Có một ảnh là đóng tất cả kiện cùng đơn | Không kiểm tra ảnh thuộc lần giao và phạm vi nào; kiện chưa nhận có thể bị ngừng xử lý | Đối chiếu kiện, lần giao, nội dung và trạng thái tiếp nhận tệp. Sai: ảnh K01 đóng VD-210. Đúng: chỉ K01 được xét, K02 giữ kết quả riêng |
| 2 | Ứng dụng báo hoàn tất khi ảnh mới lưu trên máy | Nhầm lưu cục bộ với trung tâm chấp nhận; điều phối không nhìn thấy hồ sơ thiếu | Hiển thị riêng “đã lưu trên thiết bị”, “chờ bằng chứng”, “đã công nhận”; chỉ phát hệ quả thành công sau đánh giá đủ điều kiện |
| 3 | Mỗi lần gửi lại tạo một dòng COD mới | Không phân biệt sự kiện gửi lại với khoản thu mới; bảng kê bị cộng gấp đôi | Kiểm tra mã sự kiện và nội dung, trả kết quả cũ nếu giống; quét mới cùng kiện/lần giao cũng không tự tạo khoản thu nếu đã có kết quả |
| 4 | Bản tin quét cuối cùng kéo kiện đã giao về đang giao | Lấy thứ tự tiếp nhận làm thứ tự nghiệp vụ; gây giao lại hoặc báo sai cho người gửi | Giữ thời điểm xảy ra và tiếp nhận; quét cũ hợp lệ chỉ bổ sung lịch sử, mâu thuẫn hoàn kho phải chuyển xác minh |
| 5 | Sửa số phải thu từ 480.000 thành 450.000 đồng cho khớp tiền đang có | Dùng quyền nhập liệu thay quyền điều chỉnh nghĩa vụ; che khoản thiếu 30.000 đồng | Khóa nguồn số phải thu theo phân bổ được duyệt, ghi thực thu 450.000 và chặn công nhận chuẩn; điều chỉnh chỉ khi có quyết định đúng thẩm quyền |
| 6 | Đối soát nộp thiếu 10.000 đồng thì đổi kiện thành giao thất bại | Gộp trạng thái hàng và trạng thái tiền; khách có thể bị đòi thu thêm dù đã trả đủ | Giữ kết quả giao có POD hợp lệ, mở chênh lệch bảng kê gắn khoản thu và người giữ tiền; chỉ điều chỉnh giao khi có căn cứ độc lập |
| 7 | Xin ảnh giấy tờ hoặc khuôn mặt để “chắc hơn” dù dịch vụ không yêu cầu | Thu thập quá mức, tăng rủi ro lộ dữ liệu mà chưa chắc chứng minh đúng kiện | Xác lập bộ bằng chứng tối thiểu theo dịch vụ; dùng vai trò người nhận và tham chiếu xác nhận, giới hạn người được xem ảnh cần thiết |

## Bài thực hành

Các bài độc lập, dùng dữ liệu giả lập. Đánh số bài 1–4 và trả lời đúng các ý trong từng bài; không cộng COD giữa các bài.

### Bài 1. Phân loại kết quả giao một phần

Một vận đơn VD-330 có ba kiện nguyên vẹn, được phép giao từng kiện. COD đã được phân bổ: K11 là 200.000 đồng, K12 là 150.000 đồng, K13 là 0 đồng. Chính sách yêu cầu quét mã, xác nhận người nhận đúng phạm vi và ảnh giao hàng. Thu COD tiền mặt cần có bản ghi thực thu. Nhân viên được phân công đúng lần giao LG-03. Cả ba kiện đã được quét hợp lệ trong LG-03; không có xung đột bàn giao khác.

Kết quả nhận được:

- Người nhận nhận K11 và K13, từ chối K12. Xác nhận người nhận chỉ rõ K11 và K13.
- K11 có ảnh hợp lệ và bản ghi thực thu 200.000 đồng.
- Ảnh của K13 còn trên thiết bị, trung tâm chưa nhận được.
- Một lần gửi lại của cùng sự kiện thu K11 xuất hiện trong nhật ký.
- Cuối ca, khoản nộp tương ứng với khoản thu K11 chỉ đối soát được 190.000 đồng.

Hãy trả lời:

1. Kiện nào được công nhận hoàn tất tại trung tâm ngay khi tiếp nhận các dữ kiện trên?
2. Trạng thái vận đơn nên thể hiện điều gì?
3. Tổng COD đã xác nhận thu và chênh lệch khi nộp tiền là bao nhiêu?
4. Nhân viên cần làm gì với K13? Có cần tạo lần giao mới không?
5. Tại sao không được tự chuyển K11 về giao thất bại khi đối soát thiếu tiền?

### Bài 2. Gửi trùng và xung đột nội dung

**Đầu vào:** VD-440 chỉ có K21, COD 90.000 đồng; LG-04 được phân công đúng. Bộ POD đã hợp lệ và sự kiện E-21 xác nhận thu 90.000 đồng qua R-21 đã được công nhận. Sau đó lần lượt tới: (a) E-21 cùng nội dung; (b) E-21 đổi số tiền thành 80.000 đồng; (c) mã sự kiện E-22 là quét K21 mới trong chính LG-04, không phải giao lại. Không có quyết định điều chỉnh.

**Yêu cầu đầu ra:** (1) Lập bảng ba dòng nêu kết quả xử lý, có tăng số giao thành công/khoản thu hay không. (2) Nêu tổng khoản thu hợp lệ và dữ liệu phải giữ để xác minh bản tin khác nội dung.

### Bài 3. Mất mạng và thứ tự bàn giao mâu thuẫn

**Đầu vào:** K31 không COD, trong LG-05; chính sách cho phép lưu hồ sơ ngoại tuyến nhưng chỉ công nhận sau khi trung tâm nhận và kiểm tra đủ quét, xác nhận người nhận và ảnh. Thiết bị khai báo giao lúc 14:10. Trung tâm đã nhận bản ghi bàn giao K31 về kho lúc 14:20 có xác nhận hai bên. Đến 14:40, hồ sơ ngoại tuyến cùng ảnh đến đầy đủ. Chưa xác định bản ghi nào sai; các mốc cùng ngày, cùng múi giờ.

**Yêu cầu đầu ra:** (1) Nêu quyết định lúc 14:10 tại thiết bị và lúc 14:40 tại trung tâm. (2) Viết hai tiêu chí Cho trước–Khi–Thì cho nhánh thiếu đồng bộ và nhánh mâu thuẫn hoàn kho. (3) Chỉ rõ dữ liệu cần đối chiếu và chủ thể xử lý; không tự kết luận kiện đang ở nhà người nhận hay kho.

### Bài 4. Thiết kế bộ quyết định và nghiệm thu

**Đầu vào:** VD-660 gồm K41 có COD 120.000 đồng và K42 có COD 180.000 đồng; được phép giao từng kiện nguyên vẹn. Trong LG-06, người nhận nhận cả hai; đã quét đúng, xác nhận bao cả hai và ảnh bao đúng hai kiện đã hợp lệ. K41 có bản ghi tiền mặt đã xác nhận thu 120.000 đồng. K42 chỉ có ảnh chụp màn hình chuyển khoản; nguồn thanh toán được chấp nhận chưa xác nhận thành công. Chính sách yêu cầu xác nhận từ nguồn này, không cho thay bằng ảnh chụp. Người kiểm soát chỉ được duyệt bằng chứng thay ảnh giao hàng, không được bỏ điều kiện thanh toán. Cuối ca K41 được nộp và đối soát đủ 120.000 đồng.

**Yêu cầu đầu ra:** (1) Lập bảng quyết định cho K41, K42 và VD-660, tách hàng, POD và COD. (2) Viết ba tiêu chí Cho trước–Khi–Thì: yêu cầu hoàn tất K42 hiện tại, yêu cầu duyệt ngoại lệ, và nguồn thanh toán xác nhận thành công đủ 180.000 đồng sau đó. (3) Nêu phạm vi bằng chứng cần lưu và quyền xem tối thiểu, không yêu cầu thêm ảnh tài khoản ngân hàng.

<details>
<summary>Đáp án gợi ý bài thực hành 1–4</summary>

### Đáp án bài 1

1. K11 đủ bộ bằng chứng và đủ 200.000 đồng phải thu nên được công nhận hoàn tất. K13 là khai báo đã bàn giao nhưng chờ ảnh bắt buộc tại trung tâm; COD bằng 0 không làm mất yêu cầu ảnh. K12 có kết quả từ chối và cần xử lý tiếp.
2. VD-330 có kết quả giao một phần; cần giữ chi tiết K13 đang chờ bằng chứng, không trình bày như toàn bộ phạm vi đã hoàn tất.
3. Tổng COD đã xác nhận thu là 200.000 đồng, không phải 400.000 đồng vì bản tin gửi lại. Khoản thiếu khi nộp là 200.000 − 190.000 = 10.000 đồng. Không cộng 150.000 đồng của kiện K12 bị từ chối vào số tiền đã thu.
4. Gửi ảnh K13 vào đúng hồ sơ LG-03 và đánh giá lại; không tạo một lần giao giả. Nếu ảnh không thể khôi phục, chuyển luồng ngoại lệ theo chính sách chứ không tự bỏ yêu cầu.
5. Chênh lệch nộp tiền không phủ nhận căn cứ bàn giao K11. Cần xử lý trách nhiệm tiền theo bảng kê và bản ghi thu gốc, giữ nguyên lịch sử giao đã được xác nhận trừ khi có bằng chứng khác dẫn tới một điều chỉnh được duyệt.

### Đáp án bài 2

1. Bảng xử lý:

   | Bản tin | Kết quả | Hệ quả mới |
   |---|---|---|
   | (a) E-21 giống nội dung | Trả kết quả đã xử lý | Không tăng số giao thành công, không thêm khoản thu |
   | (b) E-21 thay nội dung | Báo xung đột, giữ bản tin và chuyển xác minh | Không ghi đè R-21; không tự phát sinh khoản thu 80.000 đồng |
   | (c) E-22 quét lại | Thông báo K21 đã có kết quả trong LG-04; cần luồng điều chỉnh nếu muốn sửa | Không tính thêm lần giao hoặc khoản thu |

2. Khoản thu hợp lệ vẫn là một R-21 trị giá 90.000 đồng, vì chưa có điều chỉnh được duyệt. Giữ mã sự kiện, nội dung gốc và nội dung gửi lại, thời điểm xảy ra/tiếp nhận, nguồn gửi, K21/LG-04 cùng quyết định xử lý; không xóa bản khác nội dung để che xung đột.

### Đáp án bài 3

1. Lúc 14:10 chỉ thông báo đã lưu trên thiết bị, chưa được trung tâm công nhận. Lúc 14:40 không tự công nhận giao: hồ sơ đủ tệp nhưng mâu thuẫn với bàn giao kho đã xác nhận, nên chuyển xác minh và giữ cả hai chuỗi bằng chứng.
2. Hai tiêu chí mẫu:
   - **Cho trước** K31 mới lưu cục bộ và trung tâm chưa nhận POD; **khi** người dùng xem kết quả; **thì** hiện “đã lưu trên thiết bị”, không phát thông báo công nhận thành công, vì chưa đánh giá được điều kiện tại trung tâm.
   - **Cho trước** bàn giao kho lúc 14:20 đã xác nhận; **khi** POD khai báo giao 14:10 đến lúc 14:40; **thì** giữ hồ sơ, chặn ghi đè tự động và đưa vào hàng đợi xác minh có người phụ trách, vì hai kết quả chưa giải thích được chuỗi trách nhiệm.
3. Điều phối cùng người kiểm soát đối chiếu mã kiện/lần giao, nhật ký quét, thời điểm hai loại, độ tin cậy đồng hồ, phân công, xác nhận hai bên tại kho và POD đúng phạm vi. Chỉ sau xác minh mới điều chỉnh có lịch sử; bản tin đến sau không đương nhiên đúng hơn.

### Đáp án bài 4

1. Bảng quyết định ban đầu và cuối ca:

   | Phạm vi | Hàng và POD | COD và kết quả quyết định |
   |---|---|---|
   | K41 | Bàn giao được xác nhận; POD hợp lệ | Thu đủ 120.000 đồng, hoàn tất cấp kiện; cuối ca đã bàn giao tiền đủ |
   | K42 | Khai báo đã bàn giao; bằng chứng bàn giao đủ | COD chờ xác minh 180.000 đồng, chưa công nhận hoàn tất chuẩn; ảnh màn hình không là kết quả thanh toán |
   | VD-660 | Một kiện hoàn tất, một kiện chờ thanh toán | Chưa hoàn tất toàn bộ; hiển thị kết quả giao một phần kèm lý do K42 đang chờ, không ghi đã thu 300.000 đồng |

2. Ba tiêu chí mẫu:
   - **Cho trước** K42 chỉ có ảnh màn hình và nguồn thanh toán chưa xác nhận; **khi** yêu cầu hoàn tất; **thì** giữ khai báo bàn giao nhưng chặn công nhận, nêu rõ thiếu xác nhận thanh toán 180.000 đồng.
   - **Cho trước** người kiểm soát chỉ được duyệt thay ảnh giao hàng; **khi** yêu cầu bỏ điều kiện thanh toán K42; **thì** từ chối phê duyệt vượt quyền, vì quyền thay ảnh không thay nghĩa vụ thu tiền.
   - **Cho trước** mọi điều kiện khác vẫn đạt, không có xung đột mới; **khi** nguồn được chấp nhận xác nhận giao dịch thành công đúng K42/LG-06 và đủ 180.000 đồng; **thì** công nhận K42 đúng một lần và tổng hợp VD-660 hoàn tất. Tổng xác nhận thu của vận đơn là 300.000 đồng; không đánh dấu khoản điện tử đã quyết toán về đơn vị chỉ từ xác nhận thu nếu quy trình còn bước đối soát riêng.
3. Lưu tham chiếu quét, xác nhận danh sách hai kiện, ảnh hợp lệ, nguồn và tham chiếu kết quả thanh toán, phiên bản chính sách, quyết định, R của K41 và bảng kê nộp. Giao nhận chỉ xem hồ sơ được giao; điều phối xem lý do chờ; đối soát xem số tiền và tham chiếu cần thiết; ảnh chi tiết chỉ mở cho vai trò có nhiệm vụ. Không đưa dữ liệu tài khoản hoặc mã bí mật vào nhật ký chung.

</details>

## Câu hỏi tự kiểm tra

1. Tại sao một vận đơn có thể chưa hoàn tất dù có một kiện đã được công nhận giao?
2. Một ảnh đã tải lên thành công có đương nhiên là POD hợp lệ không? Nêu hai kiểm tra còn thiếu.
3. Vì sao phải phân biệt thời điểm bàn giao thực tế và thời điểm trung tâm công nhận?
4. Nếu gói dịch vụ không COD thì có được bỏ mọi yêu cầu xác nhận người nhận không?
5. Khi nào gửi lại cùng mã sự kiện không còn là một bản trùng an toàn để trả kết quả cũ?
6. Người duyệt thiếu ảnh có được quyết định xóa khoản thiếu trong bảng kê COD không? Tại sao?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Vận đơn được tổng hợp theo toàn bộ phạm vi kiện; kiện khác có thể bị từ chối hoặc đang chờ bằng chứng. Một kết quả cấp kiện không chứng minh cả vận đơn đã bàn giao xong.
2. Không. Cần kiểm tra ít nhất ảnh gắn đúng kiện/lần giao và nội dung đạt chính sách; tải lên thành công chỉ chứng minh đã có tệp, chưa chứng minh tệp đúng hoặc đủ giá trị cho quyết định.
3. Hai mốc trả lời hai câu hỏi khác nhau: hàng được trao khi nào và hồ sơ đủ căn cứ khi nào. Mất mạng có thể tạo khoảng trễ; gộp hai mốc sẽ làm sai báo cáo vận hành hoặc che hồ sơ chờ.
4. Không. Không COD chỉ loại nghĩa vụ thu hộ; xác nhận người nhận và bộ POD vẫn theo phương thức giao được dịch vụ chấp thuận, vì cần chứng minh đúng phạm vi bàn giao.
5. Khi nội dung cùng mã bị thay đổi, chẳng hạn số tiền hoặc danh sách kiện khác đi. Phải giữ dấu vết và kiểm tra xung đột, vì coi là bản trùng bình thường sẽ che thay đổi nghiệp vụ chưa được phép.
6. Không, quyền thay thế bằng chứng không phải quyền điều chỉnh nghĩa vụ tiền. Chênh lệch bảng kê phải được đối soát bằng khoản thu gốc và quyết định tài chính đúng thẩm quyền, không bị xóa để làm hồ sơ giao trông hợp lệ.

</details>

## Checklist nghiệm thu

- [ ] Phân biệt được đơn hàng, vận đơn, kiện và lần giao; mỗi kết quả nêu chính xác phạm vi áp dụng.
- [ ] Chốt phiên bản và mốc hiệu lực chính sách POD; ma trận ghi rõ điều kiện AND/OR cùng phương thức giao được phép.
- [ ] Chỉ công nhận khi bằng chứng bắt buộc đã nhận, đọc được, đúng lần giao và đúng nội dung; tệp chờ tải bị chặn.
- [ ] Kiểm tra quyền phân công trước khi nhận kết quả và quyền phê duyệt ngoại lệ theo từng điều kiện được thay thế.
- [ ] Giao một phần dùng phân bổ COD được duyệt; kiện từ chối có kết quả, người giữ hàng và hành động tiếp theo riêng.
- [ ] Cùng sự kiện cùng nội dung và quét mới lặp kiện/lần giao đều không tăng sai khoản thu, thông báo hoặc sản lượng.
- [ ] Cùng mã sự kiện khác nội dung tạo xung đột; sự kiện quét trễ không hạ kết quả giao đã công nhận.
- [ ] Hồ sơ ngoại tuyến hiển thị đúng trạng thái cục bộ/trung tâm và có người phụ trách khi thiếu tệp hoặc mâu thuẫn bàn giao kho.
- [ ] Đối chiếu số phải thu, thực thu và thực nộp; chênh lệch cuối ca không tự đảo POD hợp lệ hoặc đòi người nhận trả thêm.
- [ ] Lưu được quyết định, căn cứ, hai mốc thời gian và lịch sử điều chỉnh; dữ liệu người nhận, ảnh và mã bí mật chỉ tới đúng vai trò cần thiết.

## Kết luận

Hoàn tất giao phải là kết quả của kiểm tra điều kiện và bằng chứng, không phải chỉ là một nhãn do người dùng chọn. Đặc tả tốt xác định rõ kiện và lần giao, nêu đúng bộ POD, kiểm tra COD theo phần hàng được nhận và tách việc giao hàng khỏi việc nộp tiền. Khi có giao một phần, gửi trùng, sai thứ tự hoặc mất mạng, hệ thống vẫn phải giữ đúng sự thật vận hành, không nhân đôi kết quả và không che mất hồ sơ đang cần xử lý.

## Tài liệu tham khảo

1. [GS1 — EPCIS Standard](https://ref.gs1.org/standards/epcis/): Tra cứu cách mô tả sự kiện truy xuất, đối tượng, thời gian và bối cảnh nghiệp vụ để thiết kế nhật ký quét cùng dấu vết bàn giao; không coi sự kiện quét tự nó là POD đầy đủ.
2. [GS1 — Core Business Vocabulary Standard](https://ref.gs1.org/standards/cbv/): Tra cứu từ vựng chuẩn cho bước nghiệp vụ và tình trạng đối tượng, hỗ trợ phân biệt sự kiện vận hành với kết quả tổng hợp và tránh gán tùy ý một nhãn “đã giao”.
3. [UNECE / UN/CEFACT — Cross Industry Despatch and Receive Process](https://unece.org/trade/uncefact): Tìm tài liệu yêu cầu nghiệp vụ về thông báo gửi và nhận hàng để đối chiếu phạm vi hàng, các bên chịu trách nhiệm và phản hồi nhận; trang dẫn là cổng chính thức để tra cứu theo tên tài liệu.

Các chuẩn trên là nguồn đối chiếu mô hình sự kiện và chứng từ, không ấn định bộ ảnh, chữ ký hay quy tắc COD cho mọi doanh nghiệp. Bộ điều kiện trong bài là chính sách minh họa; khi triển khai cần đối chiếu hợp đồng dịch vụ và quy trình được đơn vị vận hành phê duyệt.
