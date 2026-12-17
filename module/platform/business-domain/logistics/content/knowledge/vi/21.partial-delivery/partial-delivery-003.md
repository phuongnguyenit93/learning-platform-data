# Xác định hàng đã giao, hàng bị từ chối và hàng còn chờ giao

> **Trọng tâm bài học:** Xác định kết quả hiện hành của từng phần hàng bằng số lượng, phạm vi lần giao và bằng chứng người nhận chấp nhận hoặc từ chối. **Nguyên tắc cốt lõi:** Mỗi phần hàng chỉ thuộc một nhóm hiện hành; nhật ký quét, vị trí lưu giữ và tiền COD phải được đối chiếu nhưng không thay thế cho kết quả giao nhận.

## Mục tiêu học tập

- Phân biệt đơn hàng, kiện hàng, vận đơn và lần giao khi xác định phạm vi hàng cần đối chiếu.
- Phân loại từng phần hàng vào đã giao, bị từ chối hoặc còn chờ giao dựa trên bằng chứng và quy tắc nhận hàng được phép.
- Lập bảng bảo toàn số lượng theo dòng hàng, đơn vị tính và liên kết tách kiện mà không đếm chồng phần hàng.
- Kiểm chứng tác động của quét trùng, cập nhật sai thứ tự và đồng bộ sau mất kết nối lên kết quả hiện hành.
- Đối chiếu COD theo phần thực nhận, xác định người giữ hàng còn lại và viết tiêu chí nghiệm thu cho lần giao tiếp theo.

Trong giao một phần, câu hỏi cần trả lời không chỉ là “đơn này đã giao chưa?” mà là: **hàng nào đã được người nhận chấp nhận, hàng nào bị từ chối, hàng nào chưa có kết quả giao nhận cuối cùng, và từng phần hiện do ai giữ?** Nếu chỉ nhìn trạng thái tổng của đơn hoặc lần quét cuối, bộ phận vận hành có thể giao lại hàng đã giao, đưa hàng bị từ chối vào chuyến sai, hoặc thu COD cho cả phần người nhận chưa nhận.

Bài này tập trung vào việc lập và đối chiếu kết quả giao nhận trong nghiệp vụ logistics. Các mã hàng, mã đơn và số tiền trong ví dụ là dữ liệu minh họa, không phải quy định áp dụng cho mọi doanh nghiệp.

## 1. Chọn đúng đối tượng để phân loại

### 1.1. Đơn hàng, kiện hàng, vận đơn và lần giao không đồng nghĩa

| Đối tượng | Ý nghĩa trong phân tích giao một phần | Điều không được suy ra chỉ từ đối tượng này |
|---|---|---|
| Đơn hàng | Yêu cầu thực hiện cho người mua, gồm các dòng hàng và số lượng cần giao | Một đơn có trạng thái tổng “giao một phần” không cho biết chính xác món nào còn lại |
| Kiện hàng | Đơn vị đóng gói, quét mã và bàn giao vật lý | Quét một kiện không chứng minh người nhận đã nhận đủ mọi dòng hàng bên trong |
| Vận đơn | Tham chiếu vận chuyển gắn với phạm vi hàng được giao cho dịch vụ vận chuyển | Không mặc định một vận đơn luôn tương ứng một kiện hoặc một lần giao |
| Lần giao | Một lần thực hiện giao nhận cụ thể, có phạm vi hàng, thời gian và kết quả riêng | Đóng lần giao không có nghĩa mọi hàng của đơn đã giao xong |
| Phần hàng cần phân loại | Số lượng cụ thể của một dòng hàng, có liên kết về đơn và kiện chứa nó | Không được dùng riêng mã SKU để nhận diện phần hàng nếu SKU đó xuất hiện ở nhiều kiện |

Quan hệ giữa các đối tượng phải được xác định theo mô hình thực tế của dịch vụ. Ví dụ trong bài sử dụng một vận đơn cho nhiều kiện, mỗi kiện có mã riêng; không coi đó là mô hình duy nhất.

### 1.2. Mức phân loại phải nhỏ bằng mức cho phép giao một phần

Nếu chỉ cho phép nhận hoặc từ chối **nguyên kiện**, đơn vị phân loại là kiện. Không ghi “đã giao 2/3 kiện” theo nghĩa một phần bên trong kiện khi quy trình không cho mở kiện và tách hàng.

Nếu cho phép người nhận giữ một phần hàng trong kiện, cần quản lý ít nhất:

- Mã kiện gốc, dòng hàng trong kiện, SKU và đơn vị tính.
- Số lượng giao, từ chối và chưa xử lý của từng dòng.
- Biên bản hoặc bằng chứng thể hiện việc mở kiện, tách số lượng và kết quả người nhận xác nhận.
- Mã bao gói hoặc kiện mới cho phần còn lại khi đóng gói lại; liên kết nguồn để không tạo thêm số lượng cần giao.
- Người giữ phần hàng còn lại và bằng chứng bàn giao tiếp theo.

Hàng quản lý theo số sê-ri cần nhận diện tới từng sê-ri. Hàng quản lý theo số lượng có thể chia một dòng thành các phần định lượng, nhưng tổng các phần phải bằng số lượng nguồn. “Đã nhận một ít” không đủ để hạch toán kết quả.

**Ví dụ:** Kiện K02 có 3 hộp cùng SKU A. Người nhận giữ 1 hộp, từ chối 1 hộp và yêu cầu giao sau 1 hộp. Chỉ một trạng thái ở cấp kiện không thể thay thế ba số lượng này. Nếu nghiệp vụ không cho tách kiện, trường hợp đó phải được xử lý theo quy trình ngoại lệ, không tự ghi nhận như một lần giao một phần hợp lệ.

## 2. Định nghĩa ba nhóm tại một thời điểm chốt

### 2.1. Nhóm đã giao

Một phần hàng thuộc nhóm **đã giao** khi có kết quả bàn giao được chấp nhận theo quy định của dịch vụ, xác định được đúng phần hàng, đúng số lượng và người nhận hoặc người nhận thay hợp lệ.

Bằng chứng có thể là phiếu nhận ký xác nhận, dữ liệu xác nhận điện tử, mã xác thực hoặc tổ hợp chứng cứ được quy trình chấp nhận. Không mặc định mọi dịch vụ đều yêu cầu cùng một loại bằng chứng.

Các dấu hiệu sau không tự chứng minh đã giao:

- Quét xuất kho, lên xe hoặc đến điểm giao.
- Cuộc gọi cho người nhận.
- Trạng thái “đã đến nơi” của nhân viên giao nhận.
- Ảnh kiện đặt tại một vị trí nhưng chưa đáp ứng điều kiện giao được phép.
- Tiền đã được nhập vào ứng dụng nhưng không rõ ứng với phần hàng nào.

Đã giao là kết quả giao nhận; đã thu tiền và đã nộp tiền là các sự kiện tài chính khác. Nếu hàng đã được bàn giao hợp lệ nhưng phát sinh sai lệch COD, cần giữ đúng sự thật giao nhận và mở ngoại lệ tiền, không đổi hàng về “chờ giao” chỉ để làm cân số tiền.

### 2.2. Nhóm bị từ chối

Một phần hàng thuộc nhóm **bị từ chối** khi có bằng chứng người nhận không chấp nhận phần hàng đó, kèm số lượng và lý do đủ rõ theo quy trình.

