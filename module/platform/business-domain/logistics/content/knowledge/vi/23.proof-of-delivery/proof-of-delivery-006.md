# Xử lý giao xong nhưng chưa tải được bằng chứng lên hệ thống

> **Trọng tâm bài học:** Phân tích ca đã bàn giao hàng nhưng POD chưa được hệ thống tiếp nhận và kiểm tra, để vận hành không giao lại sai hoặc đóng hồ sơ thiếu căn cứ. **Nguyên tắc cốt lõi:** Tách kết quả bàn giao, vòng đời POD và nghĩa vụ COD theo đúng kiện và lần giao; gửi lại hay nhận sự kiện muộn không được tạo thêm giao dịch hoặc xóa dấu vết.

## Mục tiêu học tập

- Phân biệt khai báo đã bàn giao, POD đã lưu trên thiết bị, POD đã nhận và POD hợp lệ.
- Thiết kế quy tắc chuyển trạng thái cho ca mất mạng, mất phản hồi, quét trùng và sự kiện tới sai thứ tự.
- Xác định phạm vi kiện được xác nhận và tính riêng chênh thu, chênh nộp COD khi giao một phần.
- Lập tiêu chí nghiệm thu để kiểm chứng khôi phục hàng đợi, chống giao lặp và bảo toàn bằng chứng.
- Phân công xử lý ca tồn POD hoặc mất bản gốc, với quyền truy cập và phương án bổ sung bằng chứng được phê duyệt.

## 1. Bản chất của tình huống

Người giao hàng đã bàn giao hàng cho người nhận, nhưng ảnh, chữ ký điện tử hoặc kết quả xác thực chưa tới hệ thống trung tâm. Nguyên nhân có thể là mất sóng, ứng dụng bị đóng, dịch vụ lưu tệp lỗi hoặc tệp đã nhận nhưng chưa liên kết được với lần giao. Đây là khoảng cách giữa **sự kiện ngoài thực địa**, **khai báo của người thực hiện** và **bằng chứng đã được hệ thống tiếp nhận, kiểm tra**.

Nếu hệ thống coi mọi giao dịch chưa có tệp là chưa giao, điều phối có thể yêu cầu giao lại hàng không còn trên xe. Nếu hệ thống coi một lần bấm “đã giao” là hoàn tất mọi nghĩa vụ, đơn vị vận chuyển có thể quyết toán COD, đóng khiếu nại hoặc tính doanh thu khi hồ sơ còn thiếu. Phân tích nghiệp vụ cần tránh cả hai cực đoan này.

Nguyên tắc thiết kế:

> Ghi nhận đúng thông tin về việc bàn giao đang có, ngăn thao tác giao lại không phù hợp, nhưng không giả định rằng bằng chứng và tiền thu hộ đã được đối soát xong.

Trong bài này, các trạng thái và thời hạn mẫu là đề xuất cho một tình huống học tập, không phải chuẩn bắt buộc cho mọi doanh nghiệp. BA cần thống nhất chúng với vận hành giao nhận, kiểm soát chứng từ, tài chính và bên thuê vận chuyển.

### Phạm vi cần phân biệt

| Đối tượng | Ý nghĩa trong bài | Vì sao không được đánh đồng |
|---|---|---|
| Đơn hàng | Nhu cầu giao một hoặc nhiều mặt hàng của khách | Một đơn có thể tách thành nhiều kiện và nhiều lần giao |
| Kiện hàng | Đơn vị vật lý được đóng gói, gắn mã và bàn giao | Một kiện đã giao không chứng minh toàn bộ đơn đã giao |
| Vận đơn | Đối tượng quản lý vận chuyển theo phạm vi đã cấu hình | Quan hệ vận đơn với đơn và kiện phải lấy từ dữ liệu thực tế, không mặc định luôn là 1–1 |
| Lần giao | Một lần thực hiện giao tới người nhận, có mã riêng | Bằng chứng của lần giao thất bại trước đó không được dùng cho lần giao sau |
| Bằng chứng giao nhận, gọi tắt POD | Tập dữ liệu chứng minh một phạm vi bàn giao theo chính sách | Tệp có trên máy chưa có nghĩa đã được tải, tải xong chưa có nghĩa đã được duyệt |
| Nghĩa vụ COD | Khoản tiền phải thu cho phạm vi giao được phép | Đã thu tiền từ người nhận khác với đã nộp và đối soát tiền với đơn vị vận chuyển |

Ví dụ: đơn `DH-260` gồm hai kiện `K-01`, `K-02`, được vận chuyển trong `VD-260`. Người nhận chỉ nhận `K-01` ở lần giao `LG-260-1`. Ảnh và chữ ký của lần này chỉ được gắn với `K-01` và phần hàng thực giao. Không được tự chuyển `K-02` hay toàn bộ đơn sang hoàn tất.

## 2. Tách trạng thái giao hàng, trạng thái POD và trạng thái COD

Không nên dùng một trường “hoàn tất” để diễn tả cả ba luồng. Một mô hình phân tích có thể dùng các nhóm trạng thái độc lập nhưng có điều kiện phối hợp.

### 2.1. Kết quả của lần giao

- **Đang thực hiện:** chưa có khai báo kết quả bàn giao.
- **Khai báo đã giao, chờ xác nhận:** người giao hàng khai báo đã bàn giao một phạm vi hàng cụ thể; hồ sơ chưa đáp ứng điều kiện xác nhận chính thức.
- **Đã xác nhận giao:** dữ liệu bàn giao và POD đã qua điều kiện kiểm tra được phê duyệt.
- **Cần xác minh hoặc tranh chấp:** có mâu thuẫn về người nhận, phạm vi hàng, chứng từ hoặc phản ánh của khách.
- **Giao không thành công:** không bàn giao được hàng; không dùng trạng thái này chỉ vì một lần tải POD thất bại.

Các nhãn có thể khác ở hệ thống thật. Điều quan trọng là người điều phối nhìn thấy được “khai báo đã bàn giao nhưng chưa đủ hồ sơ”, thay vì hiểu nhầm rằng hàng vẫn có thể đem giao lại.

### 2.2. Vòng đời POD

```mermaid
flowchart TD
    A["Chưa thu thập POD"] --> B["Đã lưu cục bộ bền vững"]
    B --> C["Chờ mạng và tải POD"]
    C --> D{"Máy chủ đã nhận tệp đầy đủ?"}
    D -->|Chưa nhận, còn bản gốc| C
    D -->|Đã nhận hoặc tra cứu xác nhận| E["Chờ kiểm tra và liên kết đúng lần giao"]
    E --> F{"Nội dung và phạm vi hợp lệ?"}
    F -->|Có| G["POD hợp lệ, xét xác nhận giao"]
    F -->|Không| H["Cần bổ sung hoặc xác minh"]
    H -->|Còn bản gốc phù hợp| C
    B -->|Mất bản gốc trước khi máy chủ nhận| I["Mất bằng chứng, mở ca ngoại lệ"]
    H -->|Không còn bản gốc| I
```

Sơ đồ chỉ mô tả vòng đời POD. Nút POD hợp lệ không tự quyết định COD đã đối soát hoặc tranh chấp đã đóng; kết quả lần giao vẫn phải qua các điều kiện nghiệp vụ liên quan.

Ở thời điểm hoàn toàn mất mạng, hệ thống trung tâm có thể chưa biết cả khai báo đã giao lẫn POD. Giao diện trên thiết bị phải nói rõ “đã lưu trên thiết bị, chưa đồng bộ”; không hiển thị như đã được máy chủ xác nhận. Khi chỉ đồng bộ được bản khai báo và metadata, điều phối có thể biết việc bàn giao được khai báo, còn POD vẫn ở trạng thái chờ tải.

### 2.3. Vòng đời COD

