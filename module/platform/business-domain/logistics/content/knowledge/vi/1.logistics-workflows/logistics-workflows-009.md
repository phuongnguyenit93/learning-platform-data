# Phạm vi nghiệp vụ thay đổi theo loại hàng và mô hình dịch vụ

> **Trọng tâm bài học:** Chuyển đặc tính của từng kiện và cam kết dịch vụ thành công đoạn, dữ liệu, quyền quyết định và bằng chứng nghiệm thu cụ thể. **Nguyên tắc cốt lõi:** Chỉ xác nhận phần việc nằm trong cấu hình đã được chấp thuận và được bằng chứng hỗ trợ; thay đổi dịch vụ không được xóa lịch sử nhận giữ, giao hàng hoặc COD đã phát sinh.

## Mục tiêu học tập

- Phân biệt điều kiện nhận gửi, lựa chọn dịch vụ, chuyển nhận giữ và kết quả giao để không gộp chúng vào một trạng thái.
- Lập ma trận tương thích hàng–dịch vụ với ba kết quả chấp nhận, chờ xác minh và không phù hợp.
- Xác định công đoạn, dữ kiện và bằng chứng phải thay đổi khi cùng một đơn chứa các kiện có yêu cầu xử lý khác nhau.
- Thiết kế quyết định đổi dịch vụ có phạm vi và thời điểm hiệu lực, bảo toàn liên kết đơn hàng–kiện–vận đơn–lần giao.
- Kiểm chứng kết quả từng kiện và COD khi giao một phần, gửi trùng, cập nhật sai thứ tự hoặc phát hiện điều kiện mới sau nhận giữ.

Hai yêu cầu cùng ghi “giao một đơn đến khách” có thể dẫn đến hai luồng vận hành rất khác nhau. Một kiện sách được nhận theo dịch vụ tiêu chuẩn; một kiện dễ vỡ cần bằng chứng tình trạng bao bì tại bàn giao; một kiện cồng kềnh có thể cần xác nhận khả năng tiếp cận điểm nhận và lịch hẹn. Phạm vi nghiệp vụ không chỉ thay đổi ở cước phí mà còn ở **điều kiện nhận hàng, công đoạn phải làm, dữ liệu phải ghi, người được quyết định và bằng chứng để nghiệm thu**.

Bài học tập trung vào phân tích nghiệp vụ logistics. Các cấu hình dịch vụ, mã hàng, số tiền và quy tắc trong ví dụ là giả định học tập, không phải điều kiện nhận gửi, tiêu chuẩn an toàn hay quy định pháp luật áp dụng chung. Với nhóm hàng chịu quản lý chuyên ngành, người phân tích phải lấy điều kiện đã được bộ phận có thẩm quyền xác nhận, không tự suy ra rằng một nhãn dịch vụ cho phép vận chuyển.

## 1. Xác định phạm vi bằng tổ hợp hàng hóa, dịch vụ và bối cảnh

Chỉ biết tên mặt hàng chưa đủ để quyết định luồng. Cũng không thể lấy tên gói “nhanh”, “tiêu chuẩn” hoặc “đặc biệt” làm một bộ quy tắc hoàn chỉnh. Phạm vi thực tế được xác định bởi một tổ hợp:

- **Thuộc tính hàng và đơn vị xử lý:** loại hàng, hình thức đóng gói, trọng lượng/kích thước đã xác minh, tính dễ vỡ, yêu cầu điều kiện bảo quản, số kiện và quan hệ kiện chứa.
- **Cam kết dịch vụ:** nhận tại đâu, giao cho ai, có hẹn hay không, có cho giao một phần không, ai thu tiền, ai xử lý phần không giao được.
- **Bối cảnh mạng:** tuyến có phục vụ điểm đến, cơ sở có chức năng phù hợp, đối tác có được nhận nhóm hàng và công đoạn đó hay không.
- **Điều kiện đã thỏa thuận:** hồ sơ nhận gửi, bằng chứng, phân quyền quyết định, thời điểm hiệu lực và các giới hạn của dịch vụ.

Một cách diễn đạt yêu cầu có thể kiểm chứng là:

> Với nhóm hàng X, trên phạm vi tuyến Y, theo phiên bản dịch vụ Z, công đoạn C chỉ được hoàn thành khi bên A ghi nhận bằng chứng E cho đúng các kiện được chấp nhận; nếu thiếu điều kiện F thì chuyển sang trạng thái chờ xử lý do bên B phụ trách.

“Chờ xử lý” cũng cần lý do cụ thể. Thiếu dữ liệu kích thước khác với ngoài vùng phục vụ; thiếu bằng chứng bàn giao khác với nghi ngờ hư hỏng. Dồn tất cả vào một nhãn “hàng đặc biệt” sẽ khiến nhân viên không biết hành động tiếp theo.

### Phân biệt bốn câu hỏi dễ bị gộp

| Câu hỏi | Ý nghĩa nghiệp vụ | Ví dụ kết quả |
|---|---|---|
| Có được tiếp nhận không? | Kiểm tra điều kiện nhận gửi và khả năng cung cấp dịch vụ | Chấp nhận, từ chối, hoặc cần xác minh thêm |
| Tiếp nhận bằng dịch vụ nào? | Chọn luồng và cam kết tương thích | Tiêu chuẩn hoặc giao hẹn có xử lý đặc biệt |
| Ai đang nhận giữ hàng? | Xác nhận chuyển giao thực tế trong chuỗi | Kho A đã nhận riêng K-02, chưa nhận K-03 |
| Đã hoàn thành phần việc chưa? | Kiểm tra kết quả và bằng chứng của công đoạn | Đã giao K-02; COD còn chờ đối soát |

Một vận đơn được tạo thành công mới trả lời một phần về hồ sơ yêu cầu. Nó không tự chứng minh hàng đủ điều kiện, đã được lấy, hay đã được bên nhận chấp nhận.

## 2. Loại hàng thay đổi những gì trong luồng

Cần chuyển đặc tính hàng hóa thành **điều kiện vận hành quan sát được**, thay vì chỉ thêm một ô phân loại. Bảng sau là khung phân tích, không phải bảng chấp nhận hàng của một hãng cụ thể.

