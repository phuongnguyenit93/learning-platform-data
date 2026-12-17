# Nhận thiếu kiện, nhận thêm kiện và lấy một phần đơn

> Lấy một phần đơn không phải sửa số kiện dự kiến cho bằng số đang có trên xe. Mỗi kết quả phải giữ rõ kiện nào đã được hai bên chấp nhận bàn giao, kiện nào còn ở người gửi và kiện ngoài danh sách nào đang chờ quyết định; nhận thêm hàng không được tự tạo hoặc nhân đôi nghĩa vụ vận chuyển, giao hàng và thu hộ.

## Mục tiêu học tập

- Phân biệt nhận thiếu, kiện ngoài phạm vi và lấy tách đã được chấp thuận bằng tập mã kiện cùng phiên bản danh sách.
- Lập kết quả bàn giao tách rõ quan sát, quyết định nhận, bên giữ thực tế và phần công việc còn mở.
- Kiểm chứng số nhận lũy kế khi có lần lấy bổ sung, nhãn thay thế, quét lặp hoặc dữ liệu đến muộn.
- Thiết kế điều kiện nghiệm thu cho việc thêm kiện, rút phần chưa nhận và phân công lấy phần còn lại mà không tạo nghĩa vụ trùng.
- Đối chiếu COD kế hoạch, thực thu và thực nộp theo kết quả từng phần hàng, không coi phần chưa thu là tiền đã thu bị thiếu.

Tại điểm lấy, danh sách năm kiện có thể chỉ xuất trình được ba kiện. Người gửi cũng có thể đưa thêm một kiện chưa có trong yêu cầu, hoặc đề nghị lấy trước phần đã sẵn sàng rồi quay lại phần còn lại. Những tình huống này trông giống một ô “số lượng chênh lệch”, nhưng cần những quyết định rất khác nhau.

Bài học tập trung vào việc xác định phạm vi thực nhận và phần việc còn mở. Các mã, khối lượng, thời điểm và chính sách trong ví dụ đều là dữ liệu giả định của một dịch vụ học tập; không phải điều kiện nhận gửi chung của mọi hãng. Việc kiểm điều kiện hàng, thẩm quyền, tải và chứng từ vẫn phải theo dịch vụ đã được chấp thuận. Chỉ dùng hàng thông thường, không nguy hiểm trong các tình huống dưới đây.

## 1. Tách đối tượng trước khi tính thiếu hay thừa

Một đơn thương mại, một yêu cầu lấy, một vận đơn và một lần đến lấy không có quan hệ một-một bắt buộc. Người phân tích nghiệp vụ cần giữ được các lớp sau:

| Đối tượng | Điều cần biết khi lấy không đủ hoặc có hàng bổ sung | Điều không được suy ra |
|---|---|---|
| Đơn hàng | Dòng hàng và lượng khách cần được thực hiện; phần sửa hoặc hủy đã được duyệt | Một kiện đã lấy nghĩa là đơn đã được thực hiện đủ |
| Kiện hàng | Đơn vị vật lý được nhận diện, tình trạng và người đang giữ | Cùng nhãn hoặc cùng vận đơn nghĩa là cùng một vật thể |
| Vận đơn | Phạm vi dịch vụ và tập kiện có liên kết, kèm phiên bản có hiệu lực | Quét mã đầu vận đơn nghĩa là đã nhận mọi kiện |
| Yêu cầu/lần lấy | Phần hàng được phân công nhận ở địa điểm và thời gian cụ thể | Nhân viên đến điểm lấy nghĩa là đã nhận hàng |
| Lần giao | Một lượt thực hiện giao cuối, có phạm vi và kết quả theo kiện | Một lần lấy bổ sung phải được đếm là một lần giao mới |
| Bảng kê bàn giao | Danh sách đề nghị cùng kết quả chấp nhận của hai bên ở một mốc cụ thể | Chữ ký cho ba kiện tự phủ lên hai kiện chưa xuất trình |

Nếu khách có hai đơn đóng chung vào một kiện, việc nhận một kiện chưa cho biết đã đủ lượng của từng dòng đơn. Nếu một đơn chia thành nhiều kiện, nhận đủ một vận đơn có thể mới thực hiện một phần đơn. Vì vậy báo cáo phải nói rõ “nhận đủ phạm vi lần lấy” hay “đã nhận đủ mọi kiện đang phải lấy của đơn”, không dùng một nhãn “đủ” cho cả hai.

Trong bài, **nhận giữ được chấp nhận** là kết quả vận hành có phạm vi và bằng chứng theo chính sách giả định: bên nhận xác nhận đúng kiện, bên giao xác nhận đúng phần đã bàn giao và điều kiện bắt buộc đã đạt. Đây không phải kết luận ai sở hữu hàng hoặc ai phải bồi thường khi phát sinh tranh chấp.

## 2. Ba tình huống cần ba cách xử lý

### 2.1. Nhận thiếu so với danh sách của lần bàn giao

Nhận thiếu nghĩa là có kiện đang thuộc phạm vi dự kiến nhưng chưa được chấp nhận tại lần bàn giao đó. Trước hết phải xác định thiếu ở mức nào:

- **Chưa xuất trình:** kiện vẫn trong khu chuẩn bị của người gửi, chưa đưa ra cho nhân viên nhận.
- **Đã xuất trình nhưng chưa nhận:** chưa đủ căn cứ nhận diện, chưa đạt điều kiện hoặc đang chờ quyền quyết định.
- **Hai bên khai khác nhau:** bên giao nói đã giao nhưng bên nhận chưa xác nhận; phải mở hồ sơ xác minh, không chọn đại một số đếm.
- **Thiếu hàng bên trong:** số kiện có thể đủ nhưng lượng sản phẩm chưa đủ. Đây là kết quả kiểm nội dung ở phạm vi được phép, không tự đổi số kiện.

Với ba kiện có căn cứ nhận và hai kiện chưa xuất trình, có thể nhận ba kiện nếu dịch vụ cho phép lấy tách. Hai kiện còn lại phải có người giữ, nguyên nhân đang biết, phương án và chủ công việc tiếp theo. Không gọi chúng là “mất trong vận chuyển” khi chưa có bằng chứng đã được hãng nhận.

Nếu chính sách yêu cầu nhận nguyên bộ năm kiện, nhân viên không được tự quyết nhận ba cho tiện tuyến. Kết quả có thể là chưa nhận cả bộ, hoặc giữ tạm đúng phạm vi theo quyết định có thẩm quyền. Giữ tạm cũng phải có hồ sơ nhận giữ, không ghi “chưa nhận” trong khi hàng đã nằm trên xe mà không ai chịu trách nhiệm.

### 2.2. Có kiện ngoài danh sách

Kiện xuất hiện thêm mới là **ngoài phạm vi đang xét**, chưa chắc là một nhu cầu mới hợp lệ. Cần loại trừ các khả năng:

| Điều đang thấy | Việc cần làm rõ | Kết quả phù hợp |
|---|---|---|
| Một kiện được đọc mã hai lần | Có phải cùng vật thể và cùng lần bàn giao không? | Ghi dấu quét lặp; không tăng số nhận |
| Kiện đang dùng mã thay thế | Mã cũ/mới đã liên kết cùng một kiện có hiệu lực chưa? | Đối chiếu danh tính; không tạo kiện thứ hai |
| Hai vật thể cùng nhãn | Vật thể nào tương ứng hồ sơ, vật thể nào chưa nhận diện? | Dừng kết luận danh tính, tách ngoại lệ; không nhận cả hai dưới cùng khóa |
| Kiện thuộc vận đơn khác | Có được ghép cùng lần đến lấy và đã có phân công đúng không? | Giữ liên kết đúng vận đơn; không nhập vào đơn hiện tại |
| Người gửi bổ sung thật một kiện | Có nhu cầu, nội dung, điều kiện dịch vụ và COD được duyệt không? | Xử lý sửa/bổ sung có phiên bản trước khi nhận |
| Không biết nguồn và chủ thể giao | Ai có quyền yêu cầu, hàng thuộc phạm vi nào? | Chờ xác minh hoặc không nhận; có bên giữ rõ ràng |