Tùy phương thức thu, có thể phân biệt: chưa thu, khai báo đã thu, chờ xác nhận thanh toán, đã xác nhận thu, đã nộp, đã đối soát hoặc đang lệch. Thu bằng chuyển khoản cần đối chiếu giao dịch theo quy định, không chỉ dựa vào ảnh chụp màn hình do một bên đưa ra. Thu tiền mặt cần theo dõi nghĩa vụ nộp quỹ của người đang giữ tiền.

Một ca có thể đồng thời có:

```text
Lần giao: Khai báo đã giao, chờ xác nhận
POD:      Đã lưu cục bộ, chờ đồng bộ
COD:      Khai báo đã thu 420.000 đồng, chưa nộp quỹ
```

Không được suy ra “COD đã đối soát” từ ảnh người nhận cầm hàng. Cũng không được yêu cầu thu tiền lại chỉ vì POD chưa tải xong.

## 3. Xác định chính xác điểm bị gián đoạn

Câu báo lỗi “không tải được bằng chứng” chưa đủ để quyết định xử lý. BA cần làm rõ bằng chứng đang ở đâu và hệ thống đã nhận những gì.

| Điểm gián đoạn | Dữ kiện cần kiểm tra | Cách xử lý nghiệp vụ phù hợp |
|---|---|---|
| Chưa chụp hoặc chưa lấy chữ ký theo yêu cầu | Có thực sự có bản gốc không, phương thức POD nào được chấp nhận | Ghi nhận thiếu thu thập; không ghi thành lỗi truyền tệp |
| Đã tạo nhưng chưa lưu cục bộ thành công | Ứng dụng có xác nhận lưu bền vững không | Cảnh báo ngay; nếu người nhận còn tại điểm giao thì hoàn thiện đúng quy trình được phép |
| Đã lưu, chưa có kết nối | Mã bản ghi cục bộ, hàng đợi chờ tải, tình trạng thiết bị | Giữ bản gốc an toàn, tự thử lại khi có mạng và theo dõi tuổi hồ sơ |
| Máy chủ nhận khai báo nhưng chưa nhận tệp | Mã sự kiện bàn giao và mã POD dự kiến | Cho vận hành thấy ca chờ POD, không coi metadata là bằng chứng đầy đủ |
| Tải tệp xong nhưng phản hồi về thiết bị bị mất | Tệp có tồn tại phía máy chủ theo mã tải hay không | Tra cứu trước khi tải lại; phản hồi xác nhận đã nhận nếu trùng cùng nội dung |
| Tệp có nhưng chưa gắn đúng lần giao | Mã lần giao, kiện, người thực hiện và kết quả liên kết | Sửa liên kết theo quyền và lưu vết; không tải nhiều bản rồi chọn tùy ý |
| Tệp bị hỏng hoặc không đáp ứng chính sách | Lý do kiểm tra thất bại, phần hồ sơ còn thiếu | Chuyển cần bổ sung/xác minh; mạng tốt trở lại không tự giải quyết lỗi nội dung |
| Máy bị mất, hỏng hoặc dữ liệu bị xóa | Bản đã có trên máy chủ, bản sao được phép, thời điểm phát hiện | Mở ca mất bằng chứng, bảo vệ dữ liệu và xác minh độc lập |

Nhật ký quét mã hỗ trợ xác định kiện nào được thao tác, ở lần giao nào. Một dòng quét “tới điểm giao” hoặc “đã giao” tự nó không thay thế ảnh, chữ ký hay hình thức xác thực mà hợp đồng yêu cầu. Ngược lại, POD không được gắn mã kiện đúng cũng không đủ để khẳng định một kiện cụ thể đã giao.

## 4. Luồng xử lý từ thực địa tới hệ thống trung tâm

### Bước 1: Chốt phạm vi bàn giao thực tế

Người giao hàng chọn đúng lần giao, quét hoặc xác nhận đúng mã kiện theo quy trình. Ứng dụng phải thể hiện rõ kiện nào giao được, kiện nào chưa giao, số lượng được nhận nếu dịch vụ cho phép giao tách và lý do của phần còn lại.

Nếu chính sách không cho phép mở kiện hoặc giao một phần, hệ thống không nên cung cấp một đường tắt để người giao hàng tự chia hàng ngoài thực địa. Cần chuyển sang luồng ngoại lệ có phê duyệt. Việc chốt phạm vi không được dựa đơn thuần vào danh sách đã được tải từ đầu ca nếu tuyến đã được điều phối lại.

### Bước 2: Thu thập POD được phép và lưu an toàn

Thu đúng loại bằng chứng theo dịch vụ: chữ ký, ảnh bàn giao hoặc kết quả xác thực được chấp nhận. Thông báo cho người nhận theo chính sách áp dụng, chỉ lấy dữ liệu cần thiết. Không mặc định chụp giấy tờ định danh, khuôn mặt, không gian bên trong nhà hoặc người không liên quan.

Trước khi cho rời màn hình, ứng dụng cần xác nhận đã lưu cục bộ bền vững cả bản ghi bàn giao và các tệp bắt buộc, nếu thiết kế cho phép làm việc ngoại tuyến. Trạng thái phải khác với xác nhận đã tải lên. Nếu thiết bị thiếu bộ nhớ hoặc lưu thất bại, hiển thị rõ để xử lý khi còn có thể thu thập hợp lệ tại điểm giao.

Với phương thức yêu cầu xác minh trực tuyến, chẳng hạn kiểm tra mã xác thực qua máy chủ, BA phải hỏi rõ cơ chế ngoại tuyến có được duyệt hay không. Không xác minh được thì giữ trạng thái chờ hoặc dùng phương thức thay thế đã được phê duyệt; không tự coi mã nhập vào là xác thực thành công. Không ghi mã bí mật thô vào nhật ký hỗ trợ.

### Bước 3: Ghi nhận khai báo bàn giao và nghĩa vụ COD

Bản ghi bàn giao cần gắn với lần giao và tập kiện cụ thể. Đồng thời lưu số tiền dự kiến phải thu theo phiên bản phân bổ COD có hiệu lực, số tiền người giao hàng khai báo đã thu, phương thức thu và mã giao dịch tham chiếu nếu có.

Nếu giao một phần, tiền thu không nhất thiết bằng tỷ lệ số kiện được giao. Cần dùng quy tắc đã thống nhất về giá trị hàng, phí, giảm giá và công nợ. Nếu không có phân bổ hợp lệ, không cho tự nhập lại nghĩa vụ COD để làm khớp với tiền đang giữ.

### Bước 4: Đồng bộ có khả năng tiếp tục sau gián đoạn

Khi có mạng, ứng dụng gửi sự kiện và các tệp còn thiếu theo cơ chế đã thiết kế. Với nghiệp vụ, yêu cầu quan trọng là:

- Một lần khai báo hợp lệ không sinh nhiều kết quả bàn giao khi gửi lại.
- Một tệp gửi lại không được tạo nhiều bằng chứng độc lập hoặc nhiều lượt tính công.
- Một lần ghi nhận thu tiền không được tạo nhiều khoản thu COD.
- Sau khi ứng dụng khởi động lại, các mục đang chờ vẫn được nhận diện và tiếp tục xử lý.
- Thiết bị chỉ xóa bản cục bộ khi đủ xác nhận máy chủ và đủ điều kiện lưu giữ/xóa đã thống nhất, không chỉ khi thanh tiến độ đạt 100%.

Không cần quy định một công nghệ truyền tệp cụ thể để phân tích đúng nghiệp vụ. Cần mô tả được kết quả mong đợi khi mạng rớt ở từng điểm và cách đối chiếu giữa thiết bị với máy chủ.

### Bước 5: Kiểm tra, liên kết và xác nhận

Máy chủ cần xác nhận được tệp đầy đủ, mở được, liên kết đúng lần giao và đúng phạm vi kiện; dữ liệu đi kèm phải đáp ứng yêu cầu của dịch vụ. Kiểm tra tự động hay kiểm tra bởi người có quyền là quyết định của từng quy trình, không mặc định mọi ca đều phải duyệt thủ công.