Cần phân biệt:

| Tình huống | Cách hiểu về kết quả giao nhận |
|---|---|
| Người nhận xác nhận không lấy 2 hộp vì không đúng loại đã đặt | Có thể ghi từ chối 2 hộp sau khi xác minh đúng dòng và bằng chứng |
| Không liên lạc được hoặc người nhận vắng mặt | Chưa phải bằng chứng từ chối; hàng còn chờ xử lý giao tiếp theo |
| Nhân viên thiếu thời gian để ghé điểm giao | Hàng chưa được giao, không phải khách từ chối |
| Người nhận yêu cầu giao vào ngày khác, chưa quyết định nhận hay không | Chờ giao với lý do hẹn lại |
| Đã nhận hợp lệ rồi mới yêu cầu trả hàng | Thuộc nghiệp vụ trả hàng sau giao, không tự sửa thành từ chối tại cửa |

**Từ chối không đồng nghĩa với đã hoàn kho.** Hàng có thể bị từ chối nhưng vẫn ở trên xe, đang chuyển về kho hoặc đã được kho nhận lại. Kết quả giao nhận và tình trạng lưu giữ phải được theo dõi riêng.

### 2.3. Nhóm còn chờ giao

Trong phạm vi phân loại của bài, **còn chờ giao** là phần hàng chưa có kết quả đã giao hoặc từ chối đang có hiệu lực tại thời điểm chốt. Nhóm này bao gồm hàng chưa lên tuyến, hàng hẹn lại, hàng chưa giao hết trong lần giao hiện tại và hàng đang chờ xác minh bằng chứng.

Phải có lý do chi tiết để không làm mọi trường hợp trông giống nhau:

| Lý do chờ | Ý nghĩa vận hành | Thông tin cần nhìn thấy |
|---|---|---|
| Chưa phân tuyến | Hàng còn tại kho hoặc điểm trung chuyển | Vị trí, người giữ, kế hoạch phân tuyến |
| Hẹn giao lại | Đã thống nhất lần giao sau | Thời gian hẹn được xác nhận, phần hàng được hẹn |
| Không liên lạc được | Chưa có quyết định nhận hoặc từ chối | Lịch sử liên hệ và bước xử lý tiếp |
| Chưa giao hết | Lần giao đã kết thúc nhưng vẫn còn phần chưa xử lý | Số lượng, người giữ, kế hoạch tiếp theo |
| Chờ bằng chứng | Có thông tin giao nhận nhưng chưa đủ điều kiện công nhận | Bằng chứng thiếu, người xử lý, thời điểm cần đối chiếu |
| Ngoại lệ hàng hóa | Có sai lệch vật lý cần xác minh trước khi tiếp tục | Số lượng nghi vấn, biên bản, trách nhiệm xử lý |

“Chờ giao” không phải lời hứa rằng hàng chắc chắn sẽ được giao ngay. Ví dụ hàng chờ xác minh số lượng phải được giữ xử lý, không tự đưa lên tuyến như hàng sẵn sàng giao.

Nếu phạm vi nghiệp vụ còn có kết thúc khác như hủy thực hiện hoặc kết luận tổn thất, phải bổ sung nhóm kết quả tương ứng hoặc thay đổi phạm vi bằng giao dịch có dấu vết. Không giấu các trường hợp đó trong “từ chối”, không xóa khỏi số lượng gốc để ép ba nhóm cân nhau.

### 2.4. Bảng hiện tại khác lịch sử sự kiện

Ba nhóm trên là **ảnh chụp trạng thái đang có hiệu lực**, không phải cộng mọi kết quả từng phát sinh.

Ví dụ một hộp bị từ chối ở lần giao thứ nhất, sau đó được chấp thuận giao lại. Khi chuyển hợp lệ sang kế hoạch giao lại, hộp đó thuộc nhóm chờ giao; lịch sử vẫn ghi đã từng bị từ chối. Nếu cộng “đã từng từ chối” vào bảng hiện tại, một hộp có thể bị đếm hai lần.

Vì vậy báo cáo phải ghi rõ:

- Thời điểm chốt nghiệp vụ và thời điểm dữ liệu được cập nhật.
- Phạm vi: toàn đơn, một vận đơn hay một lần giao cụ thể.
- Đang xem kết quả hiện hành hay số lần phát sinh trong lịch sử.
- Có dữ liệu chưa đồng bộ hoặc xung đột đang chờ xác minh hay không.

## 3. Sổ số lượng và bằng chứng tối thiểu

### 3.1. Nguyên tắc bảo toàn số lượng

Với một tập hàng cần thực hiện cố định, chỉ có ba kết quả trong phạm vi đang xét:

```text
Số lượng cần phân loại
  = Số lượng đã giao
  + Số lượng bị từ chối đang có hiệu lực
  + Số lượng còn chờ giao
```

Đẳng thức phải kiểm tra theo **từng dòng hàng và đơn vị tính**, rồi mới tổng hợp. Không cộng “3 thùng + 2 hộp” thành 5 đơn vị nếu chưa có quy đổi được chấp thuận. Tổng theo SKU cũng chưa đủ nếu có hai dòng cùng SKU nhưng khác lô, giá thu hộ hoặc điều kiện nhận.

Mỗi phần hàng chỉ nằm trong một nhóm hiện hành. Các lỗi phải chặn hoặc giữ đối chiếu gồm:

- Tổng ba nhóm lớn hơn số lượng cần thực hiện.
- Số lượng âm hoặc tách một đơn vị không thể chia nhỏ.
- Cùng một phần hàng vừa đã giao vừa từ chối.
- Đóng gói lại làm kiện gốc và kiện mới cùng được tính là hai nguồn hàng.
- Chuyển sang vận đơn mới rồi cộng cả hai vận đơn vào nhu cầu của đơn.

Nếu có thay đổi số lượng cần thực hiện, phải lưu phiên bản hoặc giao dịch điều chỉnh phạm vi được phép. Sửa trực tiếp số lượng gốc sẽ làm mất khả năng giải thích chênh lệch.

### 3.2. Dữ liệu để truy vết từng kết luận

| Nhóm dữ liệu | Nội dung cần có | Dùng để quyết định gì? |
|---|---|---|
| Phạm vi gốc | Mã đơn, dòng đơn, số lượng cần thực hiện, đơn vị tính, phiên bản | Số lượng nào phải được phân loại? |
| Đóng gói và vận chuyển | Mã kiện, dòng trong kiện, vận đơn, liên kết tách/gộp kiện | Phần hàng vật lý nào đáp ứng dòng đơn? |
| Lần giao | Mã lần giao, danh sách hàng được giao đi, nhân viên phụ trách | Kết quả thuộc lần nào, không thuộc lần nào? |
| Kết quả chi tiết | Số lượng nhận, từ chối, chưa xử lý; mã lý do | Phân ba nhóm theo số lượng |
| Bằng chứng giao nhận | Mã chứng từ, người xác nhận hợp lệ, phạm vi hàng, thời điểm | Kết quả có đủ điều kiện công nhận không? |
| Nhật ký sự kiện | Mã sự kiện, nguồn, mã thao tác, thời gian xảy ra và thời gian nhận | Phát hiện quét trùng, đến trễ và sai thứ tự |
| Lưu giữ và bàn giao | Bên giao, bên nhận, vị trí, số lượng, biên bản chênh lệch | Ai chịu trách nhiệm với phần chưa giao hoặc từ chối? |
| Thu hộ | Cơ sở tính COD, số phải thu theo phần nhận, giao dịch thu, bảng kê nộp | Thu đúng phần hàng nào, lệch ở khâu nào? |
| Điều chỉnh | Sự kiện bị điều chỉnh, lý do, thẩm quyền, bằng chứng bổ sung | Kết quả cũ có còn hiệu lực không? |