Không dùng việc còn chỗ trên xe để thay cho chấp thuận dịch vụ. Trước khi nhận thêm phải xét lại ít nhất nhận diện hàng, người có quyền, tải/khả năng khai thác, lịch các điểm sau, chứng từ, nhãn và nghĩa vụ thu hộ. Nếu chưa đủ điều kiện, để kiện ở người gửi theo hồ sơ xác nhận; không ghi thực nhận rồi hẹn bổ sung quyền sau.

### 2.3. Lấy một phần đơn đã được chấp thuận

Lấy tách là phương án thực hiện được đồng ý cho một tập con của phạm vi đang phải lấy. Nó không đồng nghĩa hủy phần còn lại và không nhất thiết phải tạo đơn thương mại mới.

Một quyết định lấy tách cần chỉ ra:

1. Những kiện được phép nhận tại lần hiện tại, cùng phiên bản danh sách.
2. Phần còn lại được chờ, hủy hay lập lần lấy bổ sung; ai được quyết định.
3. Người giữ phần chưa nhận, địa điểm và mốc dự kiến sẵn sàng đã được xác minh.
4. Giới hạn của lời hẹn: mới là đề nghị hay đã có nhân sự, xe và thời gian được chấp thuận.
5. Ảnh hưởng lên phí, thời hạn và COD; điều nào được giữ, điều nào cần khách xác nhận.
6. Cách tổng hợp lên vận đơn và đơn mà không giấu phần chưa thực hiện.

Ví dụ, biên bản nhận `K1, K2, K4` không được ghi một dòng “nhận ba trên năm, hoàn tất” rồi bỏ mất `K3, K5`. Kết quả phải cho biết ba kiện đã vào chuỗi nhận giữ; hai kiện vẫn ở người gửi; công việc của ba kiện đã kết thúc nhưng yêu cầu tổng còn phần mở.

## 3. Đối chiếu tập kiện thay vì cộng lượt quét

Gọi:

- `E`: tập kiện thuộc danh sách dự kiến của **đúng lần bàn giao, đúng phiên bản**.
- `A`: tập kiện đã được chấp nhận tại lần bàn giao này và thuộc `E`.
- `U`: phần trong `E` chưa được chấp nhận, tức `E` trừ `A`.
- `X`: tập vật thể/kiện xuất hiện ngoài `E`, cần phân loại riêng.

Khi danh tính và phạm vi đã xác minh, có thể kiểm:

```text
Số kiện dự kiến của phiên bản = số kiện được nhận trong phạm vi + số kiện chưa được nhận.
E = A ∪ U, với A và U không trùng nhau.
Kiện ngoài danh sách X không được cộng vào A để bù cho U.
```

Nếu `E={K1,K2,K3,K4,K5}`, nhận hợp lệ `K1,K2,K4`, còn xuất trình thêm `K6`, kết quả ban đầu là **3/5 đã nhận, 2/5 chưa nhận và 1 kiện ngoài phạm vi**. Không phải “đã có bốn kiện, chỉ thiếu một”. Nếu người gửi mang nhầm `K6` thay `K3`, hai kiện này cũng không tự hoán đổi cho nhau dù cùng khối lượng.

Bản đếm phải dựa trên định danh được giải quyết. Ba lượt quét `K1, K1, K2` tạo hai kiện được quan sát; còn phải kiểm căn cứ chấp nhận để kết luận thực nhận. Khi mã thiếu, trùng hoặc không ánh xạ được, có thể ghi một vật thể chưa phân giải, nhưng không cho nó làm tăng số kiện được xác nhận của một vận đơn cụ thể.

**Đếm lũy kế** là phép hợp các tập đã nhận, không phải cộng mù số lượng biên bản. Nếu lần đầu nhận `K1,K2,K4`, lần bổ sung nhận `K3`, còn bản tin lặp lại lần đầu, tập lũy kế vẫn là `{K1,K2,K3,K4}`. Việc cần phòng không chỉ là trùng mã sự kiện; hai sự kiện khác mã nhưng cùng khẳng định một bàn giao cũng phải được đối chiếu để tránh đếm cùng kiện hai lần.

Không áp dụng phương trình số kiện để thay cho bảo toàn sản phẩm. Khi có mở kiện/tái đóng gói được phép, phải giữ liên kết nguồn–đầu ra và lượng dòng hàng. Hai kiện cũ thành ba kiện mới có thể không tạo thêm sản phẩm hoặc COD. Trường hợp đó cần phiên bản cấu trúc hàng, không sửa lịch sử rằng lúc lấy ban đầu đã có ba kiện mới.

## 4. Hồ sơ kết quả phải giữ cả phần đã nhận và phần còn mở

Một biên bản chỉ có tổng dự kiến/tổng thực nhận không đủ cho điều phối sau đó. Mỗi dòng cần gắn với đúng phạm vi và kết quả:

| Nhóm dữ liệu | Nội dung tối thiểu trong bài toán này | Tác dụng |
|---|---|---|
| Phạm vi | Yêu cầu, vận đơn, lần đến lấy, phiên bản danh sách, mã kiện | Tránh đem số của đợt sau sửa đợt trước |
| Quan sát | Có xuất trình hay không, mã gốc, tình trạng nhìn thấy, mức kiểm | Tách dữ kiện với kết luận |
| Quyết định | Nhận, chưa nhận, không nhận, giữ tạm hoặc chờ xác minh; lý do và người duyệt | Không bỏ lửng kiện đã ra khỏi nơi người gửi |
| Nhận giữ | Bên giao/bên nhận, mốc chấp nhận, điểm giao, chứng từ đúng phạm vi | Biết chuỗi trách nhiệm vận hành bắt đầu ở đâu |
| Phần còn lại | Ai giữ, yêu cầu bổ sung/hủy, chủ xử lý và thời hạn | Không để một đơn “lấy một phần” nằm vô thời hạn |
| Tiền | COD gắn phần hàng, phí riêng, chính sách được duyệt, phiên bản | Không chia tiền bằng số kiện hoặc tạo thu thực tế tại điểm lấy |
| Dấu vết | Mã sự kiện, mốc xảy ra/tiếp nhận/chấp nhận dữ liệu, thiết bị và người thao tác | Xử lý gửi lại, sai thứ tự và tranh chấp |

Các kết quả “chưa xuất trình”, “từ chối nhận”, “khách rút trước nhận” phải khác nhau. Chưa xuất trình có thể còn nhu cầu; từ chối cần lý do và phương án; rút trước nhận có quyết định thu hẹp nhu cầu. Không đổi cả ba thành “hủy” để xóa khỏi bảng theo dõi.

Với mỗi kiện còn mở, nên có **một chủ công việc đang có hiệu lực**, nhưng có thể có nhiều vai trò phối hợp. Người gửi chuẩn bị hàng, điều phối chốt lịch bổ sung, bộ phận dịch vụ duyệt phương án. Ghi chung “khách xử lý” không trả lời ai phải gọi ai hoặc khi nào cần chuyển cấp.