Mã kiểm tra nội dung tệp có thể giúp phát hiện hỏng hoặc thay đổi dữ liệu. Nó không chứng minh người nhận thực sự đã nhận hàng hay nội dung ảnh là đúng sự kiện. Những mâu thuẫn nghiệp vụ vẫn cần được xác minh.

Chỉ chuyển “đã xác nhận giao” khi các điều kiện được thống nhất đã đạt. Nếu một thành phần chưa đạt, giữ nguyên phần dữ liệu đúng và tạo việc cần bổ sung; không xóa toàn bộ lịch sử rồi ghi lại như một lần giao mới.

### Bước 6: Đóng hồ sơ và tiếp tục đối soát

Khi POD hợp lệ, cập nhật trạng thái bằng chứng, kết quả lần giao và trạng thái tổng hợp của kiện/vận đơn/đơn theo đúng phạm vi. Nghĩa vụ COD vẫn đi tiếp qua nộp và đối soát riêng.

Một lần giao có tranh chấp không được tự đóng chỉ vì tệp vừa tải lên thành công. Một ca POD hoàn thiện muộn cũng không tự gỡ mọi cảnh báo COD. Mỗi điều kiện giải phóng giữ chờ phải có chủ sở hữu và căn cứ riêng.

## 5. Dữ liệu tối thiểu để khôi phục và đối chiếu

Đây là mô hình dữ liệu nghiệp vụ tham khảo. Không phải mọi trường đều cần hiển thị cho mọi vai trò hoặc nằm trong cùng một bảng.

| Nhóm | Trường cần làm rõ | Mục đích |
|---|---|---|
| Định danh | Mã vận đơn, mã lần giao, danh sách kiện và phần hàng giao | Không lan kết quả sang đối tượng chưa được bàn giao |
| Sự kiện | Mã sự kiện duy nhất, loại sự kiện, mã nguồn phát, phiên làm việc, thứ tự cục bộ | Phân biệt gửi lại với sự kiện mới; truy vết đúng nguồn |
| Thời gian | Thời điểm sự kiện do thiết bị ghi, thời điểm máy chủ nhận, thời điểm xác nhận hợp lệ | Tách việc xảy ra ngoài thực địa với lúc hệ thống biết và lúc hồ sơ hoàn thiện |
| Người thực hiện | Tài khoản, phân công tuyến/lần giao và quyền tại thời điểm thao tác | Phát hiện thao tác từ người không còn phụ trách |
| POD | Mã bằng chứng, loại, trạng thái lưu/tải/kiểm tra, dung lượng, mã kiểm tra nội dung nếu dùng | Phát hiện thiếu, hỏng, trùng hoặc sai liên kết |
| Người nhận | Thông tin tối thiểu được phép, quan hệ nhận thay nếu cần, kết quả xác thực | Chứng minh việc nhận theo đúng chính sách mà không thu thập dư thừa |
| COD | Nghĩa vụ thu và phiên bản phân bổ, số đã khai báo thu, phương thức, tham chiếu, số đã nộp/đối soát | Không trộn hồ sơ giao hàng với trách nhiệm về tiền |
| Ngoại lệ | Mã lỗi, lần thử gần nhất, hạn xử lý, người phụ trách, kết quả xử lý | Biến lỗi đồng bộ thành một công việc có thể theo dõi |
| Kiểm toán | Thay đổi trạng thái, lý do, người phê duyệt, bản ghi thay thế nếu có | Không sửa lịch sử âm thầm |

Thời gian thiết bị có thể sai. Không được dùng một mình thời gian do thiết bị cung cấp để quyết định thứ tự nghiệp vụ hoặc chấm đúng giờ. Thứ tự máy chủ nhận cũng không phản ánh chắc chắn thứ tự ngoài thực địa. Cần kết hợp quan hệ sự kiện, thứ tự trong phiên, dữ liệu tuyến và chính sách xử lý sai lệch đồng hồ. Trường hợp không đủ căn cứ phải chuyển xác minh, không ép dữ liệu thành một lịch sử có vẻ hợp lý.

Vị trí địa lý, nếu được phép thu, chỉ là tín hiệu hỗ trợ theo độ chính xác thực tế. Không có vị trí do thiết bị mất quyền truy cập không tự chứng minh hàng chưa được giao; cũng không tự miễn yêu cầu về POD bắt buộc.

## 6. Quy tắc chuyển trạng thái và chống cập nhật sai

### 6.1. Bảng quyết định cốt lõi

| Điều kiện | Xử lý kết quả lần giao | Xử lý tiếp theo |
|---|---|---|
| Khai báo bàn giao đã lưu trên máy, chưa gửi được gì | Trung tâm giữ trạng thái đã biết gần nhất; thiết bị hiển thị chưa đồng bộ | Lưu hàng đợi, cung cấp đường báo sự cố vận hành được duyệt nếu cần |
| Trung tâm nhận khai báo đã giao nhưng chưa có POD | Khai báo đã giao, chờ xác nhận | Dừng luồng giao lại tự động cho đúng phạm vi; mở việc chờ POD |
| Nhận đủ POD và hợp lệ | Được xét xác nhận giao theo quy tắc | Tổng hợp lại trạng thái các đối tượng liên quan |
| Tệp đã nhận nhưng không mở được | Không xác nhận chỉ vì đã có tệp | Yêu cầu gửi lại bản gốc nếu còn; nếu không còn thì mở ngoại lệ |
| POD thuộc lần giao khác hoặc không khớp kiện | Không dùng để xác nhận ca hiện tại | Chặn liên kết, đưa vào hàng đợi xác minh |
| Có phản ánh chưa nhận hàng | Cần xác minh/tranh chấp theo chính sách | Bảo toàn dữ liệu, giao chủ xử lý, không tự ghi giao thất bại |
| POD hợp lệ nhưng COD còn lệch | Có thể xác nhận bàn giao nếu chính sách tách hai điều kiện | Giữ hồ sơ COD đang lệch, không quyết toán tiền như đã khớp |
| Khai báo đã giao thiếu cả dữ liệu bàn giao và bản gốc | Không coi như chỉ chờ mạng | Xác minh sự kiện thực tế theo quy trình ngoại lệ |

Dừng giao lại tự động không có nghĩa xóa nhiệm vụ còn lại của các kiện chưa giao. Khi hệ thống hoàn toàn chưa biết khai báo ngoại tuyến, điều phối cũng không thể dựa vào dữ liệu chưa tới. Vì thế quy trình cần quy định cách báo ca bất thường trong thời gian mất kết nối dài qua kênh được duyệt, đồng thời không phát tán tệp riêng tư sang kênh không được phép.

### 6.2. Gửi lại và quét trùng

Cần phân biệt:

- **Gửi lại cùng sự kiện:** cùng mã sự kiện và cùng nội dung nghiệp vụ. Máy chủ trả lại kết quả đã xử lý, không tạo thêm giao dịch.
- **Cùng mã nhưng nội dung khác:** xung đột cần chặn và ghi nhận, không áp dụng kiểu “bản đến sau ghi đè bản trước”.
- **Quét lại cùng kiện:** có thể là thao tác kiểm tra hoặc sự kiện trùng. Chỉ một kết quả bàn giao có hiệu lực cho cùng phạm vi trong cùng lần giao.
- **Sự kiện mới hợp lệ:** như bổ sung POD hoặc đính chính có phê duyệt. Phải có mã riêng và liên kết tới bản trước, không giả làm một lần gửi lại.

Quy tắc chống trùng phải xét cả ý nghĩa nghiệp vụ. Chỉ đổi mã sự kiện không được phép tạo thêm một lần thu COD hay một lần giao thành công cho cùng nghĩa vụ.