Chỉ lưu các thông tin người nhận cần thiết theo quy trình. Mục tiêu là chứng minh giao nhận và truy vết trách nhiệm, không thu thập thêm dữ liệu cá nhân không liên quan.

### 3.3. Nhật ký quét mã chỉ là một lớp bằng chứng

Một bản ghi `SCAN_DELIVERED` có thể là thao tác trên thiết bị, không tự động là kết luận nghiệp vụ cuối cùng. Cần kiểm tra:

1. Mã quét có xác định đúng kiện trong đúng lần giao không?
2. Sự kiện áp dụng nguyên kiện hay số lượng cụ thể bên trong?
3. Có bằng chứng nhận hàng tương ứng không?
4. Kiện đã có kết quả có hiệu lực hoặc đã bị điều chỉnh chưa?
5. Sự kiện có trùng thao tác đã xử lý trước đó không?
6. Có xung đột với số lượng, lần giao hoặc bàn giao đã được xác nhận không?

Nếu thiếu dữ liệu để xác định đúng số lượng, không lấy toàn bộ số lượng kiện làm mặc định. Giữ phần chưa đủ căn cứ ở trạng thái chờ xác minh và nêu rõ ảnh hưởng đến báo cáo.

## 4. Quy trình xác định ba nhóm

Sơ đồ dưới đây biểu diễn luồng đối chiếu tại trung tâm. Nhánh xung đột không tự hủy kết quả đã được xác nhận; chỉ phần chưa đủ căn cứ bị giữ chờ xác minh trước khi tính lại ảnh chụp hiện hành.

```mermaid
flowchart TD
    A["Chốt phạm vi, phiên bản và thời điểm báo cáo"] --> B["Lập các phần hàng không chồng lấn"]
    B --> C["Ghép lần giao, bằng chứng và nhật ký quét"]
    C --> D["Loại tác động lặp của cùng thao tác"]
    D --> E{"Bằng chứng hoặc số lượng có xung đột?"}
    E -- "Có" --> F["Giữ kết quả hợp lệ; chờ xác minh phần xung đột"]
    F -- "Có kết luận hoặc điều chỉnh được duyệt" --> C
    E -- "Không" --> G["Phân loại đã giao, từ chối và còn chờ"]
    G --> H{"Từng dòng có bảo toàn số lượng?"}
    H -- "Không" --> F
    H -- "Có" --> I["Gắn người giữ, vị trí và bước xử lý phần còn lại"]
    I --> J["Đối chiếu COD riêng và công bố kết quả có thời điểm chốt"]
```

### Bước 1: Chốt phạm vi và nguồn số lượng

Chọn đơn hoặc tập vận đơn cần đối chiếu, phiên bản số lượng và thời điểm chốt. Lấy danh sách dòng hàng từ yêu cầu thực hiện đã được chấp thuận, nối với bảng đóng gói và các thay đổi tách kiện.

Không dùng danh sách hàng trên xe làm toàn bộ số lượng của đơn. Hàng còn ở kho vẫn thuộc phạm vi toàn đơn, dù chưa xuất hiện trong lần giao đang kiểm tra.

### Bước 2: Lập danh sách các phần hàng không chồng lấn

Với mỗi dòng trong kiện, xác định số lượng nguồn và các phần đã tách. Giữ liên kết về dòng gốc. Với kiện đóng lại, ghi rõ mã mới thay thế phần nào của mã cũ; mã cũ không được tiếp tục là nguồn đang hoạt động cho cùng lượng hàng.

Một cách biểu diễn cho kiện có 3 hộp là:

```text
K02 / dòng A / 3 hộp
  ├─ phần 01: 1 hộp nhận
  ├─ phần 02: 1 hộp từ chối
  └─ phần 03: 1 hộp chưa giao
```

Các phần là đối tượng quản lý số lượng trong sổ giao nhận. Chúng không nhất thiết đều trở thành kiện vật lý riêng, nhưng phần mang đi tiếp phải có nhận diện và biên bản phù hợp với cách đóng gói thực tế.

### Bước 3: Ghép kết quả với bằng chứng

Đối chiếu phiếu giao nhận, nhật ký quét và dữ liệu thu hộ theo mã lần giao, mã kiện và phần hàng. Chấp nhận kết quả khi thỏa điều kiện của dịch vụ; tách phần chưa đủ bằng chứng ra khỏi phần đã xác nhận.

Không ghi toàn bộ kiện là đã giao chỉ vì phiếu ghi nhận một phần. Không ghi mọi phần chưa nhận là bị từ chối nếu người nhận chỉ từ chối một số lượng cụ thể.

### Bước 4: Xử lý trùng và xung đột trước khi tổng hợp

Giữ nhật ký gốc nhưng chỉ áp dụng một lần cho cùng thao tác nghiệp vụ đã xác định. Sự kiện đến sau không đương nhiên đúng hơn. Khi hai kết quả không thể cùng đúng, giữ kết quả đã được xác nhận theo quy tắc của dịch vụ và mở đối chiếu; không để sự kiện cuối cùng ghi đè âm thầm.

### Bước 5: Xác định nhóm hiện hành của từng phần

Ưu tiên kết quả đang có hiệu lực, có chứng cứ và không bị giao dịch điều chỉnh hợp lệ thay thế. Các phần còn lại được ghi chờ giao hoặc chờ xác minh với lý do cụ thể. Không dùng một thứ tự ưu tiên cứng kiểu “đã giao luôn thắng từ chối” để bỏ qua xung đột bằng chứng.

### Bước 6: Tổng hợp theo nhiều góc nhìn nhưng không đổi ý nghĩa

- Theo dòng đơn: số lượng đã giao, từ chối và chờ của từng dòng.
- Theo kiện: nhận nguyên kiện, kết quả hỗn hợp hoặc chưa có kết quả; kèm số lượng chi tiết nếu được tách.
- Theo lần giao: chỉ tính hàng thuộc phạm vi lần giao đó.
- Theo đơn hoặc vận đơn: bao gồm mọi phần trong phạm vi, kể cả phần còn ở kho.

Tên trạng thái tổng phải được định nghĩa rõ. Ví dụ “giao một phần” có thể mô tả việc đã nhận ít nhất một phần nhưng chưa nhận hết; nó không cho biết phần còn lại là từ chối hay đang chờ. Giao diện và báo cáo cần hiển thị ba số lượng thay vì chỉ một nhãn.

### Bước 7: Gắn phần còn lại với hành động và trách nhiệm

Hàng chờ cần người giữ, vị trí, lý do và bước xử lý tiếp. Hàng từ chối cần hướng xử lý được phép như mang về kho, chờ xác nhận hoặc giao lại nếu được chấp thuận. Ghi nhận riêng việc kho đã nhận lại và các chênh lệch bàn giao.

Đối chiếu COD của phần đã giao trước khi kết luận hoàn tất tài chính. Một lần giao có thể đã đóng về kết quả thực hiện nhưng vẫn đang chờ nộp tiền hoặc xử lý chênh lệch.