| Đặc tính cần xác minh | Câu hỏi làm thay đổi phạm vi | Dữ liệu hoặc bằng chứng cần làm rõ | Hệ quả đối với luồng |
|---|---|---|---|
| Kích thước/trọng lượng ảnh hưởng khả năng xử lý | Điểm nhận, tuyến, thiết bị và phương tiện có đáp ứng không? | Kết quả đo, đơn vị đo, người xác nhận, phiên bản giới hạn dịch vụ | Chưa đủ dữ kiện thì chưa xác nhận dịch vụ; sai lệch tại kho phải có nhánh đánh giá lại |
| Dễ vỡ hoặc nhạy cảm với va đập | Ai kiểm tra bao bì và tình trạng ngoài khi nhận/bàn giao? | Ảnh theo quy trình, ghi nhận tình trạng, bên chấp nhận và ngoại lệ | Có điểm kiểm soát tại các lần bàn giao; bao bì bất thường không bị bỏ qua chỉ vì đã có nhãn |
| Cần duy trì điều kiện bảo quản | Điều kiện nào được duyệt, ở công đoạn nào và ai theo dõi? | Thông số và cách xác nhận do chủ quy trình/chuyên gia phê duyệt, sự kiện mất dữ liệu hoặc vượt điều kiện | Tách luồng đáp ứng điều kiện, chờ đánh giá khi có sai lệch; không tự kết luận hàng vẫn đạt |
| Giá trị khai báo hoặc yêu cầu bảo vệ cao | Có hạn chế bên nhận giữ hoặc phương thức bàn giao không? | Hồ sơ khai báo, phạm vi được phép, xác nhận bàn giao theo dịch vụ | Không tự chuyển cho đối tác không có quyền; cần quy tắc xử lý thiếu hồ sơ |
| Nhiều kiện, nhiều đơn vị chứa | Có được tách kiện, mở đơn vị chứa hoặc giao từng phần không? | Quan hệ kiện–đơn vị chứa, danh sách đối chiếu, mức kiểm đếm | Bàn giao một pallet/túi không mặc nhiên xác nhận đã kiểm từng kiện con |
| Hàng có điều kiện nhận gửi chuyên ngành | Những điều kiện nào phải được người có thẩm quyền xác nhận trước? | Danh mục và hồ sơ áp dụng do đầu mối tuân thủ xác nhận cho đúng tuyến/mô hình | Có cổng xác nhận điều kiện; ngoài phạm vi thì không tự nhận và chờ bổ sung sau |

Một trường “cần bảo quản đặc biệt = có” chưa đủ để vận hành. Người phân tích cần làm rõ tiêu chí kiểm, vị trí áp dụng, bằng chứng, người xử lý sai lệch và điều kiện cho phép tiếp tục. Tuy nhiên, không tự đặt ngưỡng kỹ thuật hoặc kết luận chuyên môn về chất lượng hàng nếu chưa có căn cứ được duyệt.

### Không đánh đồng tên thương mại với thuộc tính đã xác minh

Một sản phẩm có thể được đóng theo nhiều cách. Ba sản phẩm đóng thành một kiện không tạo ra ba lần bàn giao kiện; hai kiện ghép lên một pallet không làm mất hai định danh kiện gốc. Tên danh mục bán hàng “đồ gia dụng” cũng không đủ để suy ra toàn bộ hàng trong đó đều đi được cùng một dịch vụ.

Cần ghi rõ nguồn và mức tin cậy của dữ liệu: người gửi khai báo, hệ thống sản phẩm cung cấp, nhân viên đo lại, hay đối tác xác nhận. Nếu dữ liệu tại điểm nhận khác khai báo, luồng phải biết **ai được xác nhận lại, có cần chấp thuận đổi dịch vụ/cước không và hàng đang do ai giữ trong lúc chờ**.

## 3. Mô hình dịch vụ làm thay đổi điểm bắt đầu và điểm kết thúc

Mô hình dịch vụ xác định kết quả cần bàn giao cho khách hàng và ranh giới phần việc của từng bên. Cùng một kiện có thể phù hợp với nhiều mô hình, nhưng không được tự động coi chúng tương đương.

| Mô hình hoặc lựa chọn dịch vụ | Điểm cần phân tích riêng | Bằng chứng hoàn thành công đoạn | Điều chưa được tự suy ra |
|---|---|---|---|
| Nhận tại địa chỉ người gửi | Điều kiện đến lấy, kiểm nhận thực tế, trường hợp không lấy đủ | Xác nhận nhận đúng phạm vi kiện | Có yêu cầu lấy hàng nghĩa là đã nhận giữ |
| Người gửi mang đến điểm nhận | Cơ sở có nhận nhóm hàng/dịch vụ này không, thời điểm chấp nhận | Phiếu hoặc sự kiện chấp nhận kiện tại điểm | Mọi bưu cục đều có cùng chức năng |
| Giao tận nơi | Đúng bên nhận, địa điểm, điều kiện giao và phạm vi kiện | Kết quả lần giao cùng bằng chứng theo dịch vụ | Có mặt tại địa chỉ là giao thành công |
| Nhận tại điểm | Điều kiện sẵn sàng nhận, thời hạn lưu theo chính sách, xác nhận xuất cho khách | Bằng chứng khách được phép nhận đã nhận đúng kiện | Kiện đến điểm nhận là khách đã nhận |
| Giao theo lịch hẹn | Ai xác nhận hẹn, cửa sổ phục vụ, xử lý đổi hẹn và không tiếp cận được | Hẹn được xác nhận và kết quả lần giao | Lịch dự kiến của tuyến là lịch khách đã đồng ý |
| Vận chuyển giữa các kho | Bên nhận là kho; kiểm đủ/thiếu, chấp nhận có điều kiện, đơn vị kiểm nhận | Xác nhận bàn giao tại kho đích | Đã đến cổng kho là đã nhận đủ |
| Thu hộ COD | Phần hàng nào được phép thu, số phải thu, ai thu/nộp/xác nhận | Khoản thu liên kết với lần giao và bảng kê đối chiếu | Giao xong đồng nghĩa tiền đã nộp/chuyển chủ hàng |
| Hoàn hàng | Ai quyết định hoàn, tuyến hoàn, phạm vi và tình trạng nhận lại | Bằng chứng nhận hoàn tại đích được duyệt | Tạo yêu cầu hoàn là đã hoàn xong |

Một dịch vụ có thể kết hợp nhiều lựa chọn. Ví dụ, “giao tại điểm + COD” vẫn cần quy định người thu tiền và bằng chứng khách nhận hàng. “Giao hẹn” không tự bao gồm lắp đặt, bốc lên tầng hoặc kiểm tra chức năng sản phẩm. Những công việc đó chỉ nằm trong phạm vi khi đã được mô tả và chấp thuận rõ.

### B2B và B2C không thay thế cho bản mô tả luồng

Giao giữa doanh nghiệp có thể yêu cầu lịch vào kho, đối chiếu bảng kê và biên bản thiếu/hỏng. Giao cho cá nhân có thể cần xử lý nhận thay, vắng mặt hoặc thu hộ. Nhưng đây là các câu hỏi cần khảo sát, không phải quy tắc tuyệt đối. Không nên viết “B2B luôn không COD” hoặc “B2C luôn giao từng kiện” nếu mô hình thực tế không quy định như vậy.