### 6.3. Sự kiện tới sai thứ tự

Giả sử POD tới trước bản khai báo bàn giao do hai hàng đợi được đồng bộ khác nhau. Hệ thống có thể giữ POD ở trạng thái chờ liên kết trong thời hạn quy định, nhưng không tự suy ra phạm vi giao từ tên tệp. Khi bản khai báo tới, việc liên kết phải kiểm tra mã lần giao, mã kiện và các điều kiện liên quan.

Nếu một sự kiện “đang đi giao” cũ tới sau sự kiện “khai báo đã giao”, nó vẫn có thể được lưu vào nhật ký, nhưng không kéo trạng thái hiệu lực về đang đi giao. Nếu một khai báo giao không thành công cũ tới sau một khai báo đã giao, cần xét chúng thuộc cùng lần giao hay hai lần giao khác nhau và có quan hệ đính chính hay không. Không chọn kết quả theo nguyên tắc bản nào tới cuối cùng thì thắng.

Nếu cần sửa một khai báo sai, quy trình phải ghi sự kiện điều chỉnh kèm lý do, thẩm quyền và phạm vi ảnh hưởng. Không sửa trực tiếp thời điểm cũ để né cảnh báo trễ hoặc tạo ảnh mới như thể được chụp lúc bàn giao.

## 7. Sản phẩm mẫu: giao một phần, POD tải muộn và COD lệch

### 7.1. Dữ kiện

Một dịch vụ cho phép giao tách theo kiện nguyên vẹn. Đơn `DH-260` có hai kiện thuộc `VD-260`, cùng được đưa vào lần giao `LG-260-1`:

| Kiện | COD được phân bổ theo chính sách mẫu | Kết quả thực tế |
|---|---:|---|
| `K-01` | 420.000 đồng | Người nhận nhận hàng |
| `K-02` | 280.000 đồng | Người nhận từ chối, kiện còn do người giao hàng giữ |
| Tổng | 700.000 đồng | Chỉ bàn giao `K-01` |

Trong ví dụ này, phân bổ trên đã bao gồm các thành phần phải thu và đã được hệ thống phê duyệt; không phát sinh thêm phí khi giao tách. Đây là giả định của ca học tập, không suy rộng cho hợp đồng khác.

Người giao hàng khai báo đã thu 420.000 đồng tiền mặt cho `K-01`. POD của `K-01` được lưu cục bộ nhưng tải lỗi. `K-02` phải đi theo luồng xử lý hàng chưa giao và bàn giao hoàn về điểm được chỉ định, không được ghi như đã nhận lại tại kho khi chưa có quét bàn giao thực tế.

### 7.2. Nhật ký minh họa

Các mốc sau chỉ mô tả tiến trình của ca giả định; hệ thống vẫn phải lưu thời gian xảy ra và thời gian tiếp nhận riêng.

| Mốc | Sự kiện quan sát được | Diễn giải đúng |
|---|---|---|
| T0 | Quét `K-01`, `K-02` tại điểm giao | Chưa đủ chứng minh cả hai kiện đã được nhận |
| T1 | Thiết bị lưu khai báo giao `K-01`, từ chối `K-02`, thu 420.000 đồng; POD lưu cục bộ | Có dữ liệu trên máy, trung tâm có thể chưa biết |
| T2 | Bản khai báo tới trung tâm; tệp chưa tới | `K-01` chờ xác nhận, POD chờ tải; `K-02` vẫn chưa giao |
| T3 | Ứng dụng gửi lại bản khai báo cùng mã sự kiện | Không tăng số kiện đã giao, không tăng tiền khai báo đã thu |
| T4 | POD tải thành công nhưng thiết bị mất phản hồi | Tra cứu trạng thái theo mã, không kết luận tải thất bại chỉ vì mất phản hồi |
| T5 | Thiết bị thử lại; máy chủ xác nhận tệp đã nhận và kiểm tra hợp lệ | Một bộ POD có hiệu lực cho `K-01`; có thể xác nhận kết quả bàn giao |
| T6 | Cuối ca, quỹ nhận 400.000 đồng thay vì 420.000 đồng | Phát sinh thiếu nộp 20.000 đồng; không sửa nghĩa vụ hoặc số khai báo thu để xóa chênh lệch |

### 7.3. Kết quả phải giữ được

- `K-01`: đã xác nhận giao khi POD đạt điều kiện, không phải ngay từ T0.
- `K-02`: chưa giao; vị trí và người giữ hàng tiếp tục được theo dõi qua các lần bàn giao.
- `VD-260` và `DH-260`: không được tổng hợp thành giao đủ; cách ghi “giao một phần” phải phù hợp mô hình trạng thái của doanh nghiệp.
- Khoản 280.000 đồng của `K-02`: chưa thu, không phải thiếu quỹ do người giao hàng đã thu rồi làm mất.
- Khoản 420.000 đồng của `K-01`: khai báo đã thu; sau T6 đã nộp 400.000 đồng và còn chênh 20.000 đồng cần xác minh.
- POD tải muộn không phải căn cứ để thu thêm 420.000 đồng từ người nhận hay tự miễn phần chênh nộp quỹ.

Công thức đối chiếu trong ca này:

```text
Nghĩa vụ thu cho phần đã giao được phép = 420.000
Tiền khai báo đã thu                    = 420.000
Chênh thu so với nghĩa vụ               = 420.000 - 420.000 = 0
Tiền đã nộp quỹ                         = 400.000
Chênh nộp so với tiền khai báo đã thu    = 420.000 - 400.000 = 20.000
```

Hai loại chênh lệch khác nhau cần hai cách điều tra khác nhau. Nếu sau đó xác định khai báo thu sai, việc sửa phải đi qua điều chỉnh có căn cứ và lưu vết; không mặc định kết luận ai giữ 20.000 đồng chỉ từ bảng này.

### 7.4. Đầu ra đặc tả và bàn giao xử lý

Sản phẩm nghiệp vụ cho ca này là bộ quy tắc dưới đây, dùng cùng nhật ký T0–T6 và bảng đối chiếu COD ở trên. Giả định dịch vụ cho phép xác nhận bàn giao độc lập với việc nộp COD, và không có tranh chấp khác tại T5.

| Quy tắc | Điều kiện đầu vào | Kết quả có hiệu lực và việc tiếp theo |
|---|---|---|
| Q1 | T2 nhận khai báo đúng phân công, phạm vi chỉ giao `K-01`, POD còn trên máy | `K-01` khai báo đã giao, chờ xác nhận; điều phối dừng giao lại riêng kiện này và theo dõi việc chờ POD. `K-02` vẫn chưa giao, do người giao hàng giữ |
| Q2 | T3 gửi lại cùng mã sự kiện và cùng nội dung | Trả kết quả đã ghi, giữ một kết quả bàn giao và một khoản khai báo thu 420.000 đồng; chỉ bổ sung nhật ký lần thử |
| Q3 | T4 mất phản hồi sau khi máy chủ nhận tệp | Tra cứu cùng mã POD; chưa xóa bản cục bộ chỉ vì tiến độ tải đủ. T5 trả xác nhận về cùng bản, không sinh POD mới |
| Q4 | T5 tệp đầy đủ, mở được, đúng `LG-260-1` và `K-01`, đáp ứng chính sách | `K-01` được xác nhận giao; vận đơn và đơn chỉ giao một phần. Hồ sơ chờ POD đóng sau khi kiểm tra đạt, không đóng thay hồ sơ COD |
| Q5 | T6 bảng kê thu hộ ghi khai báo thu 420.000 đồng, phiếu nộp quỹ xác nhận 400.000 đồng | Tài chính mở việc xác minh chênh nộp 20.000 đồng, liên kết bảng kê và phiếu nộp; không đổi nghĩa vụ thu hoặc tổng hợp 280.000 đồng chưa thu của `K-02` thành thiếu quỹ |
| Q6 | Thay cho kết quả hợp lệ tại T5, tệp không mở được và bản gốc đã mất | Không áp dụng Q4; bộ phận kiểm soát POD mở ca mất bằng chứng, chỉ tiếp nhận xác minh bổ sung có nguồn và thời điểm thật qua kênh được phép |