## 5. Sản phẩm mẫu: một đơn có bốn kiện

### 5.1. Dữ kiện

Đơn DH-301 có vận đơn VD-301, gồm 12 hộp. Dịch vụ trong ví dụ cho phép tách hàng trong kiện tại điểm giao nếu phiếu ghi chi tiết và người nhận xác nhận. Không có thanh toán trước, giảm giá hay phí riêng; COD được thu theo giá từng hộp thực nhận.

| Kiện | Dòng hàng | Số lượng nguồn | Đơn giá COD/hộp | Phạm vi lần giao LG-01 |
|---|---|---:|---:|---|
| K01 | A | 3 hộp | 100.000 đồng | Có |
| K02 | A | 3 hộp | 100.000 đồng | Có |
| K03 | B | 4 hộp | 150.000 đồng | Có |
| K04 | C | 2 hộp | 200.000 đồng | Không, còn tại kho |

LG-01 mang đi 10 hộp thuộc K01, K02, K03. Tại thời điểm chốt sau khi LG-01 kết thúc, dữ liệu đã được xác nhận như sau:

| Phạm vi bằng chứng | Đã nhận | Từ chối | Chưa giao | Ghi chú |
|---|---:|---:|---:|---|
| K01 / A | 3 | 0 | 0 | Phiếu nhận đủ 3 hộp |
| K02 / A | 1 | 1 | 1 | Phiếu tách rõ ba phần; 1 hộp hẹn giao tiếp |
| K03 / B | 1 | 1 | 2 | Phiếu tách rõ ba phần; 2 hộp chưa giao trong lần này |
| K04 / C | 0 | 0 | 2 | Còn tại kho, chưa thuộc LG-01 |

Hai hộp bị từ chối vẫn do nhân viên LG-01 giữ để bàn giao lại. Ba hộp chưa giao thuộc K02 và K03 cũng do nhân viên này giữ. Đây là hai nhóm kết quả khác nhau dù cùng ở trên xe.

### 5.2. Kết quả theo dòng đơn

| Dòng | Cần phân loại | Đã giao | Bị từ chối | Còn chờ giao | Kiểm tra |
|---|---:|---:|---:|---:|---|
| A | 6 | 4 | 1 | 1 | 6 = 4 + 1 + 1 |
| B | 4 | 1 | 1 | 2 | 4 = 1 + 1 + 2 |
| C | 2 | 0 | 0 | 2 | 2 = 0 + 0 + 2 |
| **Toàn đơn** | **12** | **5** | **2** | **5** | **12 = 5 + 2 + 5** |

Trong ví dụ, các dòng cùng dùng đơn vị hộp nên có thể cộng tổng số hộp. Việc tổng hợp không thay thế kiểm tra theo dòng.

Kết luận đúng:

- Toàn đơn đã giao 5 hộp, từ chối 2 hộp và còn chờ 5 hộp.
- Riêng LG-01 đã giao 5 hộp, từ chối 2 hộp và còn 3 hộp chưa giao trong phạm vi lần này.
- K04 không phải “giao thất bại ở LG-01”, vì chưa được đưa vào lần giao đó.
- Chỉ K01 được nhận nguyên kiện. K02 và K03 có kết quả hỗn hợp; không thể báo “đã giao 3 kiện” để hàm ý nhận đủ cả ba.
- Sau bàn giao lại, cần đối chiếu 5 hộp còn trên xe: 2 hộp từ chối và 3 hộp chưa giao. Hai hộp của K04 vẫn nằm tại kho, không cộng vào lượng nhân viên phải mang về.

### 5.3. Đối chiếu COD theo phần thực nhận

```text
COD của phần đã giao
  = 4 hộp A × 100.000 + 1 hộp B × 150.000
  = 550.000 đồng

Giá trị phần từ chối
  = 1 hộp A × 100.000 + 1 hộp B × 150.000
  = 250.000 đồng

Giá trị phần chờ
  = 1 hộp A × 100.000 + 2 hộp B × 150.000 + 2 hộp C × 200.000
  = 800.000 đồng

Tổng giá trị phạm vi gốc = 1.600.000 đồng
                       = 550.000 + 250.000 + 800.000
```

Công thức này chỉ dùng được vì ví dụ đã nêu rõ không có phí, giảm giá hoặc thanh toán trước. Trong dịch vụ thực tế, phải xác định cách phân bổ tiền đã trả, phí không hoàn, giảm giá và làm tròn trước khi tính số phải thu cho phần nhận.

Nếu phiếu thu của LG-01 ghi 700.000 đồng, chênh lệch so với số phải thu là **thừa 150.000 đồng**. Không tự tăng số lượng đã giao để khớp 700.000 đồng. Cần xác minh tiền thực thu, dữ liệu nhập, phạm vi giao dịch và cách phân bổ; xử lý chênh lệch theo thẩm quyền.

Cũng không gộp hai chênh lệch sau thành một:

| Lớp đối chiếu | Cặp dữ liệu cần so | Ý nghĩa |
|---|---|---|
| Thu tại điểm giao | Số phải thu của phần nhận với giao dịch thực thu đã xác minh | Có thu đúng khách và đúng số tiền không? |
| Nộp sau tuyến | Tổng thực thu đã xác minh với tiền hoặc chứng từ đã nộp | Nhân viên đã nộp đủ phần tiền họ thực sự thu chưa? |

Ứng dụng có thể đã ghi một số tiền nhưng chưa đủ để kết luận tiền mặt thực tế đang được giữ là bao nhiêu. Bảng kê COD phải phân biệt số khai báo, số xác minh và số đã bàn giao.


### 5.4. Bộ quy tắc đầu ra và lý do thiết kế

Sản phẩm bàn giao của ca DH-301 gồm bảng kết quả theo dòng ở mục 5.2, phép đối chiếu tiền ở mục 5.3 và bảng quyết định vận hành sau đây. Các tiêu chí GN-01 đến GN-12 ở phần nghiệm thu là đầu ra kiểm chứng tương ứng của bộ quy tắc này.

| Đầu vào đã xác minh | Quyết định có hiệu lực | Đầu ra và việc phải bàn giao |
|---|---|---|
| Phiếu K01 nhận đủ 3 hộp A | Ghi đã giao 3 hộp; kết thúc phần hàng này tại LG-01 | Liên kết phiếu nhận với 3 hộp A và số phải thu 300.000 đồng; không lập giao tiếp cho K01 |
| Phiếu K02 và K03 chia rõ phần nhận, từ chối, hẹn lại hoặc chưa giao | Ghi nhận theo từng phần, không gán một kết quả cho toàn kiện | K02: 1/1/1; K03: 1/1/2 theo thứ tự đã giao/từ chối/chờ; giữ 5 hộp trên xe với nhận diện từng phần |
| K04 còn ở kho, không thuộc LG-01 | Ghi 2 hộp C chờ trong toàn đơn, không tính là hàng phải mang về của nhân viên LG-01 | Gắn vị trí kho và người giữ theo sổ kho; kế hoạch giao sau phải nêu rõ K04 |
| Nhân viên mang 5 hộp về bàn giao | Chỉ chuyển trách nhiệm lưu giữ khi kho xác nhận số thực nhận | Tách 2 hộp từ chối và 3 hộp chờ trong biên bản; nếu kho nhận thiếu thì mở chênh lệch bàn giao, không sửa kết quả khách đã nhận |
| Phiếu khai thu 700.000 đồng so với số phải thu 550.000 đồng | Gắn ngoại lệ khai thu thừa 150.000 đồng với LG-01, chờ xác minh | Giữ kết quả toàn đơn 5/2/5; tách số khai thu, số thực thu đã xác minh và số đã nộp, không tự tạo giao dịch hoàn tiền |