Một lần nhận bổ sung phải dẫn về phần chưa hoàn thành của yêu cầu cũ, đồng thời có định danh lần thực hiện và bằng chứng riêng. Nếu nhân viên mới chỉ nhận hai kiện còn lại, không cấp lại quyền lấy cả năm cho người mới. Các kiện đã nhận vẫn theo người đang giữ hoặc theo một bàn giao hàng riêng; đổi phân công không tự chuyển hàng.

## 5. Cổng quyết định tại điểm lấy

Luồng dưới đây mô tả quyết định, không phải thao tác phần mềm bắt buộc. Các nhánh nhận được đều cần bằng chứng trước khi kết luận.

```mermaid
flowchart TD
    A["Chốt danh sách và phạm vi lần lấy"] --> B["Đối chiếu vật thể, mã kiện và người giao"]
    B --> C["Tách kiện dự kiến và kiện ngoài danh sách"]
    C --> D["Kiểm điều kiện nhận cùng khả năng thực hiện"]
    D --> E{"Đủ toàn bộ phạm vi dự kiến?"}
    E -->|Có| F["Xác nhận nhận từng kiện đúng căn cứ"]
    E -->|Không| G{"Được phép lấy tách?"}
    G -->|Có| H["Chốt tập nhận và người giữ phần còn lại"]
    G -->|Không| I["Chờ quyết định hoặc không nhận đúng phạm vi"]
    C --> J["Kiện ngoài danh sách: xác minh ý định và nghĩa vụ"]
    J --> K{"Bổ sung đã được duyệt và còn khả thi?"}
    K -->|Có| L["Lưu phiên bản mới và xác nhận nhận bổ sung"]
    K -->|Không| I
    H --> F
    F --> M["Lưu bằng chứng và đối chiếu lũy kế"]
    L --> M
    M --> N["Đóng phần đã làm, giao việc cho phần còn mở"]
    I --> N
```

Khi nhận thêm có thể làm vượt tải, không được chỉ kiểm tổng số kiện. Khối lượng, thể tích, chỗ xếp và điều kiện tiếp cận có thể là các giới hạn độc lập. Cũng phải kiểm giờ hoàn tất nhận, thời gian trở về kho và các cuộc hẹn tiếp theo. Một phương án “lấy thêm được” phải có người chấp thuận trong phạm vi quyền, không chỉ có nhân viên đồng ý tại hiện trường.

Nếu nhận tách làm thay đổi điều kiện thương mại, cần nói rõ với bên có quyền quyết định. Ví dụ phí cho hai lần lấy, thời điểm bắt đầu cam kết của từng phần, khả năng người nhận chấp thuận giao theo kiện và phương án tiền. Không tự sinh phí mới hoặc tự dời mọi hạn chỉ vì thiếu kiện; đó là quyết định dịch vụ khác với ghi nhận thực tế đã nhận bao nhiêu.

## 6. Giữ COD đúng phần hàng khi lấy không đủ

COD là yêu cầu thu tiền khi giao theo chính sách được duyệt, không phải một khoản đã thu chỉ vì nhân viên đã nhận kiện. Phải tách ít nhất bốn lớp:

1. COD dự kiến của nhu cầu đã xác nhận.
2. Phân bổ COD cho đúng phần hàng/kiện theo quy tắc được duyệt.
3. Khoản thực thu gắn với kết quả lần giao và người trả.
4. Tiền thực nộp/đối soát, cùng bên còn phải bàn giao tiền nếu có.

Nếu ba kiện giá trị khác nhau, việc lấy hai trên ba không cho phép tính hai phần ba COD. Phân bổ cần bám dòng hàng hoặc quy tắc dịch vụ. Với mặt hàng A 300.000 đồng/kiện và B 200.000 đồng/kiện, nhận hai kiện A có phạm vi COD khác nhận một A và một B, dù đều là hai kiện.

Nếu dịch vụ không cho thu tách, nhận tách không đồng nghĩa được giao/thu tách. Có thể cho hàng vào kho chờ đủ bộ, hoặc cần duyệt cấu hình giao khác trước khi lập công việc giao. Trong hồ sơ phải chỉ ra điều kiện còn chặn, tránh để hệ thống tự lấy COD tổng cho mỗi vận đơn được tạo thêm.

Khi thêm một kiện là thêm sản phẩm thật, phải có sửa đổi nhu cầu/tiền hợp lệ. Khi đó tổng COD có thể tăng theo phần thêm. Ngược lại, tách bao bì của cùng phần hàng thành hai kiện không tự làm tiền tăng. Phải hỏi “nghĩa vụ hàng có thay đổi không?” trước khi quyết định sửa số tiền.

Khi khách hủy một kiện còn ở mình, chỉ giảm phạm vi phải thực hiện và COD chưa thu theo quyết định được chấp thuận. Không coi đó là hoàn trả COD đã thu. Nếu hàng đã được nhận và đang ở hãng, phải xử lý yêu cầu chặn/hoàn và bằng chứng trả; không dùng thao tác giảm số dự kiến để làm hàng đang giữ biến mất khỏi chuỗi trách nhiệm.

## 7. Ví dụ hoàn chỉnh: nhận thiếu, bổ sung một kiện và lấy phần còn lại

### 7.1. Dữ kiện và chính sách đã chốt

Ngày D0, cửa hàng S gửi đơn `DH-760` qua vận đơn `VD-760`. Danh sách bàn giao `BK-760/V1` cho lần lấy `LT-01` gồm năm kiện nguyên vẹn, mỗi kiện chứa một đơn vị sản phẩm. Nhân viên lấy M và người giao Q có quyền xác nhận phần hàng trong danh sách. Tất cả kiện đều là hàng thông thường đã đạt điều kiện kiểm riêng; không phát sinh kiểm mở nội dung trong tình huống.

| Kiện | Dòng đơn/sản phẩm | Khối lượng giả định | COD phân bổ được duyệt |
|---|---|---:|---:|
| K1 | L1, một A | 4 kg | 300.000 đồng |
| K2 | L1, một A | 4 kg | 300.000 đồng |
| K3 | L1, một A | 4 kg | 300.000 đồng |
| K4 | L2, một B | 3 kg | 200.000 đồng |
| K5 | L2, một B | 3 kg | 200.000 đồng |
| **Tổng V1** | **Ba A, hai B** | **18 kg** | **1.300.000 đồng** |

Dịch vụ giả định cho phép lấy tách theo kiện và giao tách theo phân bổ đã duyệt. Người gửi trả phí vận chuyển riêng; không có phí nằm trong COD dưới đây. Quyết định nhận bổ sung phải được điều phối kiểm tải/lịch và bộ phận dịch vụ chấp thuận phạm vi, không do M tự đổi đơn.

Tại điểm lấy, M chỉ thấy K1, K2, K4 sẵn sàng. K3 đang chờ đóng xong; K5 người gửi chưa đồng ý giao vì đang xem xét rút nhu cầu. Q còn xuất trình một kiện K6, chứa một sản phẩm C giá 250.000 đồng, nặng 2 kg, chưa thuộc đơn và danh sách V1. K6 có nhãn nhận diện tạm nhưng chưa có quyền nhận trong `LT-01`.

Xe còn đủ sức chở phần dự kiến nhận và K6: phương án mới đã kiểm riêng giới hạn 25 kg và 6 vị trí kiện cho chặng về kho, cùng lịch bàn giao kho. Các kiểm tra về thể tích/xếp và các điểm sau đều đạt theo cấu hình giả định. Không suy rằng chỉ kiểm 25 kg là đã đủ cho mọi tuyến khác.