Q6 là nhánh ngoại lệ thay thế T5, không cộng vào kết quả thành công của cùng ca. Khi triển khai, mã sự kiện, mã POD, chủ sở hữu, hạn xử lý được duyệt và căn cứ đóng từng việc phải hiện trong hồ sơ; ví dụ không tự đặt một hạn chung thay hợp đồng dịch vụ.

Ba điểm phân tích thiết kế quan trọng:

1. **Giữ phạm vi kiện và lần giao trong mọi quy tắc:** POD của `K-01` không lan sang `K-02`, vì cùng vận đơn không có nghĩa cùng kết quả bàn giao. Việc hoàn `K-02` cần lần bàn giao/quét thực tế riêng.
2. **Phân biệt gửi lại với thay đổi nội dung:** Q2 và Q3 bảo toàn một kết quả có hiệu lực khi mất mạng; nội dung cùng mã mà khác tiền hoặc khác kiện phải mở xung đột, không ghi đè để làm sạch hàng đợi.
3. **Đóng từng nghĩa vụ độc lập:** Q4 đóng phần thiếu POD khi đủ căn cứ, Q5 vẫn mở chênh COD cho tài chính. Nhờ đó không thu tiền khách hai lần, không giữ kiện ở trạng thái chưa giao chỉ vì thiếu nộp quỹ và không che chênh tiền bằng một lần tải thành công.

## 8. Quản lý tồn đọng và trường hợp không thể tải lại

### 8.1. Một ca phải có người chịu trách nhiệm

| Vai trò | Trách nhiệm chính |
|---|---|
| Người giao hàng | Lưu đúng bằng chứng, báo sự cố, giữ thiết bị và bản gốc theo chính sách, không tự tạo chứng từ thay thế |
| Điều phối/điểm giao nhận | Nhận diện ca chờ POD, tránh giao lại sai, kiểm soát kiện còn giữ và tổ chức xử lý ngoại lệ |
| Bộ phận kiểm soát POD | Kiểm tra hồ sơ, nêu rõ thiếu gì, xác nhận hoặc từ chối theo thẩm quyền |
| Tài chính/COD | Theo dõi tiền thu, tiền nộp và chênh lệch độc lập với trạng thái tải tệp |
| Hỗ trợ hệ thống | Phân biệt lỗi lưu, truyền, liên kết và kiểm tra; khôi phục dịch vụ theo quyền, không tự quyết hàng đã giao |
| Quản lý có quyền phê duyệt ngoại lệ | Quyết định hồ sơ thay thế hoặc xử lý mất chứng từ theo chính sách, ghi rõ căn cứ |

Ví dụ quy tắc vận hành nội bộ có thể yêu cầu hệ thống cảnh báo sau một khoảng chờ, điều phối rà soát trước khi kết ca và chuyển cấp khi quá hạn. BA phải chốt khoảng thời gian cụ thể theo dịch vụ, cách tính khi mất kết nối diện rộng, người nhận cảnh báo và thời điểm dừng cảnh báo. Không đặt một con số chung rồi coi là nghĩa vụ hợp đồng.

Hai đồng hồ cần theo dõi riêng:

1. Thời gian từ lúc khai báo bàn giao tới lúc máy chủ nhận khai báo.
2. Thời gian từ lúc bàn giao được khai báo tới lúc POD đủ điều kiện.

Nếu doanh nghiệp chỉ theo dõi từ lúc máy chủ nhận, một ca ngoại tuyến lâu có thể nhìn như vừa mới phát sinh. Nếu đồng hồ thiết bị đáng nghi, hiển thị chất lượng dữ liệu và mở xác minh thay vì tự tính chính xác giả tạo.

### 8.2. Khi bằng chứng không còn

Mất thiết bị, gỡ ứng dụng hoặc tệp hỏng không còn bản gốc là ca **mất bằng chứng**, không còn là ca chờ tải bình thường. Luồng xử lý cần:

1. Khóa việc tự đóng hồ sơ và giữ nguyên dấu vết đã có.
2. Ghi nhận thời điểm phát hiện, phạm vi kiện và dữ liệu nào còn lại.
3. Kiểm tra các nguồn hợp lệ sẵn có: bản đã nhận trên máy chủ, nhật ký phân công, nhật ký quét, kết quả xác thực, hồ sơ thu tiền và bàn giao liên quan.
4. Nếu cần liên hệ người nhận, giao đúng bộ phận qua kênh được phép; chỉ thu xác nhận bổ sung theo chính sách.
5. Người có thẩm quyền quyết định có chấp nhận bằng chứng bổ sung, giữ tranh chấp hay áp dụng xử lý trách nhiệm. Ghi rõ đây là xác minh/bổ sung sau sự kiện.

Không dựng lại ảnh, sao chữ ký, mượn POD của kiện khác, sửa thời gian hoặc bắt người nhận ký lùi ngày. Một xác nhận bổ sung hợp lệ phải có thời điểm và nguồn thật, không được trình bày là bản gốc tại lần bàn giao. Nếu không đủ chứng cứ, giữ kết quả “chưa đủ căn cứ xác nhận” theo quy trình, không buộc hệ thống chọn thành công chỉ để đóng tồn.

## 9. Bảo vệ bằng chứng và giới hạn sử dụng

POD có thể chứa tên, địa chỉ, chữ ký và hình ảnh cá nhân. Khả năng làm việc ngoại tuyến không loại bỏ yêu cầu bảo vệ dữ liệu.

Các yêu cầu cần đưa vào phạm vi nghiệm thu:

- Chỉ người có nhiệm vụ và quyền phù hợp được xem tệp; quyền xem trạng thái không đồng nghĩa quyền xem toàn bộ ảnh/chữ ký.
- Lưu tệp cục bộ trong vùng được bảo vệ theo chính sách, hạn chế sao chép ra thư viện ảnh hoặc ứng dụng cá nhân.
- Không gửi POD qua nhóm chat tự phát, thư cá nhân hoặc kênh lưu trữ chưa được phê duyệt để “tải hộ”. Kênh thay thế, nếu có, phải được phê duyệt cả về người nhận, dữ liệu và truy vết.
- Nhật ký kỹ thuật chỉ chứa dữ liệu cần chẩn đoán, không mặc định lưu ảnh, chữ ký, mã xác thực hoặc thông tin thanh toán nhạy cảm.
- Thời hạn lưu trên thiết bị và máy chủ phải được chốt riêng. Xóa bản cục bộ sau xác nhận đúng điều kiện, không xóa cả chứng cứ còn phải lưu để xử lý khiếu nại.
- Việc bổ sung, sửa liên kết hoặc thay phiên bản POD phải lưu ai làm, lý do và bản nào có hiệu lực. Cơ chế kiểm toán cũng phải có kiểm soát truy cập và thời hạn lưu phù hợp.
- Khi mất thiết bị, chuyển ngay sang quy trình bảo vệ tài khoản/dữ liệu được phép, đồng thời mở ca thiếu POD; không chỉ coi đó là lỗi vận hành của một chuyến giao.

BA cần phân biệt quyền sử dụng bằng chứng để thực hiện giao nhận với việc tái sử dụng cho mục đích khác. Một ảnh hợp lệ cho POD không mặc định được phép đưa vào tài liệu đào tạo, báo cáo công khai hoặc thử nghiệm ngoài phạm vi đã cho phép.

## 10. Tiêu chí nghiệm thu theo tình huống

Các tiêu chí sau tập trung vào kết quả nghiệp vụ có thể quan sát, không chỉ kiểm tra nút tải tệp hoạt động.