## 4. Giữ đúng đơn hàng, kiện hàng, vận đơn và lần giao

Khi một yêu cầu được chia theo loại hàng/dịch vụ, quan hệ giữa các đối tượng phải được bảo toàn.

| Đối tượng | Phạm vi cần giữ | Hệ quả khi dịch vụ thay đổi |
|---|---|---|
| Đơn hàng | Yêu cầu thương mại và các dòng hàng liên quan | Một đơn có thể phải chia thành nhiều phần xử lý; không đồng nghĩa mọi phần cùng kết quả logistics |
| Kiện hàng | Đơn vị vật lý có định danh để nhận giữ, quét, bàn giao | Gắn hồ sơ hàng/dịch vụ phù hợp; không tự đổi định danh chỉ vì một sự kiện đồng bộ lại |
| Vận đơn | Hồ sơ vận chuyển theo quy tắc của dịch vụ/doanh nghiệp | Xác định có cho nhiều kiện, nhiều mức dịch vụ hay cần tách hồ sơ; không tự áp một mô hình duy nhất cho mọi hãng |
| Lần giao | Một lần thực hiện giao có phạm vi kiện, người thực hiện và kết quả | Đổi hẹn trước khi xuất phát, giao thất bại và giao lại cần phân biệt theo định nghĩa đã chốt |

Nếu phạm vi dịch vụ yêu cầu một vận đơn chỉ mang một cấu hình xử lý, một đơn gồm hàng tiêu chuẩn và hàng đặc biệt có thể phải tách hai vận đơn. Đó là quy tắc của mô hình đang thiết kế, không phải tính chất bắt buộc của khái niệm vận đơn.

Tương tự, một lần giao có thể phục vụ một hay nhiều kiện theo nghiệp vụ của doanh nghiệp. Dù chọn cách nào, kết quả phải chỉ rõ kiện nào thành công, kiện nào chưa giao, COD tương ứng và bằng chứng thuộc lần nào. Không tạo thêm lần giao chỉ vì thiết bị gửi lại cùng một sự kiện.

## 5. Dùng ma trận tương thích thay cho các nhãn mơ hồ

Một bộ quy tắc lựa chọn dịch vụ cần phân biệt ba kết quả:

1. **Chấp nhận:** dữ liệu đủ và tất cả điều kiện đã xác nhận.
2. **Chờ xác minh:** thiếu hoặc mâu thuẫn dữ liệu; có người phụ trách và bước xác minh tiếp theo.
3. **Không phù hợp:** điều kiện đã biết nằm ngoài phạm vi cung cấp; cần từ chối hoặc đề xuất lựa chọn khác có phê duyệt.

Không gọi trường hợp thứ hai là “chấp nhận tạm” nếu chưa nói rõ hàng có được bàn giao vật lý không. Nếu đã giữ hàng để kiểm tra, cần một trạng thái nhận giữ riêng và căn cứ tiếp nhận, không để hàng tồn ngoài hệ thống.

### Mẫu bảng quyết định cho dịch vụ giả định

Bảng dưới chỉ minh họa cách diễn đạt quy tắc. Giả sử dịch vụ `STD-v3` không nhận hàng dễ vỡ/cồng kềnh; `HEN-v2` nhận hai nhóm đó trên tuyến đã được xác nhận và yêu cầu bằng chứng bổ sung.

| Điều kiện của kiện/yêu cầu | STD-v3 | HEN-v2 | Việc cần làm trước khi xác nhận |
|---|---|---|---|
| Hàng không yêu cầu xử lý riêng, hồ sơ đủ, tuyến phục vụ | Có thể chọn | Có thể chọn nếu nhu cầu phù hợp | Chốt lựa chọn khách chấp thuận, không tự nâng dịch vụ |
| Khai báo dễ vỡ; hồ sơ bao bì đủ; tuyến được xác nhận | Không phù hợp | Có thể chọn | Kiểm nhận tình trạng và điều kiện dịch vụ HEN-v2 |
| Cồng kềnh; chưa xác minh khả năng tiếp cận điểm giao | Không phù hợp | Chờ xác minh | Ghi lý do, người xác minh và hạn xử lý theo quy trình |
| Chưa biết kích thước hoặc có số đo mâu thuẫn | Chờ xác minh | Chờ xác minh | Đo/xác nhận lại, chưa hứa thời gian giao cuối cùng |
| Nhóm hàng ngoài danh mục đã được duyệt của cả hai | Không phù hợp | Không phù hợp | Chuyển đầu mối có thẩm quyền; không tự bỏ cờ kiểm tra |

Mỗi dòng quyết định cần dẫn được đến phiên bản quy tắc đang áp dụng. Nếu chỉ lưu “dịch vụ HEN” nhưng không biết yêu cầu bằng chứng ở thời điểm nhận là gì, người vận hành sẽ khó giải thích vì sao hai kiện giống nhau được xử lý khác nhau.

## 6. Phạm vi phải theo suốt nhận hàng, kho, trung chuyển và giao nhận

Chọn đúng dịch vụ tại lúc tạo yêu cầu chưa đủ. Các điều kiện cần thiết phải được chuyển thành việc làm cụ thể tại từng công đoạn.

```mermaid
flowchart TD
    A["Khai báo hàng và yêu cầu dịch vụ"] --> B["Kiểm dữ liệu, điều kiện và khả năng phục vụ"]
    B --> C["Chờ xác minh: có người xử lý"]
    C --> B
    B --> D["Chốt cấu hình được chấp thuận"]
    B --> E["Không phù hợp: không tự nhận"]
    D --> F["Kiểm nhận và xác nhận phạm vi kiện"]
    F --> G["Kho, chia chọn, trung chuyển theo điều kiện"]
    G --> H["Tạo lần giao đúng mô hình"]
    H --> I["Ghi kết quả từng kiện và bằng chứng"]
    I --> J["Đối chiếu COD và phần việc còn mở"]
    I --> K["Giao lại hoặc hoàn theo quyết định"]
    K --> H
    K --> L["Nhận hoàn và xác nhận tình trạng"]
    L --> J
```

Ở mỗi lần bàn giao cần biết điều kiện nào đã được kiểm và điều kiện nào chưa thể xác nhận. Ví dụ, cơ sở nhận một kiện dễ vỡ có thể xác nhận số lượng và tình trạng bên ngoài theo quy trình, nhưng không mặc nhiên xác nhận chất lượng bên trong nếu không có quyền và không thực hiện kiểm tra đó.