### 7.2. Nhật ký và quyết định theo phạm vi

Các giờ D0 thuộc cùng múi giờ UTC+07:00. “Máy chủ nhận” là mốc biết dữ liệu, không tự thay mốc giao nhận vật lý.

| Mốc | Dữ kiện hoặc quyết định | Kết quả đúng phạm vi |
|---|---|---|
| D0 08:50 | Chốt `BK-760/V1={K1,K2,K3,K4,K5}` và phân công M đến lấy | Năm kiện dự kiến; chưa có thực nhận |
| D0 09:00 | M/Q kiểm xuất trình: K1, K2, K4 sẵn sàng; K3/K5 chưa giao; K6 ngoài V1 | Trong V1 có ba có thể nhận và hai chưa nhận; K6 theo dõi riêng, không bù thiếu |
| D0 09:03 | Q quét nhãn K3 trên bàn chuẩn bị của S để ghi quan sát | Chưa có xác nhận giao K3 cho M; S vẫn giữ |
| D0 09:07 | S gửi đề nghị thêm dòng L3 một C/K6, COD 250.000 | Mới là đề nghị; K6 vẫn do S giữ |
| D0 09:12 | Điều phối và dịch vụ duyệt phần thêm sau kiểm khả thi, chốt V2 | V2 có sáu kiện, 20 kg và COD kế hoạch 1.550.000; V1 giữ nguyên lịch sử |
| D0 09:15 | M/Q chấp nhận bàn giao `K1,K2,K4,K6`; chứng từ `BG-01` chỉ bốn kiện, 13 kg | M nhận giữ đúng bốn kiện; K3/K5 ở S; mở công việc phần còn lại |
| D0 09:45 | Máy chủ nhận bản ghi `EV-01` của BG-01 và đủ chứng từ, xác minh đạt | Ghi nhận sự việc 09:15; tổng nhận bốn, không đổi thành giờ vật lý 09:45 |
| D0 09:46 | Thiết bị gửi lại EV-01 cùng nội dung sau mất phản hồi | Không tăng số kiện, không thêm lần bàn giao hoặc nghĩa vụ COD |
| D0 10:02 | Máy chủ nhận bản quét K3 xảy ra lúc 09:03 | Lưu đúng loại quan sát tại S; không thêm nhận giữ K3, không làm lùi kết quả bốn kiện |
| D1 08:45 | S yêu cầu rút K5; xác minh kiện vẫn ở S, dịch vụ duyệt hủy phần chưa nhận | Giảm một B và COD chưa thu 200.000; không phải hoàn hàng từ mạng |
| D1 09:00 | `LT-02/BG-02` nhận bổ sung đúng K3, 4 kg; M2/Q xác nhận | Lũy kế đã nhận năm kiện riêng biệt, 17 kg; LT-02 không gồm bốn kiện đã nhận trước |
| D2 | K1, K3, K4, K6 giao thành công theo các lần giao có POD; K2 bị từ chối và sau đó có bằng chứng S nhận hoàn | Bốn kiện giao, một kiện đã nhận hoàn; K5 chưa từng vào mạng |
| D2 cuối kỳ | Bốn khoản thực thu cộng 1.050.000; quỹ xác nhận thực nộp 1.040.000 | Mở chênh nộp 10.000; không biến COD K2/K5 chưa thu thành thiếu tiền đã thu |

Tại D0 09:20, trên thiết bị có BG-01 nhưng máy chủ chưa có bản ghi được chấp nhận. Báo cáo máy chủ cần nêu dữ liệu nhận giữ đang chờ đồng bộ hoặc chưa có căn cứ trong nguồn đã biết, không khẳng định M không giữ hàng. Khi xác minh lúc 09:45, có thể tái dựng sự việc nhận lúc 09:15; báo cáo đã phát hành trước đó vẫn giữ mốc biết dữ liệu của nó.

Nếu việc duyệt K6 không đạt, nhánh thay thế là nhận ba kiện gốc theo chính sách lấy tách, để K6 ở S với lý do chưa được nhận và chủ xử lý riêng. Nhánh đó độc lập với kết quả bốn kiện của BG-01 trong luồng chính; không cộng cả hai biên bản giả định vào tổng nhận.

### 7.3. Sản phẩm đầu ra: tập kiện và công việc còn mở

| Mốc chốt sau xác minh | Phạm vi cần giải thích | Đã nhận lũy kế | Chưa nhận còn mở | Rút trước nhận được duyệt |
|---|---|---|---|---|
| Sau BG-01 | V2 gồm K1–K6 | K1, K2, K4, K6 | K3, K5 | Chưa có |
| Sau quyết định rút K5 | Nhu cầu hiện hành bỏ K5, giữ lịch sử V2 | K1, K2, K4, K6 | K3 | K5 |
| Sau BG-02 | Phần nhu cầu còn phải lấy đã đủ | K1, K2, K3, K4, K6 | Không còn | K5 |

Ba cách đối chiếu phục vụ ba câu hỏi khác nhau:

```text
Phạm vi gốc V1:       5 kiện = 4 kiện gốc đã nhận + 1 kiện gốc rút trước nhận.
Phạm vi sau thêm V2:  6 kiện = 5 kiện đã nhận + 1 kiện rút trước nhận.
Khối lượng sau thêm: 20 kg = 17 kg đã nhận + 3 kg của K5 chưa nhận và đã rút.
```

Không sửa V1 thành “bốn kiện” sau khi K5 bị rút. V1 mô tả điều đã chốt khi đó; phiên bản hiện hành và hồ sơ rút giải thích vì sao phần phải thực hiện bây giờ khác. Cũng không thể cộng “bốn gốc đã nhận” với “năm đã nhận sau bổ sung” thành chín: đó là các góc nhìn lũy kế chồng nhau.

Sau BG-01, công việc K3 do S chuẩn bị, điều phối D theo dõi giờ sẵn sàng và chỉ chốt LT-02 khi có nguồn lực. Công việc K5 do dịch vụ C xử lý yêu cầu rút trước nhận; S tiếp tục giữ. M chỉ chịu công việc bàn giao bốn kiện đã nhận về kho theo BG-01, không bị giao nhiệm vụ “tìm K3/K5 bị mất” khi thực tế chưa nhận chúng.

Sau BG-02, có thể đóng phần lấy của nhu cầu hiện hành. Không được gọi cả đơn đã giao: năm kiện vừa được nhận vào chuỗi vận chuyển, trong đó kết quả giao cuối còn phải xác minh riêng. Khi K2 đã hoàn về S, chuỗi nhận giữ K2 phải có các mốc hoàn và chứng từ nhận hoàn, khác hoàn toàn K5 chưa từng bàn giao.

### 7.4. Đối chiếu COD mà không trộn nhận thiếu với thiếu tiền

| Phần hàng | COD kế hoạch sau thêm | Kết quả cuối | COD thực thu |
|---|---:|---|---:|
| K1, K3 | 600.000 | Hai kiện A đã giao | 600.000 |
| K2 | 300.000 | Từ chối nhận, đã nhận hoàn | 0 |
| K4 | 200.000 | Một kiện B đã giao | 200.000 |
| K5 | 200.000 | Rút trước nhận, S giữ | 0 |
| K6 | 250.000 | Kiện C bổ sung đã giao | 250.000 |
| **Tổng** | **1.550.000** | **Bốn giao, một hoàn, một không vào mạng** | **1.050.000** |

