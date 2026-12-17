# Quét nhầm mã vận đơn thay cho mã kiện trong đơn nhiều kiện

> **Trọng tâm bài học:** Phân biệt mã mở hồ sơ vận chuyển với mã xác nhận từng kiện vật lý trong một đơn nhiều kiện. **Nguyên tắc cốt lõi:** Chỉ tăng tiến độ và chuyển trạng thái khi đã xác định duy nhất đúng kiện, đúng phạm vi thao tác và đủ bằng chứng; quét được mã vận đơn không thay cho xác nhận các kiện bên trong.

## Mục tiêu học tập

- Phân biệt đơn hàng, vận đơn, kiện hàng và lần giao để xác định phạm vi tác động của một lượt quét.
- Thiết kế bảng quyết định chấp nhận hoặc từ chối mã theo loại đối tượng, phiên và trạng thái kiện.
- Tính số kiện duy nhất đã xác nhận, tách khỏi số lần đọc mã và số lượt chờ đồng bộ.
- Đặc tả phản hồi cho quét nhầm, quét lại, gửi lại khi mất kết nối và sự kiện đến sai thứ tự.
- Kiểm chứng kết quả giao một phần bằng phạm vi bằng chứng giao hàng và bảng kê COD được duyệt.
- Viết tiêu chí nghiệm thu bảo vệ trách nhiệm bàn giao theo từng kiện, kể cả khi cần hiệu chỉnh dữ liệu sai.

Ở một đơn có nhiều kiện, tiếng “bíp” chỉ cho biết thiết bị đã đọc được một mã. Nó chưa chứng minh rằng nhân viên đã xác nhận đúng kiện cần bàn giao. Nếu màn hình đang yêu cầu mã kiện nhưng nhân viên quét mã vận đơn, hệ thống có thể nhận ra một lô hàng gồm ba kiện mà vẫn không biết kiện nào đang nằm trước đầu đọc.

Bài học này tập trung vào cách phân tích và đặc tả quy tắc nghiệp vụ cho tình huống đó trong kho và giao nhận. Mục tiêu không phải thiết kế một loại máy quét, mà là bảo đảm mỗi thay đổi trạng thái đều gắn với đúng đối tượng vật lý, đúng thao tác và đủ bằng chứng.

## 1. Nhận diện đúng đối tượng trước khi đếm số lượt quét

Bốn khái niệm sau có thể liên quan nhưng không thay thế cho nhau:

| Đối tượng | Ý nghĩa trong nghiệp vụ | Một lần đọc mã có thể khẳng định điều gì? |
|---|---|---|
| Đơn hàng | Yêu cầu mua hoặc giao hàng của khách; có các dòng hàng và điều kiện thực hiện | Nhận ra yêu cầu cần phục vụ, chưa chứng minh một kiện đã được xử lý |
| Kiện hàng | Đơn vị vật lý được đóng gói, gắn nhãn và theo dõi qua các lần bàn giao | Nhận ra kiện cụ thể nếu mã định danh và nhãn đã được xác minh |
| Vận đơn | Hồ sơ vận chuyển liên kết thông tin gửi, nhận và tập hợp hàng thuộc phạm vi vận chuyển | Mở hoặc nhận diện hồ sơ vận chuyển; không mặc nhiên nhận diện từng kiện |
| Lần giao | Một lần thực hiện giao tại thời điểm và địa điểm cụ thể, có người thực hiện và kết quả | Xác định ngữ cảnh ghi nhận kết quả, không đồng nghĩa với toàn bộ vận đơn đã hoàn tất |

Quan hệ giữa những đối tượng này phải được xác nhận theo mô hình của doanh nghiệp. Có đơn chia thành nhiều vận đơn; có vận đơn chứa nhiều kiện; có doanh nghiệp quản lý mỗi kiện bằng một vận đơn riêng. Không lấy cách in nhãn ở một kho làm quy tắc chung cho toàn hệ thống.

Trong tình huống minh họa của bài này, **một đơn có một vận đơn và vận đơn có ba kiện**. Mỗi kiện có mã riêng, vận đơn cũng có mã riêng. Mã vận đơn được in trên cả ba nhãn để tra cứu, còn mã kiện trên mỗi nhãn là khác nhau. Đây là dữ liệu giả định phục vụ học tập, không phải quy ước bắt buộc cho mọi nhà vận chuyển.

### Không nhầm mã định danh với phạm vi tác động

Cùng một mã vận đơn có thể được dùng hợp lệ để mở hồ sơ, tìm tuyến hoặc tra cứu chứng từ. Nhưng màn hình “Xác nhận từng kiện vào xe” có phạm vi khác: mỗi lượt xác nhận phải chỉ ra một kiện.

Vì vậy, câu hỏi cần đặt ra không phải chỉ là “Mã này có tồn tại không?”, mà là:

> Mã này xác định đối tượng loại nào, trong phiên xử lý nào, và có đủ căn cứ để thực hiện thao tác đang yêu cầu không?

Một mã hợp lệ để tra cứu vẫn có thể không hợp lệ để xác nhận nhận kiện, xuất kiện hoặc giao kiện.

## 2. Tình huống: cùng một nhãn có hai mã dễ nhầm

Kho chuẩn bị bàn giao ba kiện của đơn `DH-520` cho nhân viên giao nhận. Các mã dưới đây là định danh minh họa, không biểu diễn một chuẩn mã vạch cụ thể.

| Thuộc tính | Dữ kiện giả định |
|---|---|
| Đơn hàng | `DH-520` |
| Vận đơn | `VD-520` |
| Các kiện đang có hiệu lực | `K-520-01`, `K-520-02`, `K-520-03` |
| Phiên bàn giao | `BG-072` |
| Người nhận bàn giao | Nhân viên giao nhận đã được phân công trong phiên |
| Phạm vi màn hình quét | Xác nhận từng kiện thuộc `BG-072` |
| Điều kiện chốt đủ phiên | Cả ba kiện đều có xác nhận hợp lệ; bàn giao thiếu phải đi qua quy trình ngoại lệ riêng |

Trên nhãn của `K-520-02`, nhân viên quét nhầm mã `VD-520`. Hệ thống tra được vận đơn và thấy ba kiện liên quan. Nếu tự đánh dấu cả ba đã lên xe thì sẽ tạo ra bằng chứng sai: ba kiện cùng đổi trạng thái từ một lượt quét không nhận diện kiện nào. Nếu tự chọn “kiện chưa quét đầu tiên” thì vẫn có thể xác nhận nhầm kiện đang ở khu vực khác.

Giả sử trước đó `K-520-01` đã được quét đúng. Kết quả nghiệp vụ cần giữ là:

| Sự kiện nhập liệu | Kết quả nhận diện | Số kiện được xác nhận thêm | Tổng kiện xác nhận trong phiên |
|---|---|---:|---:|
| Quét `K-520-01` | Đúng một kiện, thuộc phiên, đủ điều kiện | 1 | 1/3 |
| Quét `VD-520` | Nhận ra vận đơn, chưa nhận ra kiện vật lý | 0 | 1/3 |
| Quét lại đúng `K-520-02` | Đúng một kiện, thuộc phiên, đủ điều kiện | 1 | 2/3 |
| Quét lại `K-520-02` do chưa nghe phản hồi | Cùng kiện, cùng thao tác đã xác nhận | 0 | 2/3 |
| Quét `K-520-03` | Đúng một kiện còn lại | 1 | 3/3 |

Số lần đọc mã là năm, nhưng số kiện được xác nhận chỉ là ba. Màn hình cần thể hiện cả tiến độ xử lý và các lượt nhập liệu không thành xác nhận, thay vì dùng tổng số lượt quét làm số kiện.

## 3. Quy tắc cốt lõi: tra cứu được không có nghĩa là được chuyển trạng thái

### 3.1 Xác định loại mã bằng dữ liệu nghiệp vụ

Các tiền tố như `VD-` và `K-` giúp bài minh họa dễ đọc. Trong hệ thống thật, không nên xem độ dài, ký tự đầu hay hình thức mã vạch là bằng chứng duy nhất về loại đối tượng. Đầu đọc có thể chỉ trả về một chuỗi; chuỗi đó cần được đối chiếu với danh mục mã và quan hệ định danh đang có hiệu lực.

Luồng phân tích nên tách thành các câu hỏi:

1. Chuỗi vừa đọc có thể được chuẩn hóa theo quy tắc nào mà không làm mất ý nghĩa định danh? Không tự bỏ số 0 đầu hoặc cắt ký tự tùy ý.
2. Chuỗi khớp với mã của đối tượng nào: vận đơn, kiện, nhãn đã thay thế, hay không có kết quả?
3. Kết quả có duy nhất không? Một chuỗi trùng ở hai hệ thống nguồn hoặc dùng chung cho hai loại đối tượng phải được coi là chưa rõ nếu thiếu ngữ cảnh phân biệt.
4. Đối tượng có thuộc phiên bàn giao, kho, tuyến hoặc lần giao đang thao tác không?
5. Đối tượng có đủ điều kiện cho thao tác này không, hay đang chờ xử lý một ngoại lệ?

Chỉ sau các bước đó mới quyết định một kết quả nhập liệu có tạo được xác nhận nghiệp vụ hay không.

Luồng quyết định sau áp dụng cho thao tác **xác nhận từng kiện**, không phải chức năng tra cứu. Trạng thái chờ đồng bộ chưa đi tới bước xác nhận có hiệu lực trên máy chủ.

```mermaid
flowchart TD
    A["Nhận chuỗi và ngữ cảnh phiên"] --> B["Đối chiếu danh mục mã có hiệu lực"]
    B --> C{"Nhận diện duy nhất đối tượng và loại mã?"}
    C -->|Không| D["Chưa xác minh: không cộng kiện, lưu lý do"]
    C -->|Mã vận đơn| E["Chỉ tra cứu, hướng dẫn quét mã kiện"]
    C -->|Mã kiện| F{"Thuộc phiên và đủ điều kiện?"}
    F -->|Không| G["Từ chối hoặc đưa vào quy trình ngoại lệ"]
    F -->|Có| H{"Đã xác nhận trong cùng phạm vi?"}
    H -->|Có| I["Trả kết quả đã có, không cộng lại"]
    H -->|Chưa| J["Ghi một xác nhận có hiệu lực cho đúng kiện"]
    J --> K["Cập nhật tập kiện duy nhất và tiến độ"]
    D --> L["Giữ nhật ký và phản hồi bước tiếp theo"]
    E --> L
    G --> L
    I --> L
    K --> L
```

### 3.2 Không phân bổ ngầm từ vận đơn xuống kiện

Trong thao tác xác nhận từng kiện của bài này, mã vận đơn không đủ để tạo xác nhận kiện. Các cách sau đều không đáp ứng yêu cầu:

- Chuyển trạng thái tất cả kiện vì đã nhận ra vận đơn.
- Chọn ngẫu nhiên một kiện hoặc tự chọn kiện chưa quét đầu tiên.
- Tăng số lượng xác nhận lên một nhưng chưa gắn với mã kiện cụ thể.
- Cho quét mã vận đơn ba lần để thay cho ba mã kiện khác nhau.
- Chỉ dựa vào việc nhân viên đánh dấu một dòng trên màn hình để coi là đã đối chiếu kiện vật lý.

Danh sách kiện có thể hiện ra để hỗ trợ tìm đúng nhãn. Việc mở danh sách là tra cứu, không phải xác nhận. Khi người dùng chọn một dòng, hệ thống vẫn cần bằng chứng theo quy trình được duyệt: thông thường là quét đúng mã kiện; trường hợp nhãn hỏng đi theo quy trình ngoại lệ có đối chiếu và người chịu trách nhiệm.

### 3.3 Trường hợp mã vận đơn chỉ liên kết một kiện

Một mã vận đơn hiện liên kết đúng một kiện không làm mất đi sự khác nhau giữa hai loại mã. Nếu doanh nghiệp muốn chấp nhận mã vận đơn thay mã kiện trong trường hợp một kiện, BA phải ghi rõ đây là một quy tắc riêng, cùng điều kiện và phạm vi áp dụng. Không suy rộng quy tắc đó sang vận đơn nhiều kiện.

Cần làm rõ cả tình huống một vận đơn từng có ba kiện nhưng nay chỉ còn một kiện chưa xử lý. “Còn một kiện chưa quét” khác với “vận đơn có một kiện”. Không dùng điều kiện còn một kiện chưa quét để tự suy ra kiện đang có mặt, đặc biệt khi kiện bị giữ, chuyển phiên hoặc đã có kết quả đồng bộ từ thiết bị khác.

Trong tình huống `VD-520`, không áp dụng cơ chế thay thế: màn hình luôn yêu cầu mã kiện cho cả ba kiện.

## 4. Đặc tả hành vi tại điểm quét

Một phản hồi hữu ích phải giúp người vận hành biết **đã làm được gì, chưa làm được gì và cần làm gì tiếp theo**. Thông báo chung “Quét thành công” sau khi chỉ mở hồ sơ vận đơn là nguy hiểm vì nhân viên dễ hiểu là kiện đã được xác nhận.

### 4.1 Bảng quyết định

Bảng sau áp dụng cho màn hình xác nhận từng kiện trong `BG-072`, không áp dụng mặc định cho màn hình tra cứu vận đơn hay chức năng xử lý theo nhóm.

| Kết quả đối chiếu mã | Điều kiện bổ sung | Hành vi | Tác động nghiệp vụ |
|---|---|---|---|
| Một mã kiện hợp lệ | Thuộc phiên, đúng trạng thái, chưa xác nhận | Ghi nhận kiện, hiển thị mã kiện và tiến độ mới | Tăng số kiện duy nhất đã xác nhận lên một |
| Mã vận đơn nhiều kiện | Tra được `VD-520` | Cảnh báo quét nhầm loại mã, hướng dẫn tìm mã kiện | Không đổi trạng thái, không tăng số lượng |
| Mã kiện đã xác nhận | Cùng phiên và cùng thao tác | Báo đã ghi nhận, giữ thông tin lần xác nhận trước | Không tăng lần nữa |
| Mã kiện hợp lệ | Không thuộc phiên | Báo ngoài phạm vi, cho tra cứu theo quyền | Không tự chuyển kiện vào phiên |
| Mã kiện đang bị giữ | Thuộc phiên nhưng chưa đủ điều kiện bàn giao | Hiển thị lý do và bước xử lý ngoại lệ | Không xác nhận bàn giao |
| Không có kết quả | Không xác định được đối tượng | Yêu cầu kiểm tra nhãn hoặc đưa vào luồng ngoại lệ | Không tạo kiện mới chỉ từ lượt quét |
| Nhiều kết quả hoặc loại mã không rõ | Thiếu ngữ cảnh để xác định duy nhất | Dừng xác nhận, yêu cầu đối chiếu | Không tự chọn một kết quả |
| Mã nhãn cũ | Có lịch sử thay nhãn | Làm theo quy tắc nhãn cũ được phê duyệt; nêu rõ kết quả đối chiếu | Không tự mặc định nhãn cũ còn hợp lệ |

Ví dụ thông báo khi quét nhầm:

> Đây là mã vận đơn VD-520, gồm 3 kiện. Chưa xác nhận thêm kiện nào. Hãy quét mã kiện trên nhãn. Đã xác nhận: 1/3.

Ví dụ thông báo khi quét trùng:

> Kiện K-520-02 đã được xác nhận trong BG-072. Không cộng thêm. Đã xác nhận: 2/3.

Âm thanh, màu hoặc rung có thể hỗ trợ phân biệt kết quả, nhưng thông tin cốt lõi vẫn phải đọc được trên màn hình. Trong kho ồn hoặc với đầu đọc phát tiếng bíp ngay khi đọc chuỗi, âm báo của thiết bị không nên được coi là xác nhận nghiệp vụ của ứng dụng.

### 4.2 Trạng thái của lượt quét và trạng thái của kiện

Nên tách hai lớp trạng thái:

- **Lượt quét:** đã nhận chuỗi; không rõ mã; sai loại mã; chờ đồng bộ; bị từ chối; được chấp nhận; hoặc là bản gửi lại của một lượt đã xử lý.
- **Kiện:** đang ở kho; chờ bàn giao; đã bàn giao; đang giao; giao thành công; hoặc một trạng thái nghiệp vụ khác theo mô hình của doanh nghiệp.

Một lượt quét “sai loại mã” không phải là kiện “giao thất bại”. Tương tự, “đã đọc mã” không có nghĩa kiện “đã bàn giao”. Phân biệt hai lớp này giúp báo cáo không biến lỗi nhập liệu thành lỗi giao nhận và giúp kho không đóng phiên dựa trên dữ liệu chưa được chấp nhận.