Một mã quét có thể chỉ phản ánh kiện đã đi qua điểm đọc. Để dùng làm bằng chứng nhận giữ, phải biết sự kiện đó thuộc thao tác nào, ai thực hiện, bên nào chấp nhận và phạm vi được xác nhận. Ảnh bao bì không thay cho bằng chứng thu tiền; bảng kê COD không thay cho xác nhận đã nhận kiện.

### Khi giao cho nhà thầu hoặc đối tác

Hợp đồng dịch vụ với khách không tự chứng minh mọi đối tác đều đáp ứng mọi công đoạn. Yêu cầu phân tích phải chỉ rõ:

- Đối tác được nhận loại hàng và cấu hình dịch vụ nào trên chặng được giao.
- Dữ liệu/bằng chứng nào cần bàn giao cùng kiện; bên nào giữ bản gốc hoặc tham chiếu.
- Điểm chuyển nhận giữ và cách xác nhận thiếu/hỏng/không phù hợp.
- Quyền đề nghị đổi lịch, đổi điểm giao, chuyển tiếp hoặc hoàn; ai phê duyệt.
- Cách phản hồi kết quả từng kiện và COD để hệ thống tổng hợp đúng.

Nếu đối tác không đáp ứng, luồng cần dừng ở bước hợp lệ hoặc chuyển phương án được duyệt. Không được âm thầm hạ mức dịch vụ nhưng vẫn giữ trạng thái “đang thực hiện đúng cam kết”.

## 7. Ví dụ hoàn chỉnh: một đơn phải chia hai cấu hình dịch vụ

### 7.1. Dữ kiện và chính sách của ví dụ

Doanh nghiệp giả định cung cấp `STD-v3` và `HEN-v2` như bảng quyết định ở trên. Trong ví dụ, mỗi vận đơn chỉ dùng một cấu hình dịch vụ; cho phép giao một phần theo kiện; không được mở kiện để giao bớt hàng. Cước được người gửi trả riêng, không nằm trong COD.

Đơn thương mại `DH-LG90` gồm ba kiện đã đóng riêng:

| Kiện | Nội dung đã khai báo và kiểm nhận | COD phân bổ đã được chủ hàng chấp thuận | Cấu hình |
|---|---|---:|---|
| K-01 | Sách, không yêu cầu xử lý riêng | 200.000 đồng | STD-v3 |
| K-02 | Bộ cốc dễ vỡ; hồ sơ bao bì/tình trạng đủ theo dịch vụ | 600.000 đồng | HEN-v2 |
| K-03 | Đèn cồng kềnh; điểm giao và khả năng tiếp cận đã xác minh | 1.200.000 đồng | HEN-v2 |
| **Tổng** | **Ba kiện, một đơn thương mại** | **2.000.000 đồng** | **Hai cấu hình** |

`VD-S1` chứa K-01. `VD-H1` chứa K-02 và K-03. Không tạo ba đơn thương mại mới. Các mã K trong bài là mã nội bộ minh họa, không được trình bày như mã SSCC đã được cấp hợp lệ.

HEN-v2 yêu cầu xác nhận lịch với người nhận trước khi tổ chức giao. Giao thành công từng kiện cần kết quả lần giao, bằng chứng người nhận chấp nhận đúng phạm vi và tình trạng ngoài theo quy trình. Phát hiện bất thường ở bao bì phải mở hồ sơ ngoại lệ, không tự biến thành kết luận trách nhiệm bồi thường.

### 7.2. Diễn biến và kết quả được phép ghi

| Mốc | Dữ kiện/bằng chứng | Kết quả nghiệp vụ | Điều không được thực hiện |
|---|---|---|---|
| Chốt yêu cầu | Chủ hàng đồng ý hai cấu hình và phân bổ COD | Hai vận đơn liên kết DH-LG90, ba kiện có cấu hình rõ | Đưa cả đơn vào STD vì K-01 đạt điều kiện |
| Bàn giao lấy hàng | Bên nhận xác nhận đủ K-01, K-02, K-03; ghi tình trạng theo HEN cho K-02/K-03 | Chuyển nhận giữ ba kiện theo bằng chứng đã chấp nhận | Suy đã giao cho khách chỉ từ việc nhận hàng |
| Xử lý tại kho | K-01 vào luồng STD; K-02/K-03 vào luồng HEN; bảng kê giữ đúng từng kiện | Tách xử lý nhưng không mất liên kết đơn/kiện/vận đơn | Đổi K-03 sang STD để đủ chuyến khi chưa được duyệt |
| Giao K-01 | Lần LG-S1 có bằng chứng giao K-01 và khoản thu THU-01 = 200.000 đồng | K-01 đã giao; VD-S1 đạt kết quả giao | Đóng DH-LG90 là giao đủ |
| Giao HEN lần đầu | Hẹn được xác nhận; LG-H1 giao K-02, thu THU-02 = 600.000 đồng; người nhận không sẵn sàng nhận K-03 | K-02 đã giao; K-03 chưa giao và còn do bên giao giữ | Tạo khoản thu 1.200.000 đồng cho K-03 chưa được nhận |
| Thiết bị kết nối lại | Cùng EV-H1 về kết quả K-02 được gửi lại; sự kiện cấp phát của LG-H1 đến máy chủ sau sự kiện giao | Ghi nhận lịch sử hợp lệ; kết quả giao và THU-02 chỉ tính một lần | Tạo lần giao/thu mới hoặc kéo K-02 về “đang giao” theo thứ tự nhận dữ liệu |
| Quyết định phần còn lại | Chủ hàng và đơn vị dịch vụ chấp thuận giao lại K-03; xác nhận hẹn mới | Mở công việc giao lại đúng phạm vi K-03 | Coi đổi hẹn là bằng chứng K-03 đã giao |
| Giao lại | LG-H2 có bằng chứng K-03 được nhận và THU-03 = 1.200.000 đồng | K-03 đã giao; VD-H1 giao đủ hai kiện | Xóa kết quả LG-H1 hoặc nhập THU-03 vào THU-02 |
| Đối chiếu tiền | Bảng kê BK-T1 xác nhận nộp 1.990.000 đồng so với 2.000.000 đồng thực thu đã ghi nhận | Chênh lệch thiếu 10.000 đồng đang mở để xác minh | Sửa giảm THU-03 cho khớp hoặc kết luận tự động đó là phí |

Ở mốc giao HEN lần đầu, tổng thực thu là **800.000 đồng**, gồm 200.000 đồng của K-01 và 600.000 đồng của K-02. 1.200.000 đồng của K-03 lúc đó chưa được thu, không phải khoản tiền nhân viên làm mất. Sau LG-H2, tổng thực thu mới là **2.000.000 đồng**. Chênh lệch nộp tiền 10.000 đồng chỉ được tính ở bước đối chiếu sau cùng.