Phép đối chiếu nhu cầu tiền là **1.550.000 = 1.050.000 thực thu + 300.000 không thu của phần hoàn + 200.000 không thu của phần rút trước nhận**. Đây không phải khẳng định còn phải truy thu 500.000 từ nhân viên. Chỉ khoản đã thu 1.050.000 so với quỹ nhận 1.040.000 tạo chênh nộp **10.000** cần người xử lý theo quy trình.

BG-01 không tạo ra khoản thực thu nào. Các khoản thu về sau phải gắn kiện/lần giao/POD và bằng chứng thu tương ứng; bản gửi lại EV-01 của lúc lấy không tạo thu mới. Nếu nộp bổ sung 10.000 được xác nhận sau đó thì đối soát có thể khép ở phạm vi nộp, nhưng vẫn không suy ra đã chuyển đủ tiền cho chủ hàng nếu chưa có căn cứ của bước đó.

### 7.5. Vì sao chọn cách tổ chức này?

- **Giữ danh sách theo phiên bản:** nhìn được thiếu so với cái gì, không dùng kết quả thực tế để xóa cam kết trước đó. Phần thêm K6 có căn cứ tăng nghĩa vụ, K5 có căn cứ giảm phần chưa thực hiện.
- **Nhận theo tập định danh:** EV-01 gửi lại không làm 4 thành 8. K3 quét trên bàn S không thành kiện M đã giữ; danh tính, loại sự kiện và căn cứ chấp nhận cùng quyết định kết quả.
- **Tách phần đã làm khỏi phần còn mở:** ba kiện gốc đi trước không kéo K3/K5 sang trạng thái đã lấy. Điều phối có đủ dữ kiện lập LT-02 chỉ cho K3 và không giao kép.
- **Tách cổng bổ sung với cổng nhận giữ:** V2 được duyệt mới cho phép xét K6, nhưng K6 chỉ được ghi nhận giữ khi BG-01 chấp nhận. Phê duyệt không thay thế hàng thực tế.
- **Giữ tiền đúng nguồn:** lấy tách và nhận bổ sung thay phạm vi kế hoạch có kiểm soát, không tự biến thành thu tiền. Thực thu, phần chưa thu và chênh nộp có người/bằng chứng riêng.

## 8. Quy tắc nghiệm thu có thể kiểm bằng hồ sơ

Các tiêu chí dưới đây dành cho dịch vụ giả định của bài. Khi đưa vào doanh nghiệp thực tế, phải chốt lại thẩm quyền, điều kiện nhận tách và các mốc cam kết với đơn vị vận hành.

| Mã | Dữ kiện thử | Điều kiện đạt |
|---|---|---|
| NT-01 | V1 có năm kiện; chỉ K1/K2/K4 được chấp nhận | Hiện 3/5 và hai mã còn mở; không đổi tổng V1 thành ba |
| NT-02 | Có thêm K6 ngoài V1 | K6 nằm ở danh sách ngoài phạm vi; không bù số thiếu K3/K5 |
| NT-03 | K6 được duyệt thêm thật trước nhận | Có phiên bản tăng nhu cầu/tiền và căn cứ khả thi; chỉ có nhận giữ sau chứng từ chấp nhận |
| NT-04 | M gửi lại cùng BG-01 | Tập lũy kế không tăng; lịch sử gửi lại vẫn truy được |
| NT-05 | K3 được quét ở khu chuẩn bị rồi dữ liệu đến muộn | Không tự xác nhận M đã giữ; không ghi đè sự việc của K3 ở lần bổ sung |
| NT-06 | Có một lần lấy bổ sung | Chỉ giao đúng phần còn phải lấy, liên kết yêu cầu cũ; không tạo lại toàn bộ đơn/COD |
| NT-07 | K5 rút trước khi nhận | Có xác minh bên giữ và duyệt rút; nhu cầu hiện hành giảm, lịch sử V1/V2 và bảng kết quả trước đó còn nguyên |
| NT-08 | Hai bên không thống nhất có bàn giao K3 hay chưa | Chờ xác minh có chủ xử lý; không tự xếp vào đã nhận hoặc mất hàng theo lời một bên |
| NT-09 | Chính sách không cho lấy tách | Không chấp nhận một phần ngoài quyền; mọi giữ tạm có phạm vi và người chịu trách nhiệm |
| NT-10 | Nhãn mới và cũ cùng trỏ một kiện | Sau phân giải chỉ tính một; hai vật thể dùng chung nhãn không được nhập thành một mà bỏ ngoại lệ |
| NT-11 | Giao bốn kiện, hoàn một, rút trước nhận một | Trạng thái tổng giữ ba loại kết quả; hàng/tiền chưa thực hiện không tự thành khoản thiếu nộp |
| NT-12 | Tiền thu 1.050.000, quỹ nhận 1.040.000 | Chênh nộp đúng 10.000, giữ bằng chứng và chủ xử lý; không sửa COD kế hoạch hoặc POD để làm khớp |

Một kết quả “chờ xác minh” cần nêu điều gì đang chờ. Ví dụ “xác minh BG-02 có bao gồm K3 không” hẹp hơn “đơn lỗi”. Nếu chỉ tranh chấp K3, có thể cho các kiện không bị ảnh hưởng đi tiếp khi quy tắc cho phép; không đóng băng cả đơn một cách mặc định, cũng không bỏ qua tranh chấp vì các kiện khác đã đi.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Sửa số dự kiến từ năm thành ba sau khi chỉ nhận ba | Không biết hai kiện bị bỏ ở đâu; KPI nhận đủ bị làm đẹp | Khóa danh sách của lần bàn giao; lưu tập nhận và tập còn mở, sửa nhu cầu bằng quyết định mới |
| Có một kiện ngoài danh sách thì trừ vào số thiếu | Gán nhầm hàng vào đơn, mất dấu kiện thật chưa nhận | Phân loại ngoài phạm vi riêng, kiểm định danh và quyền bổ sung trước khi nhận |
| Cộng số kiện của mọi lần đồng bộ | Một lần nhận tạo hai lượng trên báo cáo, điều phối kho sai | Hợp tập kiện theo các sự việc chấp nhận hợp lệ, nhận diện bản gửi lại và khẳng định trùng |
| Coi nhãn hợp lệ hay quét thành công là đã nhận giữ | Nhân viên bị gán kiện vẫn nằm ở người gửi | Lưu mục đích quan sát, kiểm nhận và bằng chứng chấp nhận đúng bên/đúng phạm vi |
| Nhận thêm vì xe còn chỗ, bổ sung giấy tờ sau | Chở hàng chưa được duyệt dịch vụ, sai tuyến hoặc thiếu tiền cần thu | Đặt cổng duyệt phạm vi/khả thi trước cổng nhận; nếu chưa đạt thì ghi không nhận/chờ cùng người giữ |
| Đóng yêu cầu ngay khi một phần đã lên xe | Phần còn lại không có lịch hay người theo dõi | Đóng phần công việc thực hiện, giữ nhu cầu còn mở với chủ xử lý và mốc tiếp theo |
| Chia COD tổng đều theo số kiện hoặc cấp lại COD tổng cho lần lấy sau | Thu sai tiền hoặc thu trùng khi giao tách | Phân bổ theo phần hàng/quy tắc đã duyệt; thêm lần thực hiện không thêm nghĩa vụ tiền |
| Gộp “rút trước nhận” với “đã hoàn” | Hành trình giả, sai chuỗi nhận giữ và sai đánh giá trách nhiệm | Xác minh có nhận giữ trước đó không; phần chưa nhận dùng quyết định rút, phần đã nhận cần luồng và chứng từ hoàn |