| Mã | Tình huống kiểm thử | Kết quả cần đạt |
|---|---|---|
| AC-01 | Mất mạng sau khi bàn giao, bản ghi và POD đã lưu cục bộ thành công | Thiết bị thể hiện chưa đồng bộ; dữ liệu còn sau khi khởi động lại ứng dụng theo phạm vi hỗ trợ |
| AC-02 | Không đủ bộ nhớ để lưu POD | Hiển thị lỗi lưu, không báo như đã lưu an toàn hoặc đã có POD trên máy chủ |
| AC-03 | Khai báo đã giao tới trung tâm trước tệp | Điều phối thấy đúng phạm vi chờ xác nhận; không tự giao lại kiện đã được khai báo bàn giao |
| AC-04 | Gửi lại cùng sự kiện nhiều lần | Chỉ có một kết quả có hiệu lực, một nghĩa vụ/khoản thu tương ứng; có thể truy vết các lần thử |
| AC-05 | Cùng mã sự kiện nhưng nội dung kiện hoặc số tiền khác | Bị phát hiện là xung đột; không âm thầm ghi đè |
| AC-06 | Tệp đã nhận nhưng mất phản hồi; thiết bị tải lại | Thiết bị và trung tâm đối chiếu về cùng một bản, không tạo bộ POD hoặc công giao trùng |
| AC-07 | POD tới trước khai báo bàn giao | Giữ chờ liên kết hoặc xử lý theo quy tắc được duyệt; không tự xác nhận kiện từ tên tệp |
| AC-08 | Sự kiện đang đi giao cũ tới sau khai báo đã giao | Nhật ký giữ được sự kiện cũ nhưng trạng thái hiệu lực không bị lùi |
| AC-09 | Giao `K-01`, từ chối `K-02` | POD và trạng thái chỉ áp dụng cho phần đúng; toàn đơn không được xác nhận giao đủ |
| AC-10 | POD hợp lệ, tiền nộp thấp hơn tiền khai báo thu | Hồ sơ bàn giao và ca lệch COD thể hiện độc lập; không sửa tiền hoặc xóa lệch tự động |
| AC-11 | Tải được tệp nhưng tệp hỏng/sai lần giao | Không xác nhận giao chỉ dựa vào phản hồi tải thành công; có lý do cần bổ sung/xác minh |
| AC-12 | Thiết bị đã có POD nhưng người thực hiện bị đổi tuyến trong lúc ngoại tuyến | Không bỏ dữ liệu; kiểm tra quyền và quan hệ phân công theo thời điểm trước khi áp dụng kết quả |
| AC-13 | Đồng hồ thiết bị sai hoặc sự kiện tới trễ | Giữ các thời điểm riêng, đánh dấu bất thường, không chấm đúng hạn hay sắp lại lịch sử chỉ theo một mốc |
| AC-14 | Bản gốc mất trước khi tải, không có bản máy chủ | Chuyển ca mất bằng chứng có người phụ trách; không chờ thử lại vô hạn |
| AC-15 | Người không có quyền mở POD | Không xem được dữ liệu ngoài quyền; nhật ký hỗ trợ không làm lộ tệp hoặc mã bí mật |
| AC-16 | Khách phản ánh chưa nhận trước khi POD tải xong | Hồ sơ đi vào luồng xác minh; POD tải thành công sau đó không tự xóa tranh chấp |

Đối với mỗi tiêu chí, BA cần xác định màn hình hoặc dữ liệu kiểm chứng, vai trò quan sát, điều kiện trước và tác động lên các hệ thống nhận trạng thái. Cùng một nhãn ở ứng dụng giao hàng và màn hình chăm sóc khách hàng phải có cùng ý nghĩa hoặc được diễn giải rõ, tránh bên ngoài thông báo “đã hoàn tất” trong khi nội bộ mới nhận khai báo.

## 11. Những quyết định BA phải chốt trước khi triển khai

Một đặc tả tốt không dừng ở câu “có mạng thì tự tải lại”. Nó cần chốt được:

- Thế nào là đã bàn giao, thế nào là mới có khai báo và điều kiện nào tạo xác nhận chính thức cho từng dịch vụ.
- Khi nào một ca thiếu POD chặn giao lại, chặn đóng hồ sơ, chặn quyết toán hoặc chỉ tạo cảnh báo; mỗi quyết định tác động lên đối tượng nào.
- Hình thức POD nào được phép ngoại tuyến, phương thức thay thế nào được duyệt và ai được phê duyệt ngoại lệ.
- Giao một phần được phép ở cấp kiện hay cấp hàng, cách phân bổ COD và cách giữ trách nhiệm đối với phần chưa giao.
- Quy tắc nhận trùng, sự kiện sai thứ tự, đổi người phụ trách, đồng hồ sai và dữ liệu sửa sau sự kiện.
- Mốc tính thời hạn hoàn thiện POD, tuyến chuyển cấp, người chịu trách nhiệm và cách xử lý khi không còn bản gốc.
- Điều kiện lưu giữ/xóa dữ liệu và quyền xem bằng chứng tại từng nơi.
- Cách tính chỉ số vận hành: tỷ lệ ca chờ POD, số ca quá hạn, số ca mất bản gốc, thời gian hoàn thiện và số tiền COD đang lệch. Mỗi chỉ số phải có mẫu số, phạm vi và mốc thời gian rõ ràng; số lần thử tải không được bị đếm thành số lần giao.

Kết quả cần đạt là một chuỗi trách nhiệm có thể kiểm chứng: kiện nào đã được khai báo bàn giao, ở lần giao nào, bằng chứng đang ở đâu, ai phải xử lý tiếp và tiền thu hộ đang ở bước nào. Nhờ vậy, lỗi kết nối không biến thành giao lặp, quyết toán sai hoặc một hồ sơ “hoàn tất” không đủ căn cứ.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Tải POD thất bại thì chuyển kiện về “chưa giao” và tự điều giao lại | Gộp trạng thái truyền tệp với bàn giao vật lý; có thể giao lại hàng không còn trên xe | Khi trung tâm có khai báo hợp lệ, hiển thị “khai báo đã giao, chờ xác nhận”, dừng giao lại đúng phạm vi và giao việc theo dõi POD |
| Thanh tiến độ 100% thì xóa bản trên máy | Nhầm đã gửi byte với máy chủ đã giữ và liên kết đúng hồ sơ; mất phản hồi có thể làm mất bản duy nhất | Tra cứu mã POD, kiểm tra xác nhận nhận đủ/liên kết và điều kiện lưu giữ đã duyệt trước khi xóa cục bộ |
| Mỗi lần gửi lại tạo một kết quả giao và một khoản thu mới | Thiếu chống trùng ở cấp sự kiện và nghĩa vụ; làm sai công giao, doanh thu và COD | Cùng mã/cùng nội dung trả kết quả cũ; kiểm tra thêm cùng lần giao, kiện và nghĩa vụ để đổi mã không làm phát sinh khoản thu trùng |
| Bản cập nhật tới cuối cùng luôn thắng | Đồng nhất thứ tự nhận với thứ tự nghiệp vụ; sự kiện đang đi giao cũ kéo lùi kết quả | Lưu thời điểm sự kiện/tiếp nhận và quan hệ sự kiện; giữ nhật ký đến muộn nhưng không hạ trạng thái nếu không có điều chỉnh được phép |
| Một ảnh của kiện giao được xác nhận toàn vận đơn | Không lưu phạm vi POD; che mất kiện từ chối và trách nhiệm hoàn | Gắn POD với lần giao và tập kiện thực nhận; chỉ tổng hợp giao đủ khi mọi phần bắt buộc đã đáp ứng điều kiện |
| Lấy COD toàn vận đơn trừ tiền nộp để kết luận thiếu quỹ | Trộn tiền chưa phát sinh thu của kiện chưa giao với tiền đã khai báo thu; tạo sai trách nhiệm tiền | Đối chiếu riêng nghĩa vụ phần giao với tiền khai báo thu, rồi tiền khai báo thu với tiền nộp; giữ phiên bản phân bổ và bảng kê |
| Xin ảnh qua chat cá nhân, mượn chữ ký hoặc dựng lại chứng từ khi mất bản gốc | Muốn đóng tồn nhanh nhưng làm lộ dữ liệu hoặc tạo căn cứ sai | Mở ca mất bằng chứng; người có quyền xác minh nguồn hợp lệ, ghi rõ xác nhận bổ sung sau sự kiện và chỉ dùng kênh được phê duyệt |