### 7.3. Sản phẩm phân tích: quy tắc và tiêu chí nghiệm thu

| Mã | Quy tắc cần triển khai | Tiêu chí nghiệm thu minh họa |
|---|---|---|
| QP-01 | Kiểm tương thích theo kiện và phiên bản cấu hình | Khi K-02 có thuộc tính dễ vỡ đã xác nhận, chọn STD-v3 bị chặn; lý do và lựa chọn chờ duyệt được lưu |
| QP-02 | Phạm vi vận đơn tuân theo chính sách đã chốt | DH-LG90 liên kết VD-S1 và VD-H1; mỗi kiện thuộc đúng phạm vi được vận chuyển, không bị đếm hai lần |
| QP-03 | Tiếp nhận dựa vào bằng chứng thực tế | Chỉ các kiện được bên nhận chấp nhận trong bảng kê mới chuyển nhận giữ; kiện thiếu mở ngoại lệ riêng |
| QP-04 | Tách kết quả từng kiện trong lần giao | LG-H1 được ghi giao K-02 nhưng chưa giao K-03; VD-H1 hiển thị kết quả một phần |
| QP-05 | Thu hộ theo phân bổ được duyệt | LG-H1 chỉ ghi thu 600.000 đồng của K-02; không thu phần K-03 chỉ để đạt tổng vận đơn |
| QP-06 | Gửi lại không sinh thêm nghiệp vụ | Nhận lại cùng EV-H1 và nội dung hợp lệ không tạo THU-02 thứ hai; nếu cùng mã nhưng nội dung mâu thuẫn thì chuyển xác minh |
| QP-07 | Sự kiện đến muộn không ghi đè mù quáng | Sự kiện cấp phát xảy ra trước và liên quan đúng LG-H1 được nối lịch sử; không hạ trạng thái K-02 đã có bằng chứng giao |
| QP-08 | Chưa kết thúc COD khi tiền nộp chưa khớp | Sau BK-T1, trạng thái hàng có thể hoàn tất nhưng hồ sơ chênh lệch 10.000 đồng vẫn mở với người xử lý |

### 7.4. Vì sao chọn cách phân chia này?

**Thứ nhất, cấu hình gắn theo kiện để không làm mất nhu cầu thực tế.** Đơn là liên kết thương mại; đưa một nhãn chung lên đơn rồi ép cả ba kiện vào đó sẽ bỏ sót khả năng phục vụ hoặc tạo công việc thừa. Tách hai vận đơn là hệ quả của chính sách đồng nhất cấu hình trong ví dụ, không phải cách duy nhất có thể thiết kế.

**Thứ hai, giao hẹn là một phần việc có xác nhận, không phải một cờ trang trí.** Hệ thống phải ghi được hẹn nào có hiệu lực, lần giao nào thực hiện theo hẹn đó và vì sao K-03 còn mở. Bằng chứng của K-02 không hoàn thành nghĩa vụ của K-03.

**Thứ ba, hàng và tiền được đối chiếu nhưng không thay thế nhau.** POD giải thích phần hàng đã nhận; khoản thu giải thích tiền đã thu; bảng kê nộp tiền giải thích tiền đã được bên khác nhận. Giữ các liên kết này giúp phát hiện chênh lệch mà không sửa lịch sử hàng hóa.

**Nhánh biên:** nếu khi chuẩn bị LG-H2 phát hiện bao bì K-03 bất thường, quy trình phải ghi tình trạng, bên đang giữ và chuyển người có thẩm quyền quyết định tiếp. Không vì đã có lịch hẹn mà tự cho phép giao. Nếu được quyết định hoàn, cần công việc hoàn và bằng chứng nhận hoàn riêng; không đánh dấu đã hoàn chỉ từ quyết định đó. Khoản COD 1.200.000 đồng chưa thu của K-03 vẫn khác với khoản thu đã có nhưng nộp thiếu.

## 8. Thay đổi phạm vi giữa chừng cần giữ lịch sử và quyền quyết định

Một đặc tính khai báo sai có thể được phát hiện tại điểm nhận. Khách cũng có thể xin đổi điểm giao hoặc bổ sung dịch vụ. Không được coi mọi thay đổi đó là sửa một nhãn rồi tiếp tục như chưa có gì xảy ra.

Một yêu cầu thay đổi cần ghi tối thiểu:

- Đối tượng/phạm vi ảnh hưởng: kiện nào, vận đơn nào, công đoạn nào đã hoàn thành.
- Lý do và bằng chứng mới: đo lại, bao bì khác khai báo, yêu cầu khách, điểm giao không đáp ứng.
- Cấu hình trước và sau; phiên bản và thời điểm hiệu lực của quyết định.
- Người yêu cầu, người phê duyệt, bên bị ảnh hưởng và căn cứ chấp thuận của khách khi cần.
- Ảnh hưởng đến công việc đã xếp, lịch hẹn, trách nhiệm nhận giữ, cước và COD.
- Cách thông báo và việc tiếp theo; ai đang giữ hàng trong thời gian chờ.

Ví dụ, đổi HEN sang một phương án khác sau khi K-02 đã giao chỉ có thể áp dụng cho phạm vi còn mở nếu được cho phép. Không sửa lại lịch sử K-02 thành đã thực hiện theo cấu hình mới. Cũng không phân bổ lại COD của phần đã thu chỉ vì phần còn lại chuyển sang hoàn, trừ khi có nghiệp vụ điều chỉnh được duyệt và dấu vết riêng.

Nếu bên nhận không chấp thuận thay đổi, cần một phương án rõ như giữ chờ, trả lại trước vận chuyển, giao theo lựa chọn cũ còn khả thi hoặc hoàn theo quyết định. Không tự hứa cam kết mới trong lúc người có quyền còn chưa xác nhận.

## 9. Công nghệ chỉ có ý nghĩa khi hỗ trợ đúng điểm kiểm soát

Công nghệ cần được đánh giá qua tác động đến kho và giao nhận, không thay thế bằng tên hệ thống hay sơ đồ tích hợp thuần kỹ thuật.