Ba lựa chọn thiết kế cần bảo vệ khi rà soát:

1. **Sổ theo phần hàng thay vì nhãn đơn:** K02 có ba kết quả cùng lúc. Liên kết phần hàng về dòng và kiện gốc cho phép chứng minh 6 hộp A = 4 nhận + 1 từ chối + 1 chờ, kể cả khi đóng gói lại.
2. **Tách kết quả khỏi người giữ:** Hai hộp từ chối và ba hộp chờ cùng trên xe nhưng có hướng xử lý khác nhau. Biên bản kho nhận lại chuyển trách nhiệm của đúng năm hộp, không biến chúng thành hàng khách đã nhận.
3. **Tách hàng khỏi tiền:** 550.000 đồng xuất phát từ năm hộp có bằng chứng nhận và chính sách giá của ca này. Số khai thu 700.000 đồng chỉ tạo vấn đề đối chiếu tiền; sửa số hộp để khớp tiền sẽ phá cả bằng chứng lẫn sổ số lượng.

**Nhánh biên về bằng chứng:** Nếu phiếu K03 mới chỉ ghi “nhận một phần” và chưa xác định được số hộp, đây là một nhánh giả định độc lập, không cộng thêm vào bảng kết quả đã xác minh ở mục 5.2. Khi đó chỉ K01 và phần nhận của K02 đủ căn cứ: toàn đơn tạm ghi 4 hộp đã giao, 1 hộp từ chối và 7 hộp chờ; trong 7 hộp chờ có 4 hộp K03 chờ xác minh, không được tự xếp là sẵn sàng giao lại. Số phải thu đã có căn cứ là 400.000 đồng cho phần A, chưa phải tổng COD cuối của cả lần giao. Sau khi bổ sung phiếu K03 hợp lệ như dữ kiện ban đầu, kết quả mới trở về 5/2/5 và 550.000 đồng; phải lưu dấu lần cập nhật thay vì sửa im lặng bảng kê đã chốt.

## 6. Chuyển nhóm khi có lần giao sau hoặc điều chỉnh

### 6.1. Từ chối rồi giao lại

Tiếp tục ví dụ, khách đồng ý nhận lại 1 hộp A từng từ chối trong K02 và yêu cầu được xử lý theo một lần giao mới. Giả sử đã có chấp thuận hợp lệ và phần hàng đó được chuyển vào kế hoạch giao lại.

| Thời điểm | Đã giao | Từ chối hiện hành | Chờ giao | Diễn giải |
|---|---:|---:|---:|---|
| Sau LG-01 | 5 | 2 | 5 | Kết quả ban đầu |
| Sau khi chuyển 1 hộp A sang giao lại | 5 | 1 | 6 | Một phần từ chối chuyển sang chờ, không thêm hàng mới |
| Sau khi hộp A đó được nhận hợp lệ ở LG-02 | 6 | 1 | 5 | Một phần chờ chuyển sang đã giao |

Lịch sử vẫn có 2 hộp từng bị từ chối ở LG-01. Báo cáo “số lượng từ chối hiện hành” là 1 hộp sau điều chỉnh; báo cáo lịch sử từ chối của LG-01 vẫn là 2 hộp. Hai báo cáo trả lời hai câu hỏi khác nhau.

Chỉ một yêu cầu liên hệ lại chưa đủ để tự động chuyển nhóm. Cần xác định mốc nghiệp vụ cụ thể mà dịch vụ công nhận việc mở lại phần hàng: ai được chấp thuận, phần nào được mở lại, lần giao mới nào tiếp nhận và ai đang giữ hàng.

### 6.2. Hàng đã giao rồi trả lại

Nếu người nhận đã nhận hợp lệ 1 hộp B rồi hôm sau yêu cầu trả, phải lập yêu cầu trả hàng và theo dõi thu hồi. Không biến lịch sử LG-01 thành “khách từ chối 2 hộp B”. Báo cáo cần phân biệt:

- Số lượng đã bàn giao hợp lệ trong lịch sử.
- Số lượng đang được yêu cầu trả hoặc đã thu hồi.
- Số lượng ròng người nhận còn giữ, nếu nghiệp vụ cần chỉ tiêu đó.

Đây là các chỉ tiêu khác nhau. Thay đổi ý nghĩa của “đã giao” giữa các màn hình sẽ làm báo cáo kho, giao nhận và COD không thể đối chiếu.

### 6.3. Sửa kết quả ghi nhầm

Nếu nhân viên nhập nhầm từ chối thành đã giao, cần giao dịch điều chỉnh liên kết tới kết quả sai, nêu phần hàng, lý do, người có thẩm quyền và bằng chứng. Bản ghi sai được giữ để truy vết nhưng không còn đóng góp vào trạng thái hiện hành sau khi điều chỉnh được duyệt.

Không cho phép sửa tay trạng thái tổng của đơn để bỏ qua dòng chi tiết. Khi điều chỉnh số lượng đã nhận, phải xác định ảnh hưởng đến COD và việc bàn giao hàng còn lại; không tự tạo hoàn tiền chỉ từ một thay đổi trạng thái.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân hoặc hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Quét trùng cùng một thao tác | Cộng hai lần số lượng nhận | Cùng mã sự kiện và cùng nội dung đã xử lý thì không tạo tác động mới. Lưu dấu lần nhận lại nếu cần truy vết |
| Cùng mã sự kiện nhưng nội dung khác | Một kết quả được sửa lén qua đồng bộ | Giữ xung đột để đối chiếu; không coi đó là bản cập nhật thông thường |
| Hai mã sự kiện cho cùng thao tác thực tế | Vẫn đếm đôi dù đã kiểm tra mã sự kiện | Đối chiếu mã thao tác gốc, chứng từ và phần hàng. Chỉ gộp khi xác định là cùng nghiệp vụ; không tự gộp mọi sự kiện cùng SKU vì có thể là hai phần nhận khác nhau |
| Quét “đang giao” đến sau bằng chứng nhận | Hàng đã giao bị đẩy ngược về chờ | Xét quan hệ nghiệp vụ và lần giao, không lấy thời gian nhận dữ liệu làm thứ tự duy nhất |
| Bằng chứng từ chối cũ đến sau khi đã giao lại hợp lệ | Hàng nhận ở lần sau bị đổi thành từ chối | Gắn kết quả về đúng lần giao và thời điểm hiệu lực; giữ lịch sử cũ, không ghi đè kết quả mới chỉ vì đến muộn |
| Thiết bị mất kết nối | Văn phòng kết luận hàng chưa giao trong khi người nhận đã nhận | Phân biệt kết quả tạm lưu trên thiết bị và kết quả trung tâm đã xác nhận; hiển thị thời điểm cập nhật và cảnh báo dữ liệu trễ |
| Đồng bộ sau mất kết nối vượt số lượng nguồn | Số liệu tổng vẫn được cộng mặc dù mâu thuẫn | Giữ phần xung đột chờ xử lý. Không tự cắt bớt số lượng của sự kiện để làm cân |
| Phiếu chỉ ghi “nhận một phần” | Không biết bao nhiêu nhận, bao nhiêu từ chối | Yêu cầu chi tiết theo dòng và số lượng. Chưa đủ bằng chứng thì chưa kết luận cho phần không xác định |
| Kho quét nhận kiện mang về | Hàng từ chối bị hiểu thành đã giao lại cho khách | Chỉ cập nhật lưu giữ và bàn giao tương ứng. “Kho nhận lại” không phải “người nhận chấp nhận” |
| Khai từ chối nhưng thực tế khách vắng mặt | Tỷ lệ từ chối tăng sai, xử lý hoàn sớm | Tách lý do chưa giao với hành vi từ chối; kiểm tra bằng chứng người nhận |
| COD lệch | Sửa trạng thái hàng để khớp tiền | Mở ngoại lệ tài chính gắn với phần hàng; chỉ sửa kết quả giao nhận nếu có bằng chứng kết quả đó sai |