### 4.3 Quét vận đơn để tra cứu vẫn được phép

Không cần cấm mã vận đơn ở mọi nơi. Có thể bố trí chức năng “Tra cứu vận đơn” riêng, hoặc cho phép mở hồ sơ từ thông báo sai loại mã. Điểm bắt buộc là ranh giới tác động phải rõ:

- Tra cứu không tạo bằng chứng nhận kiện.
- Trở lại màn hình bàn giao vẫn thấy đúng số kiện còn thiếu.
- Việc chuyển màn hình không tự sinh sự kiện bàn giao hay giao thành công.

Nếu doanh nghiệp có một quy trình quét theo túi, lồng hoặc đơn vị gom hàng đã niêm phong, phải đặc tả riêng điều kiện chốt danh sách thành viên và bằng chứng bàn giao đơn vị gom. Không dùng nhầm mã vận đơn như một cách thay thế ngầm cho quy trình đó.

## 5. Chịu trách nhiệm theo kiện, tổng hợp theo vận đơn

Lỗi quét nhầm đáng chú ý vì nó có thể làm đứt chuỗi trách nhiệm. Nhật ký nói đã bàn giao ba kiện, nhưng người nhận thực tế chỉ cầm hai kiện. Khi kiện còn lại không tìm thấy, không thể xác định bằng một con số tổng rằng ai đã thực sự nhận kiện nào.

### 5.1 Phiên bàn giao cần hai tập hợp rõ ràng

Với `BG-072`, cần biết:

- **Tập kiện dự kiến:** ba mã kiện được đưa vào phiên theo danh sách đang có hiệu lực.
- **Tập kiện được xác nhận hợp lệ:** các mã kiện duy nhất đã qua kiểm tra trong phiên.

Số lượng còn thiếu là số phần tử trong tập dự kiến chưa có xác nhận hợp lệ. Không lấy “3 kiện dự kiến trừ 3 lượt đọc mã” để kết luận đã đủ.

Nếu chỉ có hai kiện được xác nhận, mặc định chưa được chốt như bàn giao đủ. Nếu được phép bàn giao thiếu, cần tách rõ kết quả: hai kiện đã bàn giao, một kiện chưa bàn giao, lý do thiếu, người phê duyệt nếu quy trình yêu cầu, và trách nhiệm đối với kiện còn lại. Không tự xóa kiện thiếu khỏi danh sách dự kiến để làm đẹp tỷ lệ hoàn thành.

### 5.2 Trạng thái tổng hợp không được che mất trạng thái từng kiện

Một cách diễn giải trong mô hình minh họa:

| Trạng thái các kiện | Trạng thái tổng hợp có thể hiển thị | Điều không được suy ra |
|---|---|---|
| 0/3 kiện bàn giao | Chưa bàn giao | Chưa có trách nhiệm của người nhận với cả ba kiện |
| 2/3 kiện bàn giao | Bàn giao một phần | Không phải toàn bộ vận đơn đã rời kho |
| 3/3 kiện bàn giao hợp lệ | Bàn giao đủ | Không có nghĩa đã giao thành công cho khách |
| 2 kiện giao thành công, 1 kiện còn chờ giao | Giao một phần | Không đóng đơn và vận đơn như đã giao đủ |

Tên trạng thái cuối cùng tùy doanh nghiệp, nhưng logic tổng hợp phải thống nhất với các kiện có hiệu lực. Khi có tách kiện, thay nhãn hoặc chuyển kiện sang vận đơn khác, cần giữ lịch sử quan hệ để giải thích số lượng tại thời điểm bàn giao; không đối chiếu quá khứ bằng danh sách hiện tại mà không xét thay đổi.

## 6. Từ quét kiện đến bằng chứng giao hàng và COD

Quét đúng mã kiện là cần thiết để biết đối tượng nào được xử lý, nhưng chưa đủ để chứng minh mọi kết quả vận hành. Xác nhận xuất kho còn cần ngữ cảnh bàn giao; xác nhận giao thành công cần bằng chứng giao hàng theo quy định của doanh nghiệp; ghi nhận tiền cần đối chiếu nghĩa vụ và số thực thu.

### 6.1 Giao một phần phải chỉ rõ những kiện nào

Tiếp tục tình huống `DH-520`. Giả định cả ba kiện đã được bàn giao hợp lệ, nhưng trong lần giao `LG-520-01`, khách chỉ nhận `K-520-01` và `K-520-02`. `K-520-03` chưa giao trong lần này.

Bằng chứng giao hàng phải liên kết được với lần giao và đúng hai kiện đã nhận. Một chữ ký hoặc ảnh chung có thể bao quát nhiều kiện nếu quy trình cho phép, nhưng bản ghi phải chỉ ra danh sách các kiện được bằng chứng đó hỗ trợ. Không gắn bằng chứng với vận đơn rồi mặc định tất cả kiện đều đã giao.

Bản ghi cần phân biệt tối thiểu:

- Kết quả của `K-520-01` và `K-520-02`: giao thành công trong `LG-520-01`.
- Kết quả của `K-520-03`: chưa giao trong lần này, kèm lý do thực tế theo danh mục được dùng tại doanh nghiệp.
- Kết quả tổng hợp: giao một phần, chưa hoàn tất toàn bộ vận đơn.
- Bằng chứng giao hàng: có phạm vi áp dụng rõ ràng cho hai kiện được nhận và người ghi nhận chịu trách nhiệm.

Nếu nhân viên lúc giao lại quét `VD-520`, lượt quét đó không được dùng để điền đồng loạt kết quả “giao thành công” cho ba kiện.

### 6.2 Tiền thu hộ không được chia đều theo số kiện một cách ngầm định

Trong ví dụ này, giả định doanh nghiệp đã duyệt giao một phần và có bảng phân bổ COD phục vụ từng phần được nhận:

| Kiện | COD được quy định cho phần hàng trong kiện |
|---|---:|
| `K-520-01` | 300.000 đồng |
| `K-520-02` | 400.000 đồng |
| `K-520-03` | 200.000 đồng |
| **Tổng** | **900.000 đồng** |

Theo đúng giả định trên, khi khách nhận hai kiện đầu, nghĩa vụ thu tương ứng là **700.000 đồng**. Đây không phải công thức “hai trong ba kiện thì thu hai phần ba tổng tiền”. Hai phần ba của 900.000 đồng chỉ là 600.000 đồng, không khớp phân bổ đã duyệt.

Bảng kê COD của lần giao phải thể hiện các kiện hoặc phần nghĩa vụ liên quan, số phải thu, số thực thu và chênh lệch. Nếu thực thu 650.000 đồng, chênh lệch là thiếu 50.000 đồng so với 700.000 đồng. Không được sửa kết quả quét hoặc tự đổi danh sách kiện đã giao để ép số tiền khớp. Theo quy trình của doanh nghiệp, tình trạng giao hàng có thể được giữ là đã giao hai kiện kèm ngoại lệ COD, hoặc chờ bước xác minh trước khi chốt; BA phải ghi rõ cách xử lý được duyệt.

Nếu doanh nghiệp chỉ thu COD ở cấp vận đơn và chưa có quy tắc giao một phần, không tự tạo phân bổ như bảng trên trong hệ thống thật. Cần làm rõ việc có được giao một phần không, cách tính tiền và ai phê duyệt trước khi cho hoàn tất trường hợp đó.

## 7. Mất kết nối, gửi lại và cập nhật sai thứ tự

Thiết bị di động trong kho hoặc trên tuyến có thể mất mạng. Yêu cầu nghiệp vụ vẫn phải bảo vệ nguyên tắc một xác nhận gắn với đúng kiện và đúng ngữ cảnh, thay vì chỉ tránh lỗi hiển thị.

### 7.1 Không biến trạng thái chờ thành đã được xác nhận

Khi làm việc ngoại tuyến, có thể lưu lượt quét trên thiết bị theo chính sách của doanh nghiệp, nhưng cần nói rõ phạm vi tin cậy:

- Mã kiện đã được đối chiếu với danh sách phiên được tải về có thể được đánh dấu “đã ghi trên thiết bị, chờ đồng bộ”.
- Mã vận đơn vẫn không trở thành mã kiện chỉ vì thiết bị không có mạng.
- Mã không đối chiếu được không được tự coi là kiện mới hoặc kiện hợp lệ.
- Trước khi chốt trách nhiệm bàn giao, phải tuân theo quy trình ngoại tuyến được duyệt. Nếu có phiếu bàn giao giấy làm căn cứ tạm thời, cần liên kết và đối chiếu lại, không tự xem số lượt quét chờ gửi là xác nhận đã được máy chủ chấp nhận.

Màn hình nên tách “2 kiện đã được chấp nhận” với “1 kiện đang chờ đồng bộ”. Gộp thành “3/3 hoàn tất” mà không nêu điều kiện sẽ gây nhầm lẫn khi dữ liệu tới máy chủ bị từ chối.

### 7.2 Phân biệt hai loại lặp

| Tình huống | Cách nhận biết về nghiệp vụ | Kết quả cần có |
|---|---|---|
| Cùng một lượt ghi được gửi lại do mất phản hồi | Cùng mã sự kiện/lượt ghi đã có kết quả | Trả lại kết quả cũ, không tạo thêm xác nhận |
| Nhân viên thực sự quét lại cùng kiện | Hai lượt quét khác nhau, cùng kiện và cùng thao tác trong phiên | Lưu dấu vết lần nhập lại, nhưng không tăng số kiện duy nhất |
| Một kiện đi qua hai bước khác nhau | Khác thao tác hoặc khác phiên hợp lệ | Có thể là hai sự kiện nghiệp vụ hợp lệ, không xóa vì trùng mã kiện |

Một kiện có thể được quét ở nhập kho, xuất kho và giao hàng. Không thiết kế quy tắc “một mã chỉ được quét một lần toàn hệ thống”. Phạm vi kiểm tra lặp phải phù hợp với thao tác, phiên, lần giao và chu kỳ xử lý được phép.

### 7.3 Dữ liệu đến muộn không được kéo lùi trạng thái một cách máy móc

Ví dụ: thiết bị kho gửi muộn xác nhận bàn giao sau khi hệ thống đã nhận bằng chứng giao thành công của `K-520-01`. Không được áp dụng nguyên tắc “bản ghi đến sau ghi đè trạng thái” để chuyển kiện từ đã giao về đã bàn giao.

Cần giữ riêng thời điểm xảy ra theo thiết bị và thời điểm hệ thống nhận được, đồng thời đối chiếu chuỗi bàn giao, nguồn ghi nhận và các điều kiện chuyển trạng thái. Khi bằng chứng mâu thuẫn hoặc thời gian thiết bị không đáng tin, chuyển sang đối soát thay vì âm thầm chọn một phía. Việc lưu sự kiện đến muộn vào lịch sử không đồng nghĩa phải áp dụng nó như trạng thái hiện tại.

Đối với lượt quét nhầm `VD-520`, kết quả vẫn là không đủ căn cứ xác nhận kiện, dù nó được gửi trước hay sau các lượt quét đúng. Thứ tự nhận không thể bổ sung thông tin định danh còn thiếu.

## 8. Nhật ký và xử lý khi đã xác nhận nhầm

### 8.1 Lưu đủ dấu vết để giải thích con số trên màn hình

Nhật ký quét nên cho phép trả lời: ai nhập, thiết bị nào, tại đâu, trong phiên nào, mã gì, hệ thống hiểu là đối tượng nào và vì sao chấp nhận hoặc từ chối. Các nhóm dữ liệu sau là yêu cầu đối soát, không phải một thiết kế cơ sở dữ liệu bắt buộc:

| Nhóm | Dữ liệu cần xem xét |
|---|---|
| Dấu vết nhập liệu | Mã lượt ghi, chuỗi mã nhận được, nguồn nhập là đầu đọc hay thao tác khác |
| Ngữ cảnh vận hành | Kho/điểm giao, thao tác, phiên bàn giao hoặc lần giao, người và thiết bị ghi nhận |
| Thời gian | Thời điểm xảy ra, thời điểm tiếp nhận, tình trạng ngoại tuyến nếu có |
| Kết quả nhận diện | Loại mã, định danh đối tượng tìm được, quan hệ với vận đơn và phiên |
| Quyết định | Chấp nhận, sai loại mã, trùng, ngoài phạm vi, chờ xử lý; lý do tương ứng |
| Tác động | Kiện nào thực sự đổi trạng thái, trạng thái trước/sau, có hay không cộng tiến độ |
| Liên kết bằng chứng | Chứng từ bàn giao, bằng chứng giao hàng, bảng kê COD hoặc hồ sơ ngoại lệ liên quan |

Không cần sao chép toàn bộ địa chỉ, hình ảnh hay thông tin người nhận vào mỗi dòng nhật ký quét. Chỉ lưu hoặc liên kết dữ liệu cần thiết, kiểm soát quyền xem và thời hạn lưu theo chính sách doanh nghiệp.

### 8.2 Nếu hệ thống cũ đã đổi trạng thái cả vận đơn

Không sửa bằng cách xóa sạch các sự kiện và cho quét lại từ đầu, vì sẽ mất dấu nguyên nhân và ảnh hưởng đến trách nhiệm bàn giao. Quy trình khắc phục cần phân biệt:

1. **Khoanh vùng bản ghi sai:** lượt quét mã vận đơn nào đã tạo xác nhận cho những kiện nào, ở phiên và thời điểm nào.
2. **Kiểm tra thực tế:** kiểm đếm và đối chiếu nhãn tại nơi liên quan, xác minh người nhận bàn giao và chứng từ; không suy ra kiện thiếu chỉ từ việc chưa có lượt quét.
3. **Đánh giá tác động:** có phát sinh giao hàng, thông báo cho khách, chốt bảng kê COD hoặc bước tiếp theo nào dựa vào trạng thái sai không.
4. **Hiệu chỉnh có kiểm soát:** người có thẩm quyền ghi nhận lý do, bằng chứng và bản ghi điều chỉnh; giữ được liên hệ với quyết định ban đầu.
5. **Đối soát lại:** số kiện đã xác nhận, trách nhiệm giữ kiện, kết quả giao và tiền thu phải phản ánh thực tế sau điều chỉnh.

Nếu một kiện đã có bằng chứng giao thực tế ở bước sau, không đơn giản trả nó về “ở kho” chỉ để đảo toàn bộ vận đơn. Phải xử lý theo từng kiện và bằng chứng hiện có. Phần bị ảnh hưởng đến COD cũng cần điều chỉnh hoặc đối soát bằng nghiệp vụ tiền, không sửa lịch sử quét để che chênh lệch.

## 9. Yêu cầu và tiêu chí nghiệm thu bám sát vận hành

Một yêu cầu quá rộng như “Hệ thống phải kiểm tra mã vạch” không giúp kho, đội giao nhận và nhóm triển khai thống nhất kết quả. Có thể đặc tả yêu cầu của tình huống này như sau:

> Trong thao tác xác nhận từng kiện, mỗi xác nhận được chấp nhận phải gắn với đúng một kiện thuộc phạm vi phiên và đủ điều kiện xử lý. Mã vận đơn chỉ dùng tra cứu không được tạo xác nhận kiện, tăng số lượng hoặc chuyển trạng thái các kiện liên quan. Kết quả tổng hợp phải dựa trên các kiện duy nhất đã có xác nhận hợp lệ, không dựa trên số lượt đọc mã.

Các tiêu chí dưới đây dùng đúng dữ kiện giả định của bài. Phần COD chỉ áp dụng với quy tắc giao một phần và phân bổ đã nêu, không mặc định áp dụng cho mọi hợp đồng.