| Khả năng hỗ trợ | Tác động nghiệp vụ cần kiểm chứng | Rủi ro nếu chỉ có tính năng mà thiếu quy tắc |
|---|---|---|
| Quét mã kiện/bảng kê | Xác định đúng đơn vị, thao tác và phạm vi bàn giao | Đọc được mã nhưng kết luận nhầm đã nhận giữ |
| Ghi ảnh và chứng từ giao | Nối bằng chứng với kiện, lần giao và người chấp nhận | Ảnh không chỉ ra kiện nào hoặc chỉ là bằng chứng đã đến địa chỉ |
| Làm việc khi mất kết nối | Lưu kết quả, định danh nghiệp vụ và thời điểm để đồng bộ lại có đối chiếu | Gửi lại tạo khoản thu trùng hoặc làm mất kết quả đã có |
| Cảnh báo điều kiện dịch vụ | Chặn công việc không phù hợp, giao người xử lý ngoại lệ | Cảnh báo bị bỏ qua nhưng hệ thống vẫn báo hoàn tất |
| Đối chiếu COD | So đúng phần phải thu, thực thu và tiền nộp theo bằng chứng | Đối chiếu chỉ một tổng vận đơn, che khuất phần chưa giao hoặc thu trùng |

Nhật ký hữu ích cần phân biệt thời điểm xảy ra, thời điểm hệ thống nhận và liên kết đến lần thực hiện. Thứ tự tải dữ liệu không đủ để quyết định trạng thái; ngay cả thời điểm xảy ra cũng không tự giải quyết được hai bằng chứng mâu thuẫn. Phải đối chiếu quan hệ nghiệp vụ và chuyển xác minh khi chưa thể kết luận.

## Lỗi thường gặp và cách sửa

| Cách làm chưa đủ | Hệ quả cụ thể | Cách sửa |
|---|---|---|
| Chỉ chọn dịch vụ ở mức đơn, bỏ qua kiện có thuộc tính khác | Hàng không phù hợp đi vào luồng thường | Kiểm từng kiện/đơn vị xử lý, sau đó tổng hợp theo chính sách vận đơn |
| Xem “giao đặc biệt” là mọi việc phát sinh đều được bao gồm | Nhân viên bị yêu cầu làm việc ngoài phạm vi, không có tiêu chí nghiệm thu | Liệt kê công đoạn có/không bao gồm và điều kiện cho từng công đoạn |
| Tạo nhãn là nhận hàng thành công | Trách nhiệm nhận giữ chuyển khi chưa có hàng | Tách yêu cầu, chấp nhận dịch vụ và xác nhận bàn giao thực tế |
| Giao một kiện thì đóng toàn bộ vận đơn | Kiện còn lại bị mất việc giao lại/hoàn | Tổng hợp từ từng kiện, giữ kết quả một phần và phần việc còn mở |
| Đổi dịch vụ bằng cách sửa dữ liệu lịch sử | Không giải thích được bằng chứng hoặc cam kết ở thời điểm đã thực hiện | Giữ cấu hình đã áp dụng và quyết định thay đổi có hiệu lực cho đúng phần còn mở |
| Dùng tổng COD kế hoạch làm số thực thu | Ghi thiếu tiền giả cho hàng chưa giao hoặc ghi thu trùng | Gắn khoản thu với phần hàng/lần giao có căn cứ, tách tiền nộp và điều chỉnh |
| Mặc định đối tác nào cũng nhận mọi nhóm hàng | Bàn giao cho bên không đáp ứng điều kiện đã hứa | Kiểm khả năng và phạm vi được chấp thuận của đối tác trước khi giao chặng |
| Cho dữ liệu đồng bộ sau cùng ghi đè tất cả | Hàng đã giao quay lại trạng thái trước, tiền bị đếm thêm | Nhận diện gửi lại, giữ quan hệ sự kiện và tạo ngoại lệ khi bằng chứng xung đột |

## Bài thực hành

Bốn tình huống sau độc lập; không cộng dồn số tiền hoặc lịch sử giữa các bài. Mỗi bài yêu cầu sản phẩm phân tích có thể đối chiếu, không yêu cầu tự đặt điều kiện an toàn hay cam kết dịch vụ ngoài dữ kiện.

### Bài 1. Không đủ dữ kiện để chọn dịch vụ

Một đơn có K-A là sách thường và K-B là kiện được người gửi khai “cồng kềnh”, nhưng K-B chưa có kích thước đã xác minh. Dịch vụ thường không nhận nhóm cồng kềnh; dịch vụ hẹn chỉ nhận sau khi xác nhận khả năng phục vụ. Khách muốn cả hai đi cùng ngày.

Hãy nêu kết quả quyết định cho từng kiện, ba dữ kiện cần bổ sung cho K-B và điều không được hứa ở thời điểm này. Xác định ai phải tiếp nhận việc xác minh theo vai trò, không tự đặt thời hạn phục vụ.

### Bài 2. Giao được một phần không đồng nghĩa tiền bị thiếu

Vận đơn HEN-X có K-X COD 450.000 đồng và K-Y COD 750.000 đồng. Cho phép giao từng kiện, không mở kiện. LG-X1 giao K-X, thu đúng 450.000 đồng; K-Y chưa giao vì khách xin hẹn lại. Thiết bị gửi lại đúng sự kiện thu của K-X hai lần khi có mạng. Bảng kê nộp hiện xác nhận 440.000 đồng.

Lập bảng gồm: kết quả hàng của từng kiện, tổng thực thu được ghi nhận, phần chưa phát sinh thu, chênh lệch nộp tiền và công việc còn mở. Nêu vì sao không được tạo một lần giao mới từ bản gửi lại.

### Bài 3. Phát hiện yêu cầu xử lý đặc biệt sau khi nhận giữ

K-Z đã được điểm nhận chấp nhận theo STD. Trước xuất tuyến, nhân viên xác minh lại và phát hiện kiện cần cách xử lý mà STD không cung cấp. Dịch vụ phù hợp còn phải chờ xác nhận tuyến và khách chưa chấp thuận thay đổi. Kho đang giữ K-Z, chưa có lần giao.

Mô tả trạng thái và người phụ trách phù hợp; các bằng chứng/quyết định cần bổ sung; những thao tác phải bị chặn. Giải thích cách lưu cấu hình cũ và quyết định mới nếu sau đó thay đổi được duyệt.

### Bài 4. Thiết kế thay đổi cho đúng phần việc còn mở

Đơn DH-M gồm K-M1 và K-M2, thuộc vận đơn VD-M theo dịch vụ giao hẹn HEN-v2. COD được phân bổ đã duyệt: K-M1 là 300.000 đồng, K-M2 là 700.000 đồng; cho phép giao riêng từng kiện, cước không thuộc COD. K-M1 đã được giao trong LG-M1, có POD và khoản thu T-M1 = 300.000 đồng; bảng kê tiền xác nhận đã nộp đủ khoản đó. K-M2 chưa giao và đang được kho W nhận giữ.