### Đặc biệt với dữ liệu ngoại tuyến

Nhật ký cần phân biệt ít nhất thời gian sự kiện xảy ra trên thiết bị và thời gian hệ thống trung tâm nhận được. Đồng hồ thiết bị có thể lệch, nên hai mốc thời gian này không đủ để giải quyết mọi xung đột. Cần kết hợp mã lần giao, mã thao tác, chuỗi sự kiện và chứng từ.

Trên thiết bị, có thể hiển thị “đã ghi nhận nhận 1 hộp, chờ đồng bộ”. Tại trung tâm, phần đó vẫn phải được diễn đạt đúng mức độ xác nhận, chẳng hạn “chờ xác minh do dữ liệu ngoại tuyến chưa đến”, thay vì khẳng định khách chưa nhận.

Sau đồng bộ, kết quả cần được kiểm tra và áp dụng lại có kiểm soát. Nếu mốc chốt báo cáo trước đó bị ảnh hưởng, cần chỉ ra dữ liệu đến muộn và phiên bản kết quả được cập nhật. Không sửa im lặng một bảng kê đã dùng cho bàn giao hoặc quyết toán.

## 7. Quy tắc và tiêu chí nghiệm thu có thể kiểm chứng

Quy tắc cần nói rõ điều kiện, tác động số lượng và dấu vết phải giữ lại. Các tiêu chí dưới đây dùng mô hình và giả định của ví dụ, không thay thế việc chốt chính sách riêng của từng dịch vụ.

| Mã | Điều kiện và hành động | Kết quả phải quan sát được |
|---|---|---|
| GN-01 | K02 có 3 hộp A; phiếu hợp lệ ghi nhận 1, từ chối 1, hẹn lại 1 | Ba nhóm của K02 lần lượt là 1, 1, 1; tổng bằng 3; xem được bằng chứng của từng kết quả |
| GN-02 | Quét xuất tuyến đủ 3 hộp nhưng chưa có kết quả nhận | Không tăng số đã giao; hiển thị 3 hộp chờ với tình trạng đang trên tuyến |
| GN-03 | Dịch vụ chỉ cho nhận nguyên kiện nhưng người dùng nhập nhận 1 trong 3 hộp của kiện | Không xác nhận giao một phần như nghiệp vụ thông thường; thông báo điều kiện không được phép và đưa vào xử lý ngoại lệ |
| GN-04 | Nhận lại đúng sự kiện xác nhận K01 đã giao 3 hộp | Số đã giao của K01 vẫn là 3, không thành 6; có thể truy vết sự kiện nhận lại |
| GN-05 | Sự kiện “đang giao” của LG-01 đến sau xác nhận nhận K01 hợp lệ | K01 vẫn đã giao; sự kiện đến muộn không làm thoái lui kết quả |
| GN-06 | Phiếu K03 không nêu số lượng trong mô tả “khách lấy một phần” | Không mặc định 4 hộp đã giao hoặc 4 hộp từ chối; hiển thị phần chưa xác định và yêu cầu bổ sung |
| GN-07 | Đã ghi nhận 2 hộp của một dòng nguồn 3 hộp, thêm kết quả nhận 2 hộp khác nhưng chưa có căn cứ tách hợp lệ | Không ghi tổng đã giao 4/3; hiển thị xung đột cần đối chiếu, giữ nhật ký gốc |
| GN-08 | Thiết bị lưu ngoại tuyến kết quả giao một phần rồi gửi lại nhiều lần | Trước đồng bộ có nhãn dữ liệu tạm/chưa xác nhận phù hợp; sau khi được chấp nhận, mỗi thao tác chỉ có một tác động số lượng |
| GN-09 | Chuyển hợp lệ 1 hộp A từ chối sang kế hoạch giao lại | Hiện hành toàn đơn đổi từ 5/2/5 thành 5/1/6; lịch sử LG-01 vẫn giữ 2 hộp từ chối |
| GN-10 | Kho xác nhận nhận lại 2 hộp từ chối của LG-01 | Kết quả từ chối không tự đổi thành đã giao; bên giữ hàng và thời điểm bàn giao được cập nhật |
| GN-11 | Toàn đơn có 5 hộp chờ, trong đó 2 hộp chưa đi tuyến | Báo cáo toàn đơn hiển thị 5 hộp chờ; báo cáo phần chưa giao của LG-01 hiển thị 3 hộp, không gán K04 vào LG-01 |
| GN-12 | Phần nhận hợp lệ có COD phải thu 550.000 đồng nhưng giao dịch khai thu là 700.000 đồng | Giữ 5 hộp đã giao; báo chênh lệch khai thu thừa 150.000 đồng để xác minh, không tự đổi số lượng |

Ngoài số tổng, khi nghiệm thu cần mở được đường truy vết từ dòng đơn đến phần hàng, lần giao, chứng từ nhận hoặc từ chối, sự kiện nguồn và người đang giữ hàng chưa giao. Một màn hình hiển thị đúng tổng nhưng không xác định được phần hàng cụ thể vẫn chưa đủ cho vận hành giao tiếp hoặc hoàn hàng.

## Bài thực hành

Các bài dưới đây độc lập với nhau và với ca DH-301. Chỉ dùng giả định đã nêu trong từng bài, không cộng số lượng giữa các bài.

### Bài 1. Lập bảng ba nhóm theo phần hàng

Đơn DH-B1 có 8 hộp dòng X; kiện P11 chứa 3 hộp, P12 chứa 5 hộp. Cả hai kiện thuộc LG-B1, dịch vụ cho phép tách hàng trong kiện. Phiếu hợp lệ xác nhận P11 nhận đủ 3 hộp; P12 nhận 1 hộp, từ chối 2 hộp và hẹn lại 2 hộp. Sau giao, nhân viên LG-B1 giữ toàn bộ phần còn lại, chưa bàn giao về kho.

Yêu cầu đầu ra: Lập bảng theo kiện và toàn đơn với bốn cột số lượng nguồn/đã giao/từ chối/chờ; kiểm tra bảo toàn số lượng. Nêu số hộp nhân viên phải bàn giao và cách tách nhóm trên biên bản, không cần tính COD.

### Bài 2. Chặn kết luận khi thiếu bằng chứng