| Mã | Điều kiện và thao tác | Kết quả cần nghiệm thu |
|---|---|---|
| AC-01 | Trong `BG-072`, chưa kiện nào được xác nhận; quét `VD-520` | Hiển thị sai loại mã; 0/3; không kiện nào đổi trạng thái; lưu lý do từ chối |
| AC-02 | Đã có `K-520-01`; quét `VD-520` | Vẫn 1/3; không tự chọn `K-520-02`; hướng dẫn quét mã kiện |
| AC-03 | Sau AC-02, quét `K-520-02` hợp lệ | Đạt 2/3; chỉ `K-520-02` được xác nhận thêm; mã vận đơn quét trước không được tính bù |
| AC-04 | Quét lại `K-520-02` trong cùng thao tác và phiên | Vẫn 2/3; nêu rõ đã xác nhận; không phát sinh lần bàn giao thứ hai |
| AC-05 | Quét `VD-520` thêm nhiều lần | Số kiện không tăng theo lượt quét; không cho chốt đủ ba kiện |
| AC-06 | Quét mã kiện có thật nhưng ngoài `BG-072` | Không xác nhận trong phiên và không tự đưa vào danh sách dự kiến |
| AC-07 | Chỉ có hai kiện hợp lệ; người dùng yêu cầu chốt đủ | Không chốt như bàn giao đủ; nếu dùng luồng bàn giao thiếu thì giữ rõ kiện thiếu và trách nhiệm |
| AC-08 | Ngoại tuyến, quét `VD-520` trong màn hình từng kiện | Không tạo xác nhận kiện; nếu chưa phân loại được thì hiển thị chưa xác minh, không báo hoàn tất |
| AC-09 | Gửi lại cùng một lượt xác nhận `K-520-02` sau khi mất phản hồi | Nhận lại kết quả đã có; số kiện không tăng lần hai |
| AC-10 | Hai thiết bị cùng xác nhận một kiện trong cùng phạm vi không cho phép lặp | Chỉ có một xác nhận nghiệp vụ có hiệu lực; thiết bị còn lại nhận phản hồi phù hợp, không làm tổng vượt dự kiến |
| AC-11 | Sự kiện bàn giao đến muộn sau kết quả giao có bằng chứng | Lưu và đối chiếu sự kiện; không tự kéo trạng thái hiện tại về bước trước |
| AC-12 | `LG-520-01` giao hai kiện đầu; quét `VD-520` để nhập kết quả | Không áp kết quả giao thành công cho cả ba kiện; bằng chứng chỉ gắn với kiện được xác nhận thực tế |
| AC-13 | Hai kiện đầu được nhận, thực thu 700.000 đồng theo phân bổ | Kết quả giao một phần; phải thu 700.000 đồng; COD khớp; kiện thứ ba chưa giao và chưa thu phần 200.000 đồng |
| AC-14 | Cùng trường hợp AC-13 nhưng thực thu 650.000 đồng | Ghi nhận thiếu 50.000 đồng; tạo xử lý ngoại lệ theo quy định; không đổi số kiện để làm tiền khớp |
| AC-15 | Chuỗi mã khớp nhiều đối tượng hoặc thiếu quan hệ kiện | Không tự chọn; không tăng tiến độ; có hướng dẫn đối chiếu và dấu vết nguyên nhân |

Nghiệm thu không chỉ nhìn màn hình quét. Cần kiểm tra cả nhật ký, tập kiện xác nhận của phiên, trạng thái từng kiện, trạng thái tổng hợp và chứng từ phát sinh. Một thông báo đúng nhưng hệ thống vẫn âm thầm cộng số lượng hoặc phát sinh bằng chứng sai chưa đáp ứng yêu cầu.

## 10. Sản phẩm mẫu: đặc tả đầu-cuối cho DH-520

Sản phẩm dưới đây kết nối các quy tắc ở trên thành một bộ kết quả có thể dùng để đối chiếu khi nghiệm thu. Dữ kiện vẫn là `DH-520`, `VD-520`, ba kiện `K-520-01` đến `K-520-03`, phiên `BG-072` và lần giao `LG-520-01`. Giả định danh sách ba kiện không đổi, không kiện nào bị giữ, giao một phần đã được duyệt và COD phân bổ lần lượt 300.000, 400.000, 200.000 đồng. Đầu phiên chưa có xác nhận nào. Nhân viên giao nhận `GN-520` nhận bàn giao từ kho; khi tới khách, khách đề nghị chỉ nhận hai kiện đầu, kiện thứ ba tiếp tục do `GN-520` giữ chờ lần giao sau.

### 10.1 Nhật ký kỳ vọng từ nhận kiện đến đối soát

| Bước | Dữ kiện hoặc bằng chứng đầu vào | Quyết định và sản phẩm đầu ra |
|---|---|---|
| B1 | Sự kiện `EV-01`: quét `K-520-01` trong `BG-072` | Chấp nhận; tập kiện xác nhận là `{K-520-01}`; tiến độ 1/3 |
| B2 | Sự kiện `EV-02`: quét `VD-520` | Lưu kết quả sai loại mã; không kiện nào đổi trạng thái; tiến độ vẫn 1/3 |
| B3 | Sự kiện `EV-03`: quét `K-520-02` hợp lệ | Chấp nhận thêm đúng `K-520-02`; tiến độ 2/3 |
| B4 | Sự kiện mới `EV-04`: nhân viên quét lại `K-520-02` | Lưu lượt nhập trùng và liên kết lần xác nhận trước; không tạo lần bàn giao thứ hai; vẫn 2/3 |
| B5 | Sự kiện `EV-05`: quét `K-520-03` hợp lệ | Tập kiện xác nhận đủ ba mã; tiến độ 3/3 |
| B6 | Đối chiếu ba kiện và chốt chứng từ bàn giao của `BG-072` theo quy trình | Kho bàn giao ba kiện cho `GN-520`, chứng từ liên kết đủ ba mã và căn cứ bàn giao; tổng hợp “bàn giao đủ”, chưa phải “giao thành công” |
| G1 | `LG-520-01`: khách nhận hai kiện đầu; hồ sơ bằng chứng `POD-520-01` hỗ trợ đúng hai kiện này | `K-520-01`, `K-520-02` giao thành công; `K-520-03` chưa giao vì khách đề nghị nhận một phần, `GN-520` tiếp tục giữ và ghi nhận kết quả; tổng hợp giao một phần |
| G2 | Bảng kê `COD-520-01`: nghĩa vụ của hai kiện đã nhận là 700.000 đồng; thực thu 650.000 đồng | Chênh lệch tính bằng thực thu trừ phải thu là −50.000 đồng; ghi ngoại lệ thiếu 50.000 đồng, chưa đối soát khớp |
| M1 | Sau G2, thiết bị gửi lại nguyên sự kiện `EV-01` do trước đó chưa nhận phản hồi | Trả kết quả xử lý B1, không thêm xác nhận, không kéo `K-520-01` từ đã giao về đã bàn giao |

Ở G1, bằng chứng được kiểm tra theo chính sách của doanh nghiệp, không chỉ dựa vào việc đã quét đúng hai mã. Với G2, bộ đặc tả minh họa **chọn chính sách giữ kết quả giao hai kiện có bằng chứng, đồng thời mở ngoại lệ COD**; không đóng đối soát tiền là khớp. Đây là lựa chọn cần được doanh nghiệp duyệt, không phải quy tắc bắt buộc cho mọi nhà vận chuyển.

### 10.2 Bộ quy tắc và tiêu chí nghiệm thu

| Quy tắc | Given – When – Then rút gọn | Bằng chứng kiểm tra |
|---|---|---|
| R1 — Đúng cấp định danh | **Given** B1 đã được chấp nhận; **When** quét `VD-520`; **Then** giữ 1/3, thông báo sai loại mã và không tự chọn kiện còn thiếu | Nhật ký `EV-02`, tập kiện phiên và trạng thái trước/sau không có thay đổi |
| R2 — Lặp không nhân trách nhiệm | **Given** B3 đã được chấp nhận; **When** nhận `EV-04` hoặc gửi lại `EV-03`; **Then** vẫn chỉ một xác nhận có hiệu lực cho kiện thứ hai trong thao tác này | Hai lượt nhập mới có thể khác nhau, nhưng tập xác nhận chỉ có một phần tử `K-520-02` |
| R3 — Chốt theo tập kiện | **Given** mới tới B4; **When** yêu cầu chốt đủ; **Then** bị chặn vì thiếu `K-520-03`. Sau B5, chỉ được chốt khi hoàn tất chứng từ theo quy trình | Danh sách dự kiến, danh sách xác nhận và chứng từ bàn giao khớp ba mã |
| R4 — Bằng chứng có phạm vi | **Given** khách chỉ nhận hai kiện đầu; **When** hoàn tất G1; **Then** `POD-520-01` chỉ hỗ trợ hai kiện này và vận đơn vẫn giao một phần | Danh sách kiện trên bằng chứng và kết quả lần giao, không lấy quan hệ vận đơn để mở rộng sang kiện thứ ba |
| R5 — Tách hàng và tiền | **Given** phân bổ COD đã duyệt; **When** ghi nhận G2; **Then** phải thu 700.000 đồng, thực thu 650.000 đồng và thiếu 50.000 đồng, không sửa danh sách giao | Bảng kê `COD-520-01` và hồ sơ xử lý thiếu tiền liên kết với `LG-520-01` |
| R6 — Sự kiện cũ không ghi đè hiện tại | **Given** G1 đã có bằng chứng hợp lệ; **When** nhận M1; **Then** trả kết quả cũ và giữ trạng thái hiện hành đã giao | Kết quả xử lý lại tham chiếu `EV-01`; không sinh chuyển trạng thái lùi |