Khách đề nghị đổi K-M2 sang nhận tại điểm P. Chính sách của tình huống cho phép đổi **phần chưa giao** nếu chủ hàng và điều phối dịch vụ chấp thuận, điểm P đã xác nhận nhận nhóm hàng của K-M2 và được phép thu COD, đồng thời người nhận đồng ý điều kiện nhận. Tại lúc xét yêu cầu, P chưa xác nhận khả năng tiếp nhận. Mọi thay đổi không làm đổi phân bổ COD. Khi đủ chấp thuận, kho W chỉ kết thúc nhận giữ theo bằng chứng bàn giao thực tế; P chỉ hoàn tất giao cuối khi khách nhận đúng kiện, có bằng chứng và ghi khoản thu phù hợp.

Lập bảng quyết định gồm ba thời điểm: (a) mới đề nghị, (b) đủ chấp thuận nhưng chưa bàn giao W→P, (c) P đã nhận kiện nhưng khách chưa đến. Mỗi dòng phải ghi cấu hình có hiệu lực, bên đang giữ, COD thực thu và việc bị chặn. Viết thêm ba tiêu chí nghiệm thu: không sửa lịch sử K-M1; không thu trùng khi đồng bộ; không coi kiện đến P là đã giao cho khách. Nêu dữ liệu tối thiểu của quyết định thay đổi.

<details>
<summary>Đáp án gợi ý cho Bài thực hành 1–4</summary>

1. K-A có thể tiếp tục kiểm theo điều kiện của dịch vụ thường; không vì nó đạt mà cho cả đơn đạt. K-B chờ xác minh kích thước/đơn vị đo, khả năng xử lý của tuyến/cơ sở và khả năng tiếp cận điểm giao theo dịch vụ. Đầu mối kiểm nhận phối hợp điều phối dịch vụ chịu việc xác minh theo quy trình. Chưa hứa cả đơn sẽ giao cùng ngày hoặc chấp nhận vào tuyến hẹn khi điều kiện còn thiếu.
2. K-X đã giao, K-Y còn mở. Thực thu hợp lệ là 450.000 đồng, không tăng do gửi lại. 750.000 đồng của K-Y chưa thu, không phải thiếu tiền nộp. Chênh lệch giữa thực thu và bảng kê là 10.000 đồng cần xác minh. Cần xử lý hẹn/giao tiếp K-Y và hồ sơ chênh lệch riêng. Bản gửi lại cùng sự kiện không chứng minh đã xảy ra một lần thực hiện khác.

   | Phạm vi | Kết quả hàng | Thực thu hợp lệ | Chưa phát sinh thu | Chênh lệch nộp | Công việc còn mở |
   |---|---|---:|---:|---|---|
   | K-X | Đã giao trong LG-X1 | 450.000 đồng | 0 đồng | Không phân bổ tùy ý chênh lệch bảng kê xuống kiện | Giữ POD và duy nhất khoản thu liên quan |
   | K-Y | Chưa giao, chờ hẹn lại | 0 đồng | 750.000 đồng | Chưa có khoản thu của kiện này để đối chiếu nộp | Xác nhận hẹn và tổ chức giao tiếp |
   | Phạm vi bảng kê khoản thu K-X | Không thay đổi kết quả hàng | 450.000 đồng | Không cộng COD chưa thu của K-Y vào số phải nộp | Thiếu 10.000 đồng so với 440.000 đồng đã nộp | Giao đầu mối đối soát xác minh, không sửa số thực thu |

3. Ghi ngoại lệ không tương thích sau kiểm nhận, kho vẫn là bên nhận giữ đã xác nhận; giao người có quyền xác minh/chấp thuận dịch vụ xử lý. Cần bằng chứng thuộc tính thực tế, kết quả kiểm khả năng tuyến, quyết định thay đổi và chấp thuận liên quan. Chặn xuất K-Z theo cấu hình không đáp ứng; không tự coi đã trả hàng hoặc đã giao. Khi được duyệt, giữ lịch sử STD tại lúc nhận cùng lý do sửa, rồi ghi cấu hình mới và phạm vi/thời điểm hiệu lực, không xóa dấu vết nhận giữ.
4. Kết quả cần tách hiệu lực dịch vụ, nhận giữ và giao cuối như bảng sau; một quyết định được duyệt không thay cho bằng chứng di chuyển hàng.

   | Thời điểm | Cấu hình của K-M2 | Bên nhận giữ đã xác nhận | COD thực thu hợp lệ của DH-M | Việc bị chặn |
   |---|---|---|---:|---|
   | (a) Mới đề nghị, P chưa xác nhận | HEN-v2 còn là cấu hình đã được chấp thuận; yêu cầu đổi đang chờ | W | 300.000 đồng | Không tự xác nhận nhận tại P, xuất tới P hoặc ghi thu thêm 700.000 đồng |
   | (b) Đủ các chấp thuận, chưa bàn giao | Cấu hình nhận tại P có hiệu lực cho K-M2 theo quyết định đã ghi; không đổi lịch sử K-M1 | W | 300.000 đồng | Không ghi P đã nhận chỉ vì kế hoạch đổi đã được duyệt |
   | (c) P xác nhận nhận K-M2, khách chưa đến | Cấu hình nhận tại P cho K-M2 | P | 300.000 đồng | Không ghi khách đã nhận hoặc đã thu 700.000 đồng từ khách |

   Dữ liệu quyết định gồm mã quyết định; DH-M/VD-M và riêng K-M2; lý do; cấu hình/phiên bản cũ và mới; điều kiện, người yêu cầu và các bên chấp thuận; thời điểm hiệu lực; bằng chứng P đáp ứng; kế hoạch bàn giao và phần COD không đổi. Liên kết quyết định với hồ sơ vận chuyển mới nếu quy tắc dịch vụ cần tách hồ sơ; không thay mã kiện hoặc tạo đơn thương mại khác để che mất lịch sử.

   Ba tiêu chí nghiệm thu mẫu: **(1)** Khi quyết định chỉ chứa K-M2, truy vấn K-M1 vẫn trả HEN-v2 tại LG-M1, cùng POD và T-M1 = 300.000 đồng đã nộp; không sửa các dữ kiện đó sang cấu hình mới. **(2)** Khi cùng mã sự kiện thu và nội dung hợp lệ được gửi lại, chỉ giữ một khoản thu; cùng mã nhưng nội dung mâu thuẫn phải mở xác minh, không tự cộng tiền. **(3)** Khi P mới xác nhận nhận giữ K-M2 mà chưa có bằng chứng khách nhận và thu tiền, kết quả giao cuối vẫn mở, COD 700.000 đồng chưa thực thu. Các tiêu chí này ngăn kế hoạch, bàn giao trung gian và giao cuối thay thế lẫn nhau.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao tên gói “giao đặc biệt” chưa đủ để xác định các công việc nhân viên phải làm?