## Bài thực hành

Bốn tình huống dưới đây độc lập, không cộng số lượng hoặc COD của chúng vào ví dụ DH-760. Mỗi bài yêu cầu chỉ ra cả phần có thể kết luận và phần chưa đủ căn cứ. Các chính sách, mốc giờ và dữ liệu đều là giả định; hàng là hàng thông thường không nguy hiểm.

### Bài 1 — Nhận thiếu nhưng có kiện cùng số lượng ngoài phạm vi

Danh sách V1 của lần lấy L1 gồm `{A1,A2,A3,A4}`. Nhân viên được phép lấy tách, đã có đủ căn cứ chấp nhận A1/A2. A3/A4 chưa được xuất trình. Người gửi đưa thêm X1 và X2, nói “bù đúng hai thùng còn thiếu”; X1 thuộc một đơn khác đã có phân công riêng, X2 chưa có hồ sơ. Chưa có quyết định ghép lần lấy hoặc nhận bổ sung.

Yêu cầu: lập bảng theo từng mã thể hiện thuộc V1 hay không, có được nhận theo L1 không, ai tiếp tục giữ và công việc cần làm. Viết ba câu kết quả tổng cho bên điều phối, tránh dùng số kiện xuất hiện để báo đã nhận đủ.

### Bài 2 — Bản tin muộn sau khi đã nhận bổ sung

V1 có `{B1,B2,B3}`. D0 10:00, BG1 chấp nhận B1/B2; B3 còn ở người gửi. D1 09:00, BG2 chấp nhận B3 sau lịch bổ sung được duyệt. Máy chủ đã nhận và xác minh BG1/BG2. D1 09:20, thiết bị gửi lại BG1 dưới cùng định danh, rồi gửi một quan sát B3 xảy ra tại khu chuẩn bị lúc D0 09:40. Không có thay đổi danh tính hay nội dung BG1.

Yêu cầu: dựng tập nhận của từng lần, tập nhận lũy kế và kết quả xử lý hai bản tin đến sau. Nêu tối thiểu hai dữ kiện cần giữ để giải thích vì sao B3 có mặt trong lũy kế nhưng không có trong BG1.

### Bài 3 — Nhận thêm và một phần nhu cầu bị rút

Đơn D3 ban đầu có ba kiện nguyên vẹn C1/C2/C3, COD tương ứng 400.000/250.000/150.000 đồng. Dịch vụ cho lấy và giao tách, phí người gửi trả riêng. Lần đầu nhận C1/C2. Một kiện C4 chứa sản phẩm bổ sung giá 200.000 được người có quyền duyệt thêm rồi nhận trong cùng lần; C3 vẫn ở người gửi. Ngày sau, C3 được chấp thuận rút trước nhận. Về sau, C1/C4 được giao có POD và đã thu đúng phân bổ; C2 bị từ chối và có chứng từ nhận hoàn. Quỹ thực nhận 590.000 đồng từ người thu. Không có khoản thu/nộp khác.

Yêu cầu: lập bảng phạm vi gốc, phạm vi sau thêm, tập đã nhận, rút trước nhận, kết quả giao và ba lớp COD kế hoạch/thực thu/thực nộp. Tính chênh nộp và giải thích hai khoản chưa thu không phải cùng một loại kết quả hàng.

### Bài 4 — Đề nghị rút đến trước chứng từ nhận ngoại tuyến

Danh sách V1 của yêu cầu Q4 có bốn kiện nguyên vẹn, mỗi kiện một sản phẩm: P1 nặng 2 kg/COD 100.000 đồng; P2 3 kg/200.000; P3 4 kg/300.000; P4 5 kg/400.000. Dịch vụ cho lấy và giao tách, phí trả riêng. Bên giao S và người lấy M có quyền xác nhận từng kiện. Các mốc dùng cùng múi giờ; chỉ những xác nhận được nêu dưới đây mới là căn cứ chấp nhận.

| Mốc D0 | Dữ kiện |
|---|---|
| 08:00 | S quét P3 ở khu chuẩn bị; đây chỉ là quan sát, P3 vẫn ở S |
| 08:10 | S/M chấp nhận P1/P2 bằng BG-A trên thiết bị mất mạng; chưa có dữ liệu này tại máy chủ |
| 08:20 | Dịch vụ duyệt thêm X1, 1 kg/COD 150.000 đồng, sau kiểm đủ năng lực; lưu V2 gồm năm kiện, 15 kg, COD 1.150.000 |
| 08:25 | S/M chấp nhận X1 bằng BG-X gửi qua kênh trực tuyến riêng; máy chủ đã nhận và xác minh đúng phạm vi X1 |
| 08:30 | S gửi đề nghị rút P2/P4. Máy chủ chưa biết BG-A, nên hồ sơ đề nghị đang chờ xác minh nhận giữ, chưa được duyệt |
| 08:40 | Máy chủ nhận BG-A cùng bằng chứng và xác minh được bàn giao P1/P2 lúc 08:10 |
| 08:45 | Chỉ P4 được duyệt rút trước nhận vì xác minh vẫn ở S; P2 được chuyển sang yêu cầu chặn/hoàn có người xử lý, chưa có kết quả trả |
| 08:50 | M gửi lại đúng BG-A; bản quan sát P3 lúc 08:00 cũng mới đến máy chủ |
| 09:00 | Lần lấy bổ sung đã duyệt chấp nhận P3 bằng BG-B; máy chủ xác minh lúc 09:10 |

Đến D+1 cuối kỳ, P1/P3/X1 có POD hợp lệ và đã thu đúng phân bổ. P2 vẫn do hãng giữ chờ xử lý yêu cầu chặn/hoàn, chưa giao và chưa thu. P4 chưa từng vào mạng. Quỹ xác nhận thực nhận 640.000 đồng từ người thu; không có khoản tiền khác.

Yêu cầu: (a) lập bảng kết quả có thể báo tại 08:32, 08:50 và 09:10, ghi rõ dữ liệu máy chủ biết, tập nhận có căn cứ và phần còn mở; (b) chốt kết quả của từng kiện tại D+1, bảo toàn số kiện, khối lượng và COD, xác định chiều chênh lệch thay vì mặc định thiếu nộp; (c) chỉ ra ai phải xử lý phần P2/P3/P4 tại 08:50; (d) viết ba tiêu chí nghiệm thu chống rút nhầm phần đã nhận và chống đếm/thu trùng. Không coi đề nghị rút là quyết định, hoặc báo cáo 08:32 là chứng minh P1/P2 chưa bàn giao thực tế.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