## Bài thực hành

Các bài dưới đây là bốn ca độc lập, chỉ dùng dữ kiện của từng bài. Mã và số tiền là dữ liệu học tập, không phải hồ sơ khách hàng thật.

### Bài 1. Nhận diện hồ sơ chờ POD

`LG-901` chỉ giao kiện `K-901`, không thu COD. Thiết bị đã lưu bền vững bản khai báo và POD theo phương thức ngoại tuyến được phép. Trung tâm đã nhận bản khai báo đúng phân công, chưa nhận tệp. Không có tranh chấp.

Yêu cầu: ghi trạng thái hiệu lực tại trung tâm cho lần giao, POD và COD; nêu việc điều phối được làm để tránh giao lại, cùng điều kiện còn thiếu để xác nhận giao. Không coi dữ liệu chỉ có trên máy là đã được máy chủ kiểm tra.

### Bài 2. Khôi phục khi gửi trùng và nhận sai thứ tự

`LG-902` chỉ giao `K-902`, nghĩa vụ COD đã duyệt là 180.000 đồng. Theo thứ tự trung tâm nhận: (a) tệp `P-902` tới trước khai báo; (b) sự kiện `E-902` khai báo đã giao và thu tiền mặt 180.000 đồng, đúng phân công; (c) gửi lại `E-902` cùng nội dung; (d) sự kiện “đang đi giao” cũ thuộc lần giao này; (e) một bản dùng lại mã `E-902` nhưng sửa tiền thành 200.000 đồng. Tệp đầy đủ nhưng còn chờ kiểm tra nội dung và liên kết.

Yêu cầu: lập năm dòng xử lý tương ứng a–e; cho biết trạng thái sau cùng và số tiền khai báo thu có hiệu lực. Nêu vì sao không được tự xác nhận giao hoặc ghi nhận thêm 20.000 đồng.

### Bài 3. Mất bản gốc trước khi tải

`LG-903` chỉ giao `K-903`, không thu COD. Trung tâm đã nhận khai báo đã giao và nhật ký quét đúng kiện; chưa nhận POD bắt buộc. Thiết bị bị mất, không có bản sao được phép nào tìm thấy. Một đồng nghiệp đề nghị dùng POD của lần giao khác hoặc gửi ảnh khách hàng qua nhóm chat cá nhân để đóng ca. Chưa có căn cứ độc lập đủ xác nhận giao.

Yêu cầu: thiết kế bốn bước xử lý có người phụ trách và đầu ra cho mỗi bước. Chỉ rõ trạng thái không được tự chuyển, cách bảo vệ dữ liệu và điều kiện nếu sau này có xác nhận bổ sung hợp lệ. Không cần liên hệ người nhận trong bài tập.

### Bài 4. Tổng hợp giao một phần và đối chiếu COD

Vận đơn `VD-815` có hai kiện `A` và `B`. Dịch vụ cho phép giao tách từng kiện nguyên vẹn. COD đã phân bổ hợp lệ: `A` là 300.000 đồng, `B` là 200.000 đồng; không có khoản phí bổ sung trong ca này.

Người nhận nhận `A`, từ chối `B`. Người giao hàng khai báo thu đủ 300.000 đồng, lưu được POD của `A` trên thiết bị. Trung tâm nhận bản khai báo hai lần với cùng mã, sau đó nhận một sự kiện “đang đi giao” cũ. POD đã lên máy chủ nhưng phản hồi về thiết bị bị mất. Cuối ca quỹ chỉ nhận 290.000 đồng. Chưa có phản ánh của khách và POD chưa được kiểm tra tính hợp lệ.

Yêu cầu trả lời đủ năm ý:

- **4a.** Phạm vi giao nào đang chờ xác nhận, trạng thái của phần còn lại và điều gì chưa được phép kết luận về toàn vận đơn?
- **4b.** Máy chủ phải xử lý bản khai báo lặp và sự kiện đến muộn thế nào?
- **4c.** Vì sao chưa nên xóa POD cục bộ ngay khi thiết bị hiển thị tải đạt 100%?
- **4d.** Phần chênh COD nào cần xác minh? Có được lấy tổng COD 500.000 đồng trừ tiền nộp để kết luận thiếu quỹ không?
- **4e.** Cần thêm điều kiện gì trước khi xác nhận giao cho `A`?

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

1. **Bài 1:** Lần giao ở mức khai báo đã giao, chờ xác nhận; POD chờ tải từ thiết bị, trung tâm chưa nhận; COD không áp dụng. Điều phối dừng giao lại `K-901` và theo dõi việc hoàn thiện POD có chủ xử lý. Chỉ xét xác nhận khi tệp đầy đủ, đúng lần giao/kiện, hợp lệ và các điều kiện dịch vụ đạt. Khai báo có ích để tránh giao lặp nhưng chưa thay thế POD bắt buộc.

2. **Bài 2:**

   | Mốc | Xử lý cần có |
   |---|---|
   | a | Giữ `P-902` chờ liên kết, không suy ra giao thành công chỉ từ tệp |
   | b | Ghi một khai báo đã giao, thu 180.000 đồng; đối chiếu với `P-902`, giữ chờ kiểm tra trước khi xác nhận |
   | c | Trả kết quả `E-902` đã có, không cộng thêm khoản thu hoặc kết quả giao |
   | d | Giữ sự kiện cũ trong nhật ký, không kéo trạng thái về đang đi giao |
   | e | Chặn bản khác nội dung dùng cùng mã, mở xung đột cho người có quyền xử lý; không ghi đè 180.000 đồng |

   Sau cùng vẫn chưa xác nhận giao; hồ sơ chờ kiểm tra POD và có xung đột cần xác minh. Bản khai báo đã tiếp nhận giữ 180.000 đồng, không trở thành số đã đối soát. Chưa có căn cứ thay đổi hợp lệ nên không cộng thêm 20.000 đồng hoặc coi số tiền 200.000 đồng là kết quả mới.

3. **Bài 3:**

   | Bước | Người phụ trách | Đầu ra kiểm chứng |
   |---|---|---|
   | 1 | Điều phối | Mở ca mất bằng chứng gắn `LG-903`/`K-903`, giữ khai báo chờ xác minh, không tự chuyển đã xác nhận giao hoặc giao thất bại |
   | 2 | Hỗ trợ có quyền và bộ phận bảo vệ dữ liệu theo quy trình | Bảo vệ tài khoản/thiết bị theo phương án được phép, hạn chế truy cập; ghi kết quả tra cứu máy chủ và xác nhận chưa tìm thấy bản gốc |
   | 3 | Kiểm soát POD | Lập danh sách dữ kiện còn lại và phần thiếu; từ chối POD của lần giao khác, không đưa ảnh vào chat cá nhân; giữ nhật ký gốc để truy vết |
   | 4 | Người có thẩm quyền phê duyệt ngoại lệ | Quyết định có căn cứ về việc tiếp tục xác minh hoặc chấp nhận bổ sung theo chính sách; ghi nguồn, thời điểm thật, phạm vi và lý do. Với dữ kiện hiện tại vẫn chưa đủ căn cứ xác nhận |

   Nhật ký quét không thay được POD bắt buộc. Nếu sau này có bổ sung hợp lệ, đó phải là xác nhận sau sự kiện, liên kết rõ hồ sơ này qua kênh được phép, không giả làm ảnh/chữ ký gốc lúc giao.