Đơn DH-B2 có N21 chứa 3 hộp A và N22 chứa 2 hộp B, đều thuộc LG-B2. Dịch vụ chỉ cho nhận hoặc từ chối nguyên kiện. Chưa có kết quả nào được xác nhận: N21 có quét xuất tuyến và thao tác “đã giao” nhưng thiếu bằng chứng nhận bắt buộc; với N22, khách vắng mặt, nhân viên mới đề xuất ghi “từ chối” mà không có xác nhận từ khách. Một màn hình còn đề xuất ghi nhận 1 trong 3 hộp N21 là đã giao.

Yêu cầu đầu ra: Xác định ba nhóm tạm tại trung tâm theo từng kiện, ghi rõ lý do chờ. Chỉ ra đề xuất nào không đủ điều kiện, dữ liệu cần bổ sung và điều kiện để cho phép thay đổi kết quả; không tự áp dụng đề xuất thành kết quả chính thức.

### Bài 3. Thiết kế chuyển nhóm qua hai lần giao

Đơn DH-B3 có 6 hộp A trong P31, cho phép tách hàng. Sau LG-B31 đã xác nhận 2 hộp nhận, 1 hộp từ chối có mã phần R1 và 3 hộp hẹn lại có mã phần W1. R1 được người có thẩm quyền chấp thuận mở lại, liên kết sang LG-B32 và bàn giao cho nhân viên lần giao mới. Chỉ R1 thuộc LG-B32; W1 vẫn chờ kế hoạch riêng. R1 sau đó có bằng chứng nhận hợp lệ tại LG-B32. Khi kết quả này đã được xác nhận, bằng chứng từ chối cũ của R1 ở LG-B31 mới đến trung tâm.

Yêu cầu đầu ra: Lập bảng kết quả hiện hành của toàn đơn tại ba mốc: sau LG-B31, sau mở lại R1 và sau khách nhận R1. Viết ba tiêu chí Given–When–Then cho việc mở lại, nhận R1 và tiếp nhận bằng chứng cũ đến muộn; nêu số liệu lịch sử từ chối của LG-B31 còn phải giữ.

### Bài 4. Đối chiếu tổng hợp sau đồng bộ

Đơn DH-402 có 10 hộp SKU X, giá thu hộ 80.000 đồng/hộp. Hai kiện M01 chứa 4 hộp và M02 chứa 6 hộp. Dịch vụ cho phép tách trong kiện; không có phí, giảm giá hoặc thanh toán trước. Cả hai kiện thuộc cùng một lần giao.

Tại thời điểm chốt:

- Phiếu hợp lệ của M01: nhận 3 hộp, từ chối 1 hộp.
- Phiếu hợp lệ của M02: nhận 2 hộp, 4 hộp hẹn lại; không có hộp nào bị từ chối.
- Sự kiện nhận 2 hộp M02 được đồng bộ hai lần với cùng mã sự kiện và cùng nội dung.
- Nhân viên khai thu 480.000 đồng; chưa có xác minh độc lập về tiền thực tế.
- Một bản quét “đang giao” có thời điểm nghiệp vụ trước phiếu nhận M01 nhưng đến trung tâm sau phiếu đó.

Hãy xác định:

1. Số hộp đã giao, bị từ chối và còn chờ của toàn đơn.
2. Có được tính hai lần sự kiện nhận M02 hoặc đưa M01 về đang giao không? Vì sao?
3. COD phải thu và chênh lệch so với số khai thu là bao nhiêu?
4. Những thông tin nào còn cần trước khi sắp xếp giao lại 4 hộp?


<details>
<summary>Đáp án gợi ý cho Bài 1–4</summary>

### Đáp án Bài 1

| Phạm vi | Nguồn | Đã giao | Từ chối | Chờ |
|---|---:|---:|---:|---:|
| P11 | 3 | 3 | 0 | 0 |
| P12 | 5 | 1 | 2 | 2 |
| Toàn đơn | 8 | 4 | 2 | 2 |

Kiểm tra P11: 3 = 3 + 0 + 0; P12: 5 = 1 + 2 + 2; toàn đơn: 8 = 4 + 2 + 2. Nhân viên đang giữ 4 hộp, gồm 2 từ chối và 2 hẹn lại. Biên bản cần tách hai nhóm, nhận diện đúng phần hàng trong P12 và bên giao/nhận; chưa có kho xác nhận thì trách nhiệm không tự chuyển về kho.

### Đáp án Bài 2

- N21: 0 đã giao, 0 từ chối, 3 chờ xác minh bằng chứng. Quét “đã giao” chưa đáp ứng điều kiện nhận của dịch vụ nên không thể thay cho bằng chứng bắt buộc.
- N22: 0 đã giao, 0 từ chối, 2 chờ với lý do khách vắng mặt. Không gặp khách không chứng minh khách từ chối.
- Toàn đơn: 5 = 0 + 0 + 5; đây là ảnh chụp kết quả chưa được xác nhận tại trung tâm, không phải khẳng định khách thực tế chưa cầm N21.
- Cần bổ sung bằng chứng nhận đúng nguyên kiện N21 hoặc kết luận đối chiếu có thẩm quyền; với N22 cần liên hệ/hẹn lại hoặc bằng chứng từ chối hợp lệ cho cả kiện trước khi đổi nhóm. Đề xuất nhận 1 trong 3 hộp của N21 không được xác nhận theo quy trình thông thường vì chính sách chỉ cho nguyên kiện; nếu muốn thay chính sách phải qua ngoại lệ được duyệt và ghi nhận phạm vi, không tự tách số lượng.

### Đáp án Bài 3

| Mốc | Đã giao | Từ chối hiện hành | Chờ |
|---|---:|---:|---:|
| Sau LG-B31 | 2 | 1 | 3 |
| Sau mở lại R1 | 2 | 0 | 4 |
| Sau nhận R1 tại LG-B32 | 3 | 0 | 3 |

Tổng luôn bằng 6 vì R1 chuyển nhóm chứ không tạo nhu cầu mới. Ba tiêu chí mẫu:

1. **Given** R1 đang từ chối, có chấp thuận mở lại và liên kết LG-B32; **When** xác nhận mở lại và bàn giao; **Then** R1 chuyển sang chờ trong LG-B32, toàn đơn là 2/0/4, có dấu vết thẩm quyền và người giữ; W1 không tự nhập vào LG-B32.
2. **Given** LG-B32 chỉ chứa R1 đang chờ và có bằng chứng nhận hợp lệ; **When** xác nhận giao R1; **Then** toàn đơn là 3/0/3, chỉ một hộp được tăng vào đã giao, mở được bằng chứng nhận và lịch sử chuyển nhóm.
3. **Given** R1 đã nhận hợp lệ tại LG-B32; **When** bằng chứng từ chối thuộc LG-B31 đến muộn; **Then** vẫn giữ hiện hành 3/0/3, gắn chứng cứ vào lịch sử LG-B31, không hạ kết quả mới chỉ theo thời điểm nhận dữ liệu. Nếu phát hiện chứng cứ thực sự mâu thuẫn thì mở đối chiếu thay vì ghi đè.

Lịch sử LG-B31 vẫn có 1 hộp từng từ chối. Chỉ tiêu lịch sử này khác số từ chối hiện hành là 0; số lần từ chối không được cộng thêm vào số hàng nguồn.

### Đáp án Bài 4