1. **Bài 1 — Tách phạm vi trước khi đếm.** Kết quả từng mã như sau; nhân viên chỉ nhận theo quyền đã có, không lấy X1/X2 để bù số lượng.

   | Mã | Thuộc V1? | Kết quả trong L1 | Bên giữ sau mốc đã nêu | Công việc còn lại |
   |---|---|---|---|---|
   | A1 | Có | Đã chấp nhận nhận | Nhân viên lấy | Bàn giao theo chặng tiếp theo |
   | A2 | Có | Đã chấp nhận nhận | Nhân viên lấy | Bàn giao theo chặng tiếp theo |
   | A3 | Có | Chưa nhận, chưa xuất trình | Người gửi | Xác minh giờ sẵn sàng; điều phối giao chủ theo dõi/lịch bổ sung |
   | A4 | Có | Chưa nhận, chưa xuất trình | Người gửi | Xác minh nguyên nhân và phương án tiếp theo |
   | X1 | Không | Chưa được nhận theo L1 | Người gửi | Đối chiếu phân công riêng, chỉ ghép nếu có quyết định hợp lệ |
   | X2 | Không | Chưa có quyền nhận | Người gửi | Làm rõ ý định, hồ sơ và điều kiện trước quyết định bổ sung |

   Ba câu báo cáo có thể là: “L1/V1 đã nhận A1/A2, tức 2/4 kiện trong phạm vi. A3/A4 chưa xuất trình, còn ở người gửi và cần chủ xử lý cùng mốc tiếp theo. X1/X2 ngoài phạm vi L1, chưa được nhận theo lần này và không bù cho hai kiện thiếu.” Số vật thể xuất hiện không thay bằng chứng nhận giữ, vì nhận diện, quyền thực hiện và tập dự kiến là ba điều kiện riêng.

2. **Bài 2 — Hợp tập theo sự việc chấp nhận.**

   | Phạm vi | Tập kiện nhận hợp lệ | Kết luận |
   |---|---|---|
   | BG1, D0 10:00 | B1, B2 | Hai kiện được chấp nhận ở lần đầu |
   | BG2, D1 09:00 | B3 | Một kiện được chấp nhận ở lần bổ sung |
   | Lũy kế sau xác minh BG2 | B1, B2, B3 | Ba kiện khác nhau, không còn phần chưa nhận của V1 |
   | BG1 gửi lại D1 09:20 | Không thêm tập mới | Giữ dấu vết gửi lại, không thêm lần bàn giao hoặc kiện |
   | Quan sát B3 tại D0 09:40 | Không thêm nhận giữ | Bổ sung lịch sử ở người gửi, không chuyển B3 vào BG1 hoặc hạ kết quả D1 |

   Phải giữ mã và mục đích sự kiện, phạm vi BG1/BG2, mốc phát sinh cùng mốc tiếp nhận và chứng từ chấp nhận. B3 nằm trong lũy kế nhờ BG2, không nhờ bản quét cũ đến sau; chỉ sắp theo giờ máy chủ nhận sẽ làm sai quan hệ chứng cứ. Một bản gửi lại khác mã nhưng cùng khẳng định BG1 cũng cần đối chiếu, không mặc định là bàn giao mới.

3. **Bài 3 — Hàng và tiền cần hai bảng đối chiếu.**

   | Lớp phạm vi | Kết quả |
   |---|---|
   | Gốc | C1/C2/C3: ba kiện, COD 800.000 đồng |
   | Sau thêm C4 | C1/C2/C3/C4: bốn kiện, COD 1.000.000 đồng |
   | Đã nhận | C1/C2/C4: ba kiện; không cộng lại khi có bản đồng bộ lặp |
   | Rút trước nhận | C3: một kiện, COD chưa thu 150.000; không có chuỗi hoàn từ hãng |
   | Nhu cầu hiện hành sau rút | C1/C2/C4, COD kế hoạch 850.000; vẫn giữ lịch sử gốc và sau thêm |

   | Kiện hoặc khoản | Kết quả hàng/tiền cuối tình huống | Số tiền liên quan |
   |---|---|---:|
   | C1 | Đã giao, có POD và thu | 400.000 |
   | C4 | Đã giao, có POD và thu | 200.000 |
   | C2 | Đã nhận hoàn có chứng từ, chưa thu | 250.000 chưa thu |
   | C3 | Rút trước nhận, vẫn ở người gửi | 150.000 chưa thu |
   | Tổng thực thu | Hai khoản C1/C4 | 600.000 |
   | Thực nộp được quỹ xác nhận | Chưa suy ra đã chuyển cho chủ hàng | 590.000 |
   | Chênh nộp cần xử lý | 600.000 − 590.000 | 10.000 |

   Sau thêm, 1.000.000 = 600.000 thu + 250.000 không thu của phần hoàn + 150.000 không thu của phần rút. Sau rút, 850.000 = 600.000 thu + 250.000 của phần hoàn. Hai phần chưa thu không phải tiền nhân viên đã thu bị thiếu; C2 từng vào chuỗi nhận giữ rồi hoàn, còn C3 chưa từng vào mạng. Chỉ 10.000 giữa thực thu và quỹ nhận là chênh nộp trong dữ kiện này.

4. **Bài 4 — Báo cáo theo mốc biết dữ liệu và không rút ngược nhận giữ.**

   | Mốc chốt tại máy chủ | Tập nhận đã có căn cứ trong nguồn được chấp nhận | Phần còn phải thể hiện |
   |---|---|---|
   | 08:32 | X1 theo BG-X | P1/P2 chưa có bằng chứng trong nguồn máy chủ, không được khẳng định chưa nhận thực tế; đề nghị rút P2/P4 chờ xác minh. P3 chưa có xác nhận nhận |
   | 08:50 | P1, P2, X1; BG-A xảy ra 08:10 và được biết 08:40 | P3 chưa nhận, ở S; P4 rút trước nhận theo quyết định 08:45; P2 đã nhận, yêu cầu chặn/hoàn chưa có kết quả trả. Gửi lại BG-A và quan sát P3 không tăng tập nhận |
   | 09:10 | P1, P2, P3, X1 | Phần phải lấy hiện hành đã đủ; P4 vẫn là rút trước nhận; P2 vẫn còn công việc chặn/hoàn riêng, không biến thành chưa từng nhận |

   Tại 08:50, điều phối phải giữ chủ theo dõi P3 và chỉ giao lần bổ sung đúng P3; S chuẩn bị/giữ P3 cho đến BG-B. Đầu mối xử lý chặn/hoàn theo dịch vụ chịu trách nhiệm tiếp tục đối với P2, còn bên hãng đang nhận giữ vẫn được ghi rõ theo bằng chứng. P4 do S giữ, phần lấy đã được duyệt rút; không tạo công việc tìm/hoàn P4 trong mạng. M là bên nhận giữ P2 được xác nhận gần nhất tại 08:50 theo BG-A; muốn kết luận đã đổi người giữ hoặc vị trí phải có căn cứ bàn giao/quan sát tiếp theo, không suy từ đề nghị chặn/hoàn.

   | Kiện tại D+1 | Kết quả | Khối lượng thuộc tập đã nhận | COD thực thu |
   |---|---|---:|---:|
   | P1 | Đã giao có POD | 2 kg | 100.000 |
   | P2 | Hãng đang giữ, chờ xử lý chặn/hoàn | 3 kg | 0 |
   | P3 | Đã giao có POD | 4 kg | 300.000 |
   | P4 | Rút trước nhận, S giữ | Không nằm trong tập đã nhận; 5 kg thuộc phần rút | 0 |
   | X1 | Bổ sung được duyệt rồi giao | 1 kg | 150.000 |

   Phạm vi V2 có **5 kiện = 4 đã nhận + 1 rút trước nhận**; **15 kg = 10 kg đã nhận + 5 kg rút**. COD V2 **1.150.000 = 550.000 thực thu + 200.000 của P2 chưa thu + 400.000 rút trước nhận**. COD hiện hành sau rút là 750.000, trong đó 550.000 đã thu và 200.000 chưa thu. Với quỹ nhận 640.000, **chênh lệch là nộp nhiều hơn tổng thực thu 90.000 đồng**, không phải thiếu nộp. Cần mở chênh đối chiếu có người xử lý và kiểm phạm vi chứng từ nộp, không tự ghi tăng thu hoặc gán khoản dư cho P2. Đây là điểm kiểm biên có chủ ý: tiền nộp không phải lúc nào cũng nhỏ hơn tiền thu.

   Ba tiêu chí nghiệm thu: (i) với BG-A chứng minh P2 đã nhận trước đề nghị rút, chỉ mở xử lý sau nhận, không ghi P2 rút trước nhận hoặc xóa BG-A; (ii) gửi lại BG-A và nhập quan sát P3 không tạo thêm nhận giữ, lần lấy hay COD; (iii) sau BG-B, báo đủ bốn kiện hiện hành nhưng giữ P2 chưa giao/chưa thu và chênh quỹ 90.000 riêng, không đóng toàn đơn hoặc cưỡng ép số tiền cân bằng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “thiếu hai kiện nhưng có thêm hai thùng ngoài danh sách” không đủ để kết luận đã nhận đủ?