4. **Bài 4:**
   - **4a.** `A` ở mức khai báo đã giao, chờ xác nhận; `B` chưa giao, phải theo dõi người giữ và lần bàn giao tiếp theo. Không được kết luận toàn vận đơn giao đủ vì chỉ `A` được người nhận nhận.
   - **4b.** Khai báo cùng mã/cùng nội dung chỉ có một kết quả có hiệu lực, không sinh thêm khoản thu. Sự kiện đang đi giao cũ được lưu nguồn gốc nhưng không kéo lùi trạng thái, vì thời điểm nhận không quyết định thứ tự nghiệp vụ.
   - **4c.** Cần xác nhận máy chủ đã giữ bản đầy đủ, liên kết đúng và đạt điều kiện lưu giữ/xóa đã thống nhất; thanh tiến độ không chứng minh các điều kiện này. Tra cứu cùng mã POD giúp giải quyết trường hợp mất phản hồi mà không mất bản còn cần giữ.
   - **4d.** Nghĩa vụ phần giao là 300.000 đồng, khai báo thu 300.000 đồng nên chênh thu khai báo bằng 0; đã nộp 290.000 đồng nên chênh nộp là 10.000 đồng cần xác minh. Không lấy 500.000 − 290.000 = 210.000 đồng làm thiếu quỹ, vì 200.000 đồng của `B` chưa thu không phải tiền đã thu nhưng chưa nộp.
   - **4e.** Kiểm tra POD đầy đủ, hợp lệ, đúng lần giao và phạm vi `A`, cùng các điều kiện xác nhận đã duyệt. Nếu có mâu thuẫn thì chuyển xác minh; tệp tải xong chưa chứng minh bàn giao hợp lệ. Lệch nộp COD tiếp tục được xử lý riêng, không bị xóa bởi việc POD đạt.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hệ thống cần ba mốc: thời điểm sự kiện trên thiết bị, thời điểm trung tâm nhận và thời điểm kiểm tra POD đạt?
2. Mã kiểm tra nội dung tệp có chứng minh đúng người đã nhận hàng không? Vì sao?
3. POD hợp lệ vừa được tải muộn có tự đóng phản ánh “chưa nhận hàng” đang xử lý không?
4. Vì sao quyền xem danh sách ca chờ POD không đồng nghĩa quyền mở ảnh hoặc chữ ký trong ca đó?
5. Một phương thức xác thực bắt buộc kiểm tra trực tuyến có thể tự coi là thành công khi người giao hàng nhập mã lúc mất mạng không?
6. Chỉ số “số lần thử tải” khác “số lần giao” thế nào và việc dùng lẫn chúng làm sai đánh giá gì?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Ba mốc thể hiện lúc được khai báo xảy ra, lúc trung tâm biết và lúc hồ sơ đủ điều kiện. Chúng hỗ trợ tách trễ đồng bộ với trễ hoàn thiện hồ sơ; đồng hồ thiết bị còn phải được kiểm tra chất lượng nên không dùng một mốc duy nhất để kết luận đúng hạn.
2. Không. Nó giúp đối chiếu nội dung có thay đổi/hỏng so với bản tham chiếu, không chứng minh ảnh đúng sự kiện hay người ký có quyền nhận. Vẫn phải kiểm tra phạm vi và điều kiện POD.
3. Không. Luồng tranh chấp có căn cứ đóng và người chịu trách nhiệm riêng; tải xong chỉ bổ sung dữ liệu cho việc xác minh, không phủ nhận tự động phản ánh của người nhận.
4. Điều phối có thể cần biết tuổi hồ sơ và người phụ trách mà không cần toàn bộ dữ liệu cá nhân. Tách quyền theo nhiệm vụ giúp xử lý tồn đọng mà không mở rộng người xem ảnh/chữ ký quá mức cần thiết.
5. Không. Mã nhập chưa được máy chủ kiểm tra không phải xác thực thành công; cần giữ chờ hoặc sử dụng phương thức thay thế đã phê duyệt. Không tự hạ yêu cầu dịch vụ để đóng hồ sơ ngoại tuyến.
6. Một lần giao có thể có nhiều lần thử tải do mạng yếu, còn một lần thử tải không tạo bàn giao mới. Dùng lẫn sẽ thổi phồng sản lượng giao hoặc đánh giá sai tỷ lệ lỗi, nên phải chốt đối tượng đếm và mẫu số riêng.

</details>

## Checklist nghiệm thu

- [ ] Mỗi hồ sơ gắn đúng mã lần giao và phạm vi kiện; POD của kiện giao không xác nhận kiện từ chối.
- [ ] Thiết bị hiển thị tách “đã lưu cục bộ” với “máy chủ đã nhận”; thử khởi động lại không làm mất hàng đợi trong phạm vi hỗ trợ.
- [ ] Ca thiếu bộ nhớ hoặc lưu cục bộ lỗi không được thông báo đã lưu an toàn.
- [ ] Trung tâm nhận khai báo trước tệp thì điều phối nhìn thấy việc chờ POD và không tự giao lại đúng phần đã khai báo bàn giao.
- [ ] Gửi trùng, quét trùng hoặc mất phản hồi tải không tăng kết quả giao, bộ POD, công giao hay khoản thu COD có hiệu lực.
- [ ] Cùng mã sự kiện nhưng khác kiện/số tiền bị chặn xung đột; mọi điều chỉnh phải có lý do và người có quyền.
- [ ] POD tới trước khai báo được giữ chờ liên kết; sự kiện cũ tới muộn không tự kéo lùi trạng thái.
- [ ] Máy chủ kiểm tra đủ tệp, đúng liên kết và hợp lệ trước khi xác nhận; mất phản hồi có đường tra cứu trước khi xóa cục bộ.
- [ ] Bảng kê COD tách nghĩa vụ phần thực giao, tiền khai báo thu, tiền nộp và từng loại chênh; không thu khách lần hai do POD trễ.
- [ ] Ca mất bản gốc có chủ xử lý, hạn được phê duyệt và kết quả xác minh; không thử lại vô hạn hoặc dựng chứng từ thay thế.
- [ ] Quyền xem ảnh/chữ ký, kênh bổ sung và thời hạn lưu/xóa được kiểm thử; nhật ký không chứa mã xác thực thô hay tệp riêng tư ngoài phạm vi.
- [ ] POD hoàn thiện muộn không tự xóa tranh chấp hay lệch COD; các việc mở chỉ đóng khi đạt đúng căn cứ đã thống nhất.

## Tài liệu tham khảo

- [GS1 — EPCIS](https://www.gs1.org/standards/epcis): Tra cứu mô hình dữ liệu sự kiện truy xuất và quan hệ đối tượng, thời gian, ngữ cảnh để đặc tả nhật ký bàn giao/liên kết POD. EPCIS không tự thay thế chính sách chấp nhận POD của dịch vụ.
- [IETF — RFC 9110, mục 9.2.2 về tính lũy đẳng](https://www.rfc-editor.org/rfc/rfc9110#section-9.2.2): Tra cứu nguyên tắc tác động không tăng khi thực hiện lặp. Dùng để thảo luận yêu cầu gửi lại không tạo giao hoặc thu tiền trùng; vẫn phải có quy tắc chống trùng ở cấp nghĩa vụ logistics.
- [OWASP — Mobile Application Security Verification Standard](https://mas.owasp.org/MASVS/): Tra cứu nhóm kiểm soát lưu trữ, quyền riêng tư và bảo vệ dữ liệu trên thiết bị khi POD phải giữ ngoại tuyến; chuyển thành điều kiện kiểm thử theo phương án bảo mật được phê duyệt, không dùng thay quy trình giao nhận.