1. Đã giao **5 hộp**, từ chối **1 hộp**, còn chờ **4 hộp**. Tổng 10 = 5 + 1 + 4; phần hẹn lại chưa phải là từ chối.
2. Không cộng lại sự kiện trùng M02. Không hạ kết quả nhận hợp lệ của M01 vì bản quét cũ đến muộn; hai lần nhận dữ liệu không phải hai lần bàn giao hàng.
3. COD phải thu là 5 × 80.000 = **400.000 đồng**. Số khai thu cao hơn **80.000 đồng**. Cần xác minh giao dịch và tiền thực tế, chưa kết luận nhân viên giữ thừa tiền chỉ từ số khai báo.
4. Cần biết đúng phần 4 hộp còn lại, nhận diện bao gói hiện tại, vị trí và người giữ, thỏa thuận hẹn lại, điều kiện nhận, phạm vi lần giao mới và COD còn phải thu theo chính sách. Một hộp từ chối phải theo dõi hướng xử lý riêng, không tự nhập chung vào 4 hộp hẹn lại; chưa có chấp thuận mở lại thì chưa được đưa hộp từ chối lên giao tiếp.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một mã quét kiện không đủ để kết luận toàn bộ dòng hàng bên trong đã giao?
2. Khách vắng mặt khác khách từ chối ở loại bằng chứng nào?
3. Vì sao báo cáo từ chối hiện hành có thể giảm trong khi lịch sử từ chối của lần giao cũ không đổi?
4. Kho nhận lại hàng bị từ chối làm thay đổi lớp thông tin nào, và lớp nào không tự thay đổi?
5. Vì sao chỉ sắp xếp theo giờ thiết bị hoặc giờ trung tâm nhận dữ liệu đều có thể cho kết quả sai?
6. Nếu COD khai thu cao hơn số phải thu, vì sao không tự tăng số lượng đã giao hoặc kết luận ngay người giao giữ thừa tiền?

<details>
<summary>Đáp án gợi ý cho Câu 1–6</summary>

1. Mã quét chủ yếu nhận diện kiện và thao tác. Cần biết phạm vi dòng/số lượng, chính sách tách kiện và bằng chứng người nhận; một kiện có thể chứa cả phần nhận, từ chối và chưa xử lý.
2. Vắng mặt chỉ chứng minh chưa thực hiện được việc nhận theo lần giao, không thể hiện quyết định không nhận. Từ chối cần xác định được người xác nhận, phần hàng, số lượng và lý do theo quy trình, nên không dùng cùng mã lý do cho hai tình huống.
3. Một phần từ chối có thể được mở lại hợp lệ và chuyển sang chờ hoặc đã nhận ở lần sau. Ảnh chụp hiện hành thay đổi còn lịch sử vẫn giữ sự kiện cũ để giải thích hành trình, không được đếm cả hai như hai phần hàng khác nhau.
4. Biên bản kho nhận lại chuyển vị trí và trách nhiệm lưu giữ theo số thực nhận. Nó không phải bằng chứng khách nhận nên không tự đổi từ chối thành đã giao; chênh lệch kho nhận là một ngoại lệ bàn giao riêng.
5. Đồng hồ thiết bị có thể lệch, còn dữ liệu có thể đến trung tâm chậm hoặc sai thứ tự. Phải kết hợp lần giao, phần hàng, mã thao tác, quan hệ sự kiện và chứng từ; thời gian là căn cứ đối chiếu chứ không phải quy tắc “bản cuối luôn thắng”.
6. Số đã giao phụ thuộc bằng chứng bàn giao chứ không phụ thuộc phép làm cân tiền. Số khai thu chưa chắc là số thực thu đã xác minh; phải đối chiếu giao dịch và bảng kê nộp riêng trước khi kết luận chênh lệch và trách nhiệm.

</details>

## Checklist nghiệm thu

- [ ] Chốt được phạm vi toàn đơn/vận đơn/lần giao, phiên bản số lượng nguồn và thời điểm cập nhật của báo cáo.
- [ ] Mỗi phần hàng truy được về dòng đơn, đơn vị tính, kiện hiện tại và liên kết tách/đóng lại mà không tạo nguồn trùng.
- [ ] Kết quả nhận hoặc từ chối tuân thủ điều kiện nguyên kiện/tách kiện và có bằng chứng đúng số lượng, người xác nhận hợp lệ.
- [ ] Từng dòng đạt nguồn = đã giao + từ chối hiện hành + chờ; không âm, không chồng nhóm và không cộng khác đơn vị khi chưa có quy đổi.
- [ ] Từ chối, vắng mặt, hẹn lại và chờ bằng chứng có lý do riêng; phần chờ xác minh không tự được coi là sẵn sàng lên tuyến.
- [ ] Thử lại cùng thao tác không tăng số lượng; cùng mã sự kiện khác nội dung hoặc vượt nguồn được giữ đối chiếu có dấu vết.
- [ ] Sự kiện đến muộn hoặc sau mất kết nối không ghi đè âm thầm kết quả hợp lệ; báo cáo hiển thị dữ liệu trễ và phiên bản cập nhật.
- [ ] Phần còn lại có người giữ, vị trí, kế hoạch xử lý và biên bản số thực nhận; kho nhận lại không bị hiểu thành khách đã nhận.
- [ ] COD phần nhận, số khai thu, số thực thu xác minh và số đã nộp được tách; ngoại lệ tiền không tự sửa số hàng hoặc tự tạo hoàn tiền.
- [ ] Mở lại, sửa sai và trả sau giao có thẩm quyền, liên kết chứng cứ và lịch sử riêng; nghiệm thu cả hiện hành lẫn lịch sử của lần giao cũ.

## Tổng kết

Điểm cốt lõi là giữ cùng lúc ba lớp thông tin: **kết quả của từng phần hàng, vị trí và trách nhiệm lưu giữ, cùng tình trạng tiền thu hộ**. Ba lớp có liên quan nhưng không thay thế nhau. Chỉ khi liên kết được chúng bằng nhật ký quét, bằng chứng giao nhận và bảng kê COD, kết luận “đã giao”, “bị từ chối” hay “còn chờ” mới đủ tin cậy để vận hành bước tiếp theo.

## Tài liệu tham khảo

Các chuẩn dưới đây hỗ trợ thiết kế nhận diện và trao đổi dữ liệu; không tự quy định ba nhóm kết quả, chính sách mở kiện hay cách thu COD của từng dịch vụ. Cần chốt các chính sách vận hành đó trong bộ quy tắc nghiệp vụ đã được phê duyệt.

1. [GS1 — EPCIS (Electronic Product Code Information Services)](https://www.gs1.org/standards/epcis): Tra cứu mô hình sự kiện truy xuất, đối tượng/phạm vi số lượng, thời điểm và bối cảnh nghiệp vụ để thiết kế nhật ký bàn giao có thể đối chiếu.
2. [GS1 — Serial Shipping Container Code (SSCC)](https://www.gs1.org/standards/id-keys/sscc): Tra cứu nhận diện đơn vị logistics; dùng để phân biệt mã kiện/đơn vị vận chuyển với đơn hàng và kết quả nhận từng phần.
3. [UNECE — UN/EDIFACT](https://unece.org/trade/uncefact): Tra cứu danh mục thông điệp, đặc biệt RECADV (Receiving advice message), để tham khảo cấu trúc thông báo nhận hàng và chênh lệch số lượng; từ cổng chính thức tìm đúng phiên bản doanh nghiệp áp dụng. Thông báo nhận hàng ở đây không mặc nhiên thay thế bằng chứng khách nhận tại chặng cuối.