2. Một dịch vụ cho lấy tách có tự cho phép giao tách và thu COD tách không? Cần kiểm điều gì?
3. Khi nào lần lấy bổ sung làm tổng COD tăng và khi nào không được tăng?
4. Vì sao một biên bản có chữ ký chung vẫn cần chỉ rõ tập kiện và phiên bản danh sách được xác nhận?
5. Tổng lũy kế có thể sai thế nào nếu cộng số lượng tất cả biên bản mà không phân biệt bản gửi lại và sự việc mới?
6. Khác biệt bằng chứng giữa rút trước nhận và nhận hoàn là gì, và vì sao không thể lấy phần COD chưa thu để bù chênh nộp?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Hai thùng ngoài danh sách chưa chứng minh danh tính hoặc quyền nhận của hai kiện đang thiếu. Cần giữ riêng tập dự kiến, tập chấp nhận và ngoài phạm vi; chỉ thay hoặc bổ sung khi có căn cứ đúng nhu cầu, hàng và dịch vụ.
2. Không. Phải kiểm điều kiện giao cuối, phân bổ tiền và sự chấp thuận của đúng bên trong dịch vụ; cho nhận từng phần chỉ xác nhận phương án lấy, không tự sửa điều kiện thu tiền ở lần giao.
3. Tổng có thể tăng khi thêm phần hàng/nghĩa vụ thương mại thật đã được duyệt với phân bổ tiền. Một lần lấy khác cho phần chưa nhận, bản gửi lại hoặc tách bao bì của cùng lượng hàng không tự tạo thêm COD, vì nghĩa vụ hàng chưa tăng.
4. Chữ ký chỉ có giá trị trong phạm vi người ký được phép và thực sự xác nhận. Nếu danh sách được sửa sau đó hoặc có kiện chưa xuất trình, thiếu liên kết phiên bản/tập mã sẽ làm kết quả của phần đã nhận bị kéo sang phần chưa bàn giao.
5. Cùng BG-01 gửi lại có thể bị cộng thành hai bàn giao hoặc một kiện đã nhận xuất hiện trong nhiều bảng lũy kế. Phải hợp tập theo sự việc và phạm vi đã chấp nhận; hai sự kiện khác mã cũng có thể chỉ lặp cùng một kết quả, nên cần đối chiếu căn cứ.
6. Rút trước nhận cần chứng minh phần hàng chưa vào hãng và có quyết định thu hẹp nhu cầu; nhận hoàn cần chuỗi nhận giữ trước đó cùng chứng từ trả về đúng bên. COD chưa thu thuộc nghĩa vụ chưa phát sinh thực thu, còn chênh nộp so thực thu với tiền đã nộp; trộn chúng sẽ vừa sai kết quả hàng vừa che chênh tiền thật.

</details>

## Checklist nghiệm thu

- [ ] Tập dự kiến gắn đúng yêu cầu, vận đơn, lần lấy và phiên bản; báo cáo không sửa lịch sử theo số thực nhận.
- [ ] Mỗi kiện được tính nhận có danh tính, bên giao/nhận, mốc và chứng từ chấp nhận đúng phạm vi.
- [ ] Phần chưa nhận nêu nguyên nhân đang biết, người giữ, chủ công việc và mốc xử lý tiếp; chưa nhận không tự thành mất hàng.
- [ ] Vật thể/kiện ngoài danh sách được phân loại riêng, không bù thiếu bằng tổng số thùng xuất hiện.
- [ ] Mọi phần bổ sung có quyền yêu cầu, điều kiện dịch vụ, kiểm tải/lịch, phiên bản và phân bổ COD trước khi nhận.
- [ ] Điều kiện lấy tách được kiểm riêng với giao/thu tách; nếu không được phép thì nhánh chờ/không nhận có người chịu trách nhiệm.
- [ ] Lũy kế dùng tập nhận hợp lệ; gửi lại, nhãn thay và sự kiện quan sát đến muộn không làm tăng số nhận hoặc nghĩa vụ tiền.
- [ ] Rút trước nhận, chặn/hoàn sau nhận và nhận hoàn có bằng chứng riêng; không dùng giảm dự kiến để xóa kiện hãng đang giữ.
- [ ] COD kế hoạch, phần chưa thu, thực thu và thực nộp được đối chiếu đúng kỳ/phạm vi; chênh có đầu mối xử lý, kể cả trường hợp quỹ ghi nhiều hơn thu.
- [ ] Tổng hợp đơn/vận đơn giữ được kết quả hỗn hợp và phần còn mở; đóng công việc lấy không tự đóng giao hàng hoặc đối soát tiền.

## 9. Ghi nhớ khi chốt một lần lấy không trọn đơn

Hãy đọc kết quả bằng bốn câu hỏi: **đang đối chiếu danh sách phiên bản nào; đúng những kiện nào đã được chấp nhận; phần còn lại ở ai và chờ quyết định gì; hàng cùng tiền sẽ được tổng hợp ra sao**. Nếu một báo cáo chỉ trả lời “đã lấy ba kiện”, nó chưa đủ để vận hành trường hợp dự kiến năm kiện nhưng có thêm hàng ngoài danh sách.

Thiếu kiện không tự thành mất hàng, hàng bổ sung không tự thành hàng được nhận và lấy tách không tự cho phép thu COD tách. Mỗi thay đổi cần đúng phạm vi và đúng căn cứ. Giữ lịch sử đã chốt, chốt phần thực nhận bằng bằng chứng, rồi giao rõ công việc tiếp theo cho phần chưa hoàn thành.

## Tài liệu tham khảo

- [GS1 Logistic Label Guideline](https://ref.gs1.org/guidelines/logistic-label/): tra cứu nhận diện đơn vị logistics, liên kết thông tin với nhãn và bảo toàn định danh qua đổi phần nhãn. Tài liệu không quy định chính sách lấy tách hay COD giả định của bài.
- [GS1 EPCIS Standard](https://ref.gs1.org/standards/epcis/2.0.1/): đối chiếu mô hình sự kiện theo đối tượng, bối cảnh, thời điểm phát sinh và thời điểm ghi nhận khi giải thích dữ liệu đến muộn hoặc gửi lại. Việc có sự kiện không thay thế thẩm quyền chấp nhận bàn giao riêng của doanh nghiệp.
- [GS1 Core Business Vocabulary Standard](https://ref.gs1.org/standards/cbv/): tra cứu từ vựng bước nghiệp vụ khi phân biệt quan sát, nhận và các công đoạn khác giữa các bên. Cần thống nhất phạm vi ý nghĩa với đối tác, không lấy một tên bước làm chứng minh đã nhận đủ mọi kiện.