2. Một kiện đã có vận đơn nhưng chưa được bên nhận chấp nhận vật lý: có thể kết luận điều gì, và chưa thể kết luận điều gì?
3. Vì sao “chờ xác minh” phải tách khỏi “không phù hợp” trong ma trận hàng–dịch vụ?
4. Một đối tác có thể nhận mọi kiện tiêu chuẩn có đồng nghĩa họ được nhận kiện dễ vỡ của dịch vụ giao hẹn không? Cần kiểm tra gì?
5. Nếu sự kiện cấp phát đến máy chủ sau POD hợp lệ, vì sao không được tự kéo kiện về “đang giao”?
6. Khi một kiện chuyển hoàn trước khi giao, vì sao COD chưa thu của kiện đó khác với khoản tiền đã thu nhưng nộp thiếu?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra 1–6</summary>

1. Tên gói chỉ là nhãn thương mại. Phải xác định công đoạn có/không bao gồm, điều kiện thực hiện, bằng chứng và người có quyền quyết định; nếu không, “đặc biệt” có thể bị hiểu nhầm là bao gồm cả bốc lên tầng hoặc lắp đặt chưa được chấp thuận.
2. Có hồ sơ yêu cầu vận chuyển theo dữ liệu đã ghi. Chưa đủ bằng chứng rằng kiện đã được lấy, chuyển nhận giữ hoặc đáp ứng mọi điều kiện dịch vụ; các kết quả đó cần xác nhận tương ứng thay vì suy từ việc cấp mã vận đơn.
3. “Chờ xác minh” là chưa đủ căn cứ quyết định và phải có đầu mối/bước bổ sung. “Không phù hợp” là điều kiện đã biết không đáp ứng cấu hình đang xét; tách chúng giúp không từ chối nhầm hoặc cho hàng vào luồng khi dữ liệu còn thiếu.
4. Không. Cần xác nhận phạm vi hàng, tuyến, công đoạn, bằng chứng bàn giao, khả năng phục vụ và quyền xử lý ngoại lệ của đúng đối tác theo cấu hình; năng lực cho một nhóm hàng không tự mở rộng sang nhóm khác.
5. Thứ tự hệ thống nhận không phải thứ tự thực hiện nghiệp vụ. Cần nối đúng kiện/lần giao, kiểm thời điểm xảy ra và bằng chứng, lưu sự kiện hợp lệ vào lịch sử; nếu mâu thuẫn thì xác minh, không để bản tin muộn xóa kết quả đã được chứng minh.
6. Khoản chưa thu chưa trở thành tiền người thu phải nộp chỉ vì nằm trong COD kế hoạch. Khoản đã thu có bằng chứng nhưng nộp thiếu tạo chênh lệch đối chiếu; hai trường hợp cần phần việc và chủ thể xử lý khác nhau, không được cộng chung thành “thất thoát”.

</details>

## Checklist nghiệm thu

- [ ] Mỗi kiện được đối chiếu với thuộc tính đã xác minh và đúng phiên bản điều kiện dịch vụ, không chỉ dựa vào tên mặt hàng.
- [ ] Bảng quyết định tách đủ chấp nhận, chờ xác minh và không phù hợp, với lý do và người xử lý cho từng kết quả.
- [ ] Mô tả dịch vụ chỉ rõ công đoạn bao gồm/không bao gồm và bằng chứng hoàn thành theo đúng phạm vi.
- [ ] Quan hệ đơn hàng–kiện–vận đơn–lần giao còn truy vết được sau tách cấu hình hoặc đổi dịch vụ.
- [ ] Quyền và khả năng của cơ sở/đối tác được xác nhận cho đúng nhóm hàng, tuyến và công đoạn được giao.
- [ ] Mọi thay đổi dịch vụ có phạm vi, chấp thuận và thời điểm hiệu lực; không ghi đè lịch sử phần đã hoàn thành.
- [ ] Kết quả bàn giao chỉ chuyển nhận giữ cho các kiện được bên nhận chấp nhận; việc đến điểm không tự đóng giao cuối.
- [ ] Giao một phần chỉ ghi kết quả và thực thu tương ứng phần được nhận; COD chưa thu không bị gộp thành tiền thiếu nộp.
- [ ] Bản gửi lại không tạo lần giao hoặc khoản thu thứ hai; sự kiện muộn được kiểm chứng trước khi áp hiệu lực.
- [ ] Ngoại lệ bao bì, điều kiện dịch vụ và chênh lệch tiền có người xử lý cùng bằng chứng riêng; hoàn hàng chỉ kết thúc khi có xác nhận nhận hoàn.

## 10. Ghi nhớ

Phạm vi logistics thay đổi khi **đặc tính hàng, cam kết dịch vụ hoặc khả năng thực hiện** thay đổi. Một yêu cầu phân tích tốt chỉ ra được công đoạn nào thêm/bớt, dữ kiện nào bắt buộc, ai được quyết định và bằng chứng nào kết thúc trách nhiệm trên đúng đơn vị hàng.

Giữ riêng đơn hàng, kiện, vận đơn và lần giao để xử lý việc tách cấu hình mà không làm mất dấu. Sau đó đối chiếu nhật ký quét, bằng chứng giao và COD trong đúng phạm vi; không dùng một lần quét, một nhãn dịch vụ hoặc một tổng tiền để thay thế toàn bộ chuỗi bằng chứng.

## Tài liệu tham khảo

- [GS1: What is a Logistics unit and how is it identified?](https://support.gs1.org/support/solutions/articles/43000734289-what-is-a-logistics-unit-and-how-is-it-identified-): tra cứu khái niệm đơn vị logistics và liên kết giữa nhận diện đơn vị vật lý với thông tin giao dịch; không phải bảng điều kiện nhận gửi của ví dụ.
- [UNECE: White Paper on Integrated Track and Trace for Multimodal Transportation](https://unece.org/info/Trade/CEFACT/pub/364129): tham khảo cách nhìn xuyên chuỗi khi theo dõi hàng qua nhiều bên và hệ thống định danh, thay vì chỉ nhìn một trạng thái nội bộ.
- [DHL Việt Nam: Vận chuyển hàng hóa nặng, lớn hoặc có hình dạng bất thường](https://www.dhl.com/vn-vi/home/dhl-for-your-business/shipping-challenges/heavy-large-or-unusually-shaped-item-shipping.html): tham khảo cách đặc tính hàng và nhu cầu phục vụ ảnh hưởng đến lựa chọn giữa dịch vụ kiện và hàng vận tải; điều kiện của một hãng không phải ngưỡng áp dụng chung, và các cấu hình STD-v3/HEN-v2 trong bài là giả định riêng.