Đầu ra cuối của kịch bản là: bàn giao đủ ba kiện cho `GN-520` ở `BG-072`; giao thành công hai kiện có bằng chứng tại `LG-520-01`; kiện thứ ba chưa giao và tiếp tục do `GN-520` giữ theo chứng từ; COD thiếu 50.000 đồng đang xử lý. Phần 200.000 đồng của kiện thứ ba chưa thuộc nghĩa vụ thu của lần giao này, không gộp vào khoản thiếu 50.000 đồng.

### 10.3 Vì sao chọn thiết kế này và nhánh ngoại lệ

1. **Tập kiện thay cho bộ đếm lượt đọc:** B2 và B4 đều có nhật ký nhưng không tăng tiến độ. Kho truy ngược được mã nào đã nhận thay vì chỉ thấy một số tổng.
2. **Tách sự kiện, xác nhận có hiệu lực và trạng thái hiện hành:** phân biệt người quét lại với thiết bị gửi lại, giữ lịch sử nhưng không nhân đôi trách nhiệm hoặc đảo trạng thái khi M1 đến muộn.
3. **Gắn bằng chứng và tiền vào đúng phạm vi:** G1 xác định hai kiện thực nhận; G2 dùng phân bổ đã duyệt. Một quét mã vận đơn không thể thay thế bằng chứng hoặc tự phân bổ COD.
4. **Giữ nguyên danh sách dự kiến tại thời điểm chốt:** không loại kiện chưa quét khỏi phiên để tạo tỷ lệ đủ giả; lịch sử giải thích được nghĩa vụ của từng bên.

**Nhánh ngoại lệ độc lập với kịch bản đã hoàn tất ở trên:** nếu `K-520-03` có nhãn không đọc được tại B5, giữ tiến độ xác nhận có hiệu lực ở 2/3. Không suy ra kiện đó từ mã vận đơn dù chỉ còn một mã chưa quét. Tách kiện để đối chiếu nhãn và chứng từ theo quy trình nhãn hỏng được duyệt; chỉ người có thẩm quyền mới ghi xác nhận thay thế kèm bằng chứng. Nếu chưa giải quyết, chỉ bàn giao thiếu khi quy trình cho phép, giữ rõ hai kiện bàn giao và trách nhiệm của kiện còn lại; không tiếp tục coi B6 “bàn giao đủ” đã xảy ra.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Quét `VD-520` rồi đánh dấu cả ba kiện đã lên xe | Nhầm mã hồ sơ với mã vật lý; chứng từ ghi nhận trách nhiệm cho cả kiện chưa có mặt | Sai: một mã vận đơn xác nhận ba kiện → Đúng: thông báo sai loại mã, giữ nguyên tiến độ và quét riêng từng mã kiện |
| Còn một kiện chưa quét nên tự gán lượt quét vận đơn cho kiện đó | Nhầm “còn một kiện” với “vận đơn có một kiện”; kiện còn lại có thể nằm ở khu vực khác | Không suy diễn theo số dư; yêu cầu đúng mã kiện hoặc quy trình đối chiếu nhãn hỏng có bằng chứng |
| Đếm số tiếng bíp, kể cả lượt quét lại, để chốt phiên | Đồng nhất đọc mã với xác nhận; hai kiện có thể bị báo thành đủ ba | Đếm tập mã kiện có xác nhận hợp lệ trong đúng phiên và thao tác; hiển thị riêng lượt từ chối và trùng |
| Cấm một mã kiện được xuất hiện lần thứ hai trên toàn hệ thống | Phạm vi kiểm tra trùng quá rộng; chặn cả bước giao sau bước xuất kho hợp lệ | Kiểm tra theo kiện, thao tác, phiên hoặc lần giao và chu kỳ xử lý được duyệt; khác bước hợp lệ vẫn được lưu |
| Ngoại tuyến hiện 3/3 hoàn tất vì đã lưu ba lượt trên thiết bị | Gộp chờ đồng bộ vào đã chấp nhận; kho chốt trách nhiệm khi máy chủ còn có thể từ chối | Hiển thị riêng số đã chấp nhận và chờ đồng bộ; chốt theo quy trình ngoại tuyến được duyệt, không theo bộ đếm tạm |
| Dùng bản ghi tới sau để ghi đè trạng thái hiện tại | Không phân biệt thời điểm xảy ra với thời điểm tiếp nhận; kiện đã giao bị kéo về đã bàn giao | Lưu hai thời điểm, kiểm tra chuỗi bằng chứng; dữ liệu mâu thuẫn chuyển đối soát, bản gửi lại trả kết quả cũ |
| Gắn một bằng chứng cho vận đơn rồi báo mọi kiện đã giao | Thiếu phạm vi kiện trên bằng chứng; không phân biệt giao một phần với giao đủ | Liên kết bằng chứng với lần giao và danh sách kiện được hỗ trợ; tổng hợp từ kết quả từng kiện |
| Thu hai phần ba tổng COD hoặc sửa số kiện để khớp tiền | Nhầm tỷ lệ kiện với nghĩa vụ tiền; che thiếu thu và làm sai lịch sử giao | Với hai kiện đầu, dùng 300.000 + 400.000 = 700.000 đồng; thực thu 650.000 đồng phải ghi thiếu 50.000 đồng, xử lý ngoại lệ tiền riêng |

## Bài thực hành

Mỗi bài dưới đây là một tình huống giả định **độc lập**, không nối số lượng, trạng thái hoặc tiền giữa các bài. Dùng chính sách xác nhận từng kiện như phần lý thuyết; mã vận đơn không thay mã kiện.

### Bài 1 — Phân loại và tính tiến độ

Phiên `BG-081` dự kiến nhận hai kiện `K-641-01`, `K-641-02` thuộc `VD-641`; ban đầu chưa có xác nhận. Trong danh mục dùng cho bài này, từng chuỗi chỉ khớp đúng đối tượng đã nêu. Thực hiện theo thứ tự: quét `VD-641`; quét `K-641-02` hợp lệ; quét lại `K-641-02` bằng một lượt nhập mới; quét `K-999-01` có thật nhưng không thuộc phiên. Không có quét nào khác.

**Đầu ra:** lập bảng bốn dòng gồm loại đối tượng, chấp nhận hoặc từ chối/trùng, tác động số kiện và tiến độ sau mỗi lượt. Nêu mã kiện còn thiếu và viết thông báo cụ thể cho lượt đầu.

### Bài 2 — Phát hiện chỗ nào đang đếm sai

Dùng lại `BG-072` với ba kiện của `VD-520`. Quy tắc phiên giống phần trên. Chuỗi thao tác độc lập sau xảy ra khi kho đang chuẩn bị bàn giao, chưa có kiện nào được xác nhận trước thao tác đầu tiên:

1. Quét đúng `K-520-01`, được chấp nhận.
2. Quét `VD-520`, ứng dụng mở được hồ sơ vận đơn.
3. Quét lại `VD-520` vì nhân viên chưa thấy số lượng tăng.
4. Quét đúng `K-520-02`, được chấp nhận.
5. Thiết bị gửi lại đúng lượt ghi ở bước 4 do mất phản hồi.
6. Người vận hành đề nghị chốt bàn giao vì đã nghe nhiều tiếng bíp và thấy ba kiện trên danh sách.

Hãy trả lời:

- Đã có bao nhiêu kiện được xác nhận hợp lệ? Còn thiếu kiện nào?
- Hai lượt quét mã vận đơn cần hiển thị và ghi nhận ra sao?
- Bước gửi lại có tạo một xác nhận mới không?
- Có được chốt như bàn giao đủ không? Nếu doanh nghiệp cho bàn giao thiếu, cần ghi rõ điều gì?
- Viết một câu phản hồi để nhân viên biết bước tiếp theo, không chỉ báo lỗi.

### Bài 3 — Đồng bộ lại trên danh sách cũ

Phiên `BG-083` có hai kiện `K-730-01`, `K-730-02` thuộc `VD-730`. Máy chủ đã chấp nhận lượt `OF-01` xác nhận `K-730-01`, nhưng thiết bị chưa nhận phản hồi. Quy trình cho bàn giao thiếu đã được duyệt: kiện thứ nhất sau đó được bàn giao và giao thành công có bằng chứng qua các bước hợp lệ; kiện thứ hai vẫn ở kho, thuộc danh sách dự kiến của phiên nhưng bị giữ trước thời điểm quét tiếp theo. Danh sách ngoại tuyến trên thiết bị chưa có thông tin giữ kiện.

Thiết bị lưu thêm lượt `OF-02` quét `K-730-02` và lượt `OF-03` quét `VD-730`. Khi có mạng, thiết bị gửi lại `OF-01`, rồi gửi `OF-02`, `OF-03`. Quy tắc bài này yêu cầu máy chủ kiểm tra trạng thái giữ và loại mã trước khi chấp nhận; không có phê duyệt gỡ giữ.

**Đầu ra:** lập bảng ba kết quả xử lý khi đồng bộ; nêu số kiện có xác nhận hợp lệ trong lịch sử `BG-083`, trạng thái hiện tại của mỗi kiện và lý do không được hiện “bàn giao đủ”. Viết một câu phản hồi giúp người dùng phân biệt chờ gửi với bị từ chối.

### Bài 4 — Thiết kế nghiệm thu giao một phần và thiếu COD

Đơn `DH-840`, vận đơn `VD-840` gồm `K-840-01`, `K-840-02`, `K-840-03`; cả ba đã bàn giao hợp lệ cho nhân viên giao nhận qua `BG-840`. Giao một phần được duyệt, COD phân bổ lần lượt 150.000, 250.000, 100.000 đồng. Trong `LG-840-01`, khách nhận hai kiện đầu, bằng chứng `POD-840-01` hợp lệ chỉ hỗ trợ hai kiện này; kiện thứ ba vẫn do nhân viên giao nhận giữ để xử lý tiếp. Thực thu là 380.000 đồng.

Khi nhập kết quả, nhân viên quét `VD-840`, sau đó quét đúng hai mã kiện đầu và quét lại `K-840-02` một lần nữa. Không có sự kiện giao khác. Chính sách bài này giữ kết quả giao có bằng chứng và mở ngoại lệ COD nếu thiếu tiền, không cho sửa kết quả giao để ép khớp tiền.

**Đầu ra:** lập bảng kết quả từng kiện, tổng hợp vận đơn, phạm vi bằng chứng và trách nhiệm với kiện thứ ba; tính phải thu, thực thu, chênh lệch có dấu. Viết ít nhất bốn tiêu chí Given–When–Then bao phủ quét nhầm, quét trùng, giao một phần và thiếu COD.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4 và lý do</summary>

**Bài 1.**

| Lượt | Loại đối tượng và quyết định | Tăng số kiện | Tiến độ |
|---|---|---:|---:|
| `VD-641` | Vận đơn; sai loại mã đối với thao tác từng kiện | 0 | 0/2 |
| `K-641-02` | Kiện đúng phiên và đủ điều kiện; chấp nhận | 1 | 1/2 |
| Quét mới lại `K-641-02` | Kiện đã xác nhận trong cùng phạm vi; báo trùng | 0 | 1/2 |
| `K-999-01` | Kiện có thật nhưng ngoài phiên; từ chối | 0 | 1/2 |

Còn thiếu `K-641-01` vì tập kiện có xác nhận chỉ chứa `K-641-02`. Thông báo cho lượt đầu: “Đây là mã vận đơn VD-641. Chưa xác nhận kiện nào, tiến độ 0/2. Hãy quét mã kiện.” Mã tồn tại và số lượt đọc không thay thế điều kiện đúng loại, đúng phạm vi và duy nhất.

**Bài 2.**

Chỉ có **hai kiện** được xác nhận: `K-520-01` và `K-520-02`. Còn thiếu xác nhận của `K-520-03`. Hai lượt quét `VD-520` là hai lần nhập sai loại mã cho thao tác này; có thể dùng để mở hồ sơ tra cứu nhưng không tạo xác nhận cho kiện nào. Lượt gửi lại ở bước 5 trả kết quả đã có, không cộng thêm kiện hay tạo lần bàn giao mới.

Chưa được chốt như bàn giao đủ ba kiện. Nếu thực tế chỉ bàn giao hai kiện và quy trình cho phép bàn giao thiếu, phải ghi rõ danh sách hai kiện đã giao cho người nhận bàn giao, kiện chưa bàn giao, lý do và người chịu trách nhiệm theo quy định. Việc còn thiếu xác nhận chưa đủ chứng minh kiện thứ ba đã mất; cần kiểm đếm và đối chiếu thực tế.

Một phản hồi phù hợp:

> Đã xác nhận 2/3 kiện. K-520-03 chưa được xác nhận. Hãy quét mã kiện này hoặc chuyển sang xử lý bàn giao thiếu; các lượt quét mã vận đơn không được tính là nhận kiện.

**Bài 3.**

| Lượt đồng bộ | Kết quả trên máy chủ | Lý do và tác động |
|---|---|---|
| Gửi lại `OF-01` | Trả kết quả chấp nhận đã có | Cùng mã sự kiện nên không tạo thêm xác nhận; `K-730-01` vẫn đã giao theo bằng chứng hợp lệ ở bước sau |
| Gửi `OF-02` | Từ chối xác nhận bàn giao kiện thứ hai | `K-730-02` đang bị giữ tại thời điểm quét, danh sách ngoại tuyến cũ không phải phê duyệt gỡ giữ |
| Gửi `OF-03` | Sai loại mã, không xác nhận kiện nào | `VD-730` là mã vận đơn, mất mạng không làm nó trở thành mã kiện |

Lịch sử phiên vẫn chỉ có một kiện được xác nhận hợp lệ, tiến độ 1/2. Kiện thứ nhất đã giao; kiện thứ hai ở kho và bị giữ. Không được báo bàn giao đủ vì chưa có xác nhận hợp lệ của kiện thứ hai, dù bước sau của kiện thứ nhất đã hoàn tất. Phản hồi phù hợp: “Đã đồng bộ: 1/2 kiện được chấp nhận trong BG-083. OF-02 bị từ chối do giữ kiện; OF-03 sai loại mã. Hai lượt này không còn ở trạng thái chờ gửi và chưa tạo xác nhận bàn giao.”

**Bài 4.**

| Kiện | Kết quả tại `LG-840-01` | Bằng chứng và trách nhiệm |
|---|---|---|
| `K-840-01` | Giao thành công | Có trong `POD-840-01`; kết quả gắn với lần giao này |
| `K-840-02` | Giao thành công đúng một lần | Có trong `POD-840-01`; lần quét mới bị báo trùng, không nhân kết quả hoặc tiền |
| `K-840-03` | Chưa giao | Không được gắn kết quả nhận hàng từ `POD-840-01`; nhân viên giao nhận vẫn giữ theo dữ kiện và chứng từ bàn giao |

Vận đơn giao một phần. Phải thu là 150.000 + 250.000 = **400.000 đồng**; thực thu **380.000 đồng**; chênh lệch thực thu trừ phải thu là **−20.000 đồng**, tức thiếu 20.000 đồng. Phần 100.000 đồng của kiện thứ ba không tính là khoản thiếu trong lần giao này vì chưa thuộc phần hàng đã nhận theo phân bổ được duyệt.

Các tiêu chí nghiệm thu có thể dùng:

1. **Given** chưa nhập kết quả kiện nào trong lần giao; **When** quét `VD-840`; **Then** không kiện nào thành giao thành công, không phát sinh nghĩa vụ thu từ riêng lượt quét này, và màn hình yêu cầu mã kiện.
2. **Given** `K-840-02` đã có kết quả hợp lệ; **When** quét lại cùng kiện trong cùng thao tác và lần giao; **Then** giữ một kết quả có hiệu lực và không cộng lại COD 250.000 đồng, vì đó là cùng phần hàng.
3. **Given** bằng chứng hợp lệ chỉ bao phủ hai kiện đầu; **When** hoàn tất kết quả `LG-840-01`; **Then** ghi hai kiện giao thành công, kiện thứ ba chưa giao và tổng hợp giao một phần, vì không có bằng chứng khách đã nhận kiện thứ ba.
4. **Given** hai kiện đầu đã giao và phân bổ đã duyệt; **When** ghi thực thu 380.000 đồng; **Then** bảng kê ghi phải thu 400.000 đồng, chênh lệch −20.000 đồng và mở ngoại lệ COD, không thay đổi danh sách hai kiện đã giao.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một mã có tồn tại trong danh mục vẫn có thể bị từ chối ở màn hình xác nhận từng kiện?
2. “Vận đơn chỉ có một kiện” khác “vận đơn nhiều kiện chỉ còn một kiện chưa quét” ở điểm nào khi thiết kế quy tắc thay thế mã?
3. Nhân viên quét lại cùng kiện khác gì thiết bị gửi lại một sự kiện đã có kết quả? Cần giữ dấu vết nào cho mỗi trường hợp?
4. Tiến độ bàn giao 3/3 có đủ để kết luận khách đã nhận đủ không? Vì sao?
5. Một sự kiện bàn giao đến muộn có bắt buộc làm trạng thái hiện tại quay về “đã bàn giao” không?
6. Nếu chữ ký nhận hàng được lưu ở cấp vận đơn nhưng chỉ hai trong ba kiện thực sự được nhận, phải bổ sung liên kết gì để không báo giao đủ?
7. Có cần chép toàn bộ ảnh người nhận và địa chỉ vào mọi dòng nhật ký quét để truy trách nhiệm không?

<details>
<summary>Mở đáp án câu hỏi tự kiểm tra 1–7</summary>

1. Mã tồn tại mới chứng minh có đối tượng được nhận diện; thao tác còn yêu cầu đúng loại kiện, thuộc phiên và đủ điều kiện. Mã vận đơn hợp lệ để tra cứu không tự cung cấp căn cứ xác nhận từng kiện.
2. Trường hợp thứ nhất nói về tổng số kiện thuộc vận đơn và có thể có quy tắc thay thế riêng được duyệt. Trường hợp thứ hai chỉ nói về tiến độ còn thiếu; không chứng minh kiện còn lại đang trước đầu đọc, nên không được tự phân bổ từ mã vận đơn.
3. Quét lại là một lượt nhập mới: lưu lượt mới, ngữ cảnh và lý do trùng, liên kết xác nhận trước nhưng không tăng số kiện. Gửi lại cùng mã sự kiện là yêu cầu xử lý lại lượt cũ: trả kết quả đã có, giữ dấu vết tiếp nhận lại nếu chính sách yêu cầu, không sinh xác nhận mới.
4. Không. 3/3 bàn giao chỉ xác định đủ kiện qua bước bàn giao với bên nhận tương ứng; giao cho khách là bước khác, cần kết quả và bằng chứng của lần giao.
5. Không. Cần lưu lịch sử và đối chiếu thứ tự nghiệp vụ, nguồn và bằng chứng; thời điểm nhận muộn không làm sự kiện trở thành bước hiện tại mới nhất. Nếu mâu thuẫn thì mở đối soát thay vì tự kéo lùi.
6. Phải liên kết bằng chứng với đúng lần giao và danh sách hai kiện được hỗ trợ, đồng thời ghi kết quả chưa giao của kiện còn lại. Quan hệ với vận đơn chỉ giúp tra cứu, không mở rộng phạm vi chữ ký sang kiện khách chưa nhận.
7. Không. Nhật ký cần định danh sự kiện, đối tượng, người thao tác, ngữ cảnh, thời gian, quyết định và liên kết chứng từ đủ để đối soát. Chỉ liên kết dữ liệu cần dùng, kiểm soát quyền xem và thời hạn lưu; sao chép mọi ảnh và địa chỉ làm tăng lộ lọt mà không bổ sung căn cứ xử lý từng lượt.

</details>

## Checklist nghiệm thu

- [ ] Mô hình được chủ nghiệp vụ xác nhận rõ quan hệ đơn hàng, vận đơn, kiện và lần giao; không suy từ số mã in trên nhãn.
- [ ] Màn hình xác nhận từng kiện dùng danh mục có hiệu lực để phân loại mã; chuỗi không rõ hoặc nhiều kết quả không tự được chọn.
- [ ] Quét mã vận đơn ở tiến độ 0/3 hoặc 1/3 đều không làm đổi trạng thái kiện, không tăng số lượng và có hướng dẫn quét đúng mã kiện.
- [ ] Quét mã kiện đúng chỉ được chấp nhận khi thuộc phiên và đủ trạng thái; kiện ngoài phiên, bị giữ hoặc nhãn cũ đều có kết quả riêng theo quy tắc được duyệt.
- [ ] Quét lại bằng lượt nhập mới và gửi lại cùng mã sự kiện đều không tạo xác nhận thứ hai trong cùng phạm vi; vẫn giữ được lý do và liên kết lần xử lý trước.
- [ ] Bộ đếm dựa trên tập kiện có xác nhận hợp lệ; chỉ chốt đủ khi tập dự kiến được đáp ứng và chứng từ đầy đủ, bàn giao thiếu giữ rõ kiện và trách nhiệm còn lại.
- [ ] Màn hình tách đã chấp nhận, chờ đồng bộ và bị từ chối; danh sách ngoại tuyến cũ không tự cho phép bỏ qua trạng thái giữ kiện.
- [ ] Sự kiện nhận muộn có thời điểm xảy ra và tiếp nhận riêng; kiểm thử không kéo kiện đã giao về đã bàn giao, mâu thuẫn có luồng đối soát.
- [ ] Bằng chứng giao hàng liên kết đúng lần giao và đúng tập kiện khách nhận; nhận hai trong ba kiện không tổng hợp thành giao đủ.
- [ ] Bảng kê COD dùng phân bổ được duyệt, hiển thị phải thu, thực thu và chênh lệch có dấu; không sửa kết quả quét để làm tiền khớp.
- [ ] Nhật ký cho truy từ lượt sai loại mã đến quyết định và tác động; ảnh, địa chỉ và chứng từ liên kết được giới hạn quyền truy cập và thời hạn lưu.
- [ ] Hiệu chỉnh xác nhận nhầm giữ dấu vết gốc, lý do, người có thẩm quyền và bằng chứng; đánh giá tác động tới trách nhiệm, bằng chứng giao và COD trước khi chốt lại.

## Kết luận

Trong đơn nhiều kiện, mã vận đơn xác định hồ sơ vận chuyển còn mã kiện xác định đơn vị vật lý cần theo dõi. Chặn sự nhầm lẫn giữa hai cấp mã là cách bảo vệ chứng từ bàn giao, trạng thái giao hàng và đối soát COD khỏi cùng một sai lệch đầu vào.

Quy tắc xuyên suốt là: **xác định đúng đối tượng, kiểm tra đúng ngữ cảnh, rồi mới tạo tác động nghiệp vụ**. Quét nhầm, quét lại, gửi lại hoặc nhận dữ liệu muộn đều phải giải thích được trong nhật ký, nhưng không được biến thành số kiện đã xử lý khi chưa có căn cứ tương ứng.

## Tài liệu tham khảo

1. [GS1 General Specifications](https://ref.gs1.org/standards/genspecs/): tra cứu hệ thống khóa định danh, dữ liệu trên mã và quy tắc sử dụng để không nhầm hình thức mã vạch với loại đối tượng nghiệp vụ.
2. [GS1 Logistic Label Guideline — danh mục tiêu chuẩn GS1](https://www.gs1.org/standards): tìm hướng dẫn nhãn logistics và SSCC để đối chiếu cách nhận diện đơn vị logistics vật lý, phân biệt với thông tin lô hàng trên cùng nhãn. Liên kết dẫn tới trang tiêu chuẩn chính thức để chọn tài liệu và phiên bản phù hợp.
3. [GS1 EPCIS và Core Business Vocabulary](https://www.gs1.org/standards/epcis): tra cứu mô hình sự kiện truy xuất, đối tượng, ngữ cảnh nghiệp vụ và thời gian ghi nhận để đặc tả nhật ký và đối soát sự kiện đến muộn.

Các mã `VD-520`, `K-520-01` trong bài chỉ minh họa quan hệ nghiệp vụ, không khẳng định tuân theo cấu trúc GS1. Các tiêu chuẩn trên hỗ trợ định danh, nhãn và sự kiện; chính sách giao một phần, bằng chứng giao hàng, COD và thẩm quyền hiệu chỉnh vẫn phải được doanh nghiệp phê duyệt riêng.
