# Theo dõi thông báo cập nhật hành trình bị thiếu hoặc bị gửi lại

> **Trọng tâm bài học:** Theo dõi từ bằng chứng quét mã, kết quả lần giao và POD đến nghĩa vụ thông báo cho từng bên nhận, thay vì chỉ đếm số lần gửi. **Nguyên tắc cốt lõi:** Thông báo thiếu cần được khôi phục từ sự kiện hợp lệ; thông báo gửi lại hoặc đến muộn không được tạo thêm lần giao, khoản COD hay làm sai trách nhiệm bàn giao.

## Mục tiêu học tập

- Phân biệt sự kiện nguồn, nghĩa vụ thông báo và lần gửi theo đúng đơn hàng, vận đơn, kiện hàng và lần giao.
- Xác định điểm gián đoạn bằng bằng chứng tại khâu tạo, gửi, tiếp nhận, áp dụng và hiển thị.
- Thiết kế quy tắc xử lý thiếu, trùng và sai thứ tự mà không nhân đôi tác động giao nhận hoặc COD.
- Tính tỷ lệ áp dụng đúng hạn trên tập nghĩa vụ đến hạn, tách độ trễ ngoại tuyến khỏi độ trễ tích hợp.
- Viết tiêu chí nghiệm thu có thể đối chiếu bằng nhật ký quét, POD, hồ sơ hành trình và bảng kê COD.

## 1. Bài toán vận hành cần giải quyết

Một kiện hàng đã được quét rời kho nhưng màn hình của bên bán vẫn ghi “đang ở kho”. Một lần giao đã được xác nhận thành công, nhưng người nhận nhận hai tin giống nhau. Hai hiện tượng này không đủ để kết luận rằng kho chưa xuất hàng hoặc nhân viên giao hàng đã giao hai lần. Chúng có thể xuất phát từ việc thông báo hành trình chưa đến nơi, đến chậm, được gửi lại hoặc được tiếp nhận nhưng chưa áp dụng vào hồ sơ hành trình.

Trong phạm vi phân tích nghiệp vụ logistics, nhiệm vụ của BA là xác định:

- Chuyển động hoặc kết quả giao nhận nào thực sự xảy ra và có bằng chứng gì.
- Sau sự kiện đó, bên nào cần biết, cần biết đến mức chi tiết nào và trước thời hạn nào.
- Thông báo đang dừng ở khâu tạo, gửi, nhận, kiểm tra, áp dụng hay hiển thị.
- Khi thông báo được gửi lại, hệ thống được bổ sung điều gì và tuyệt đối không được làm lặp điều gì.
- Ai xử lý chênh lệch và bằng chứng nào đủ để đóng một vụ việc.

Bài học tập trung vào thông báo giữa hệ thống kho, điều phối giao nhận, cổng tích hợp và hệ thống của đối tác; đồng thời xét tác động đến màn hình tra cứu, tin nhắn khách hàng và đối soát COD. Các tình huống chỉ liên quan hàng hóa thông thường và việc khắc phục thiếu, trùng thông báo ngoài ý muốn trong phạm vi được phép. Không coi việc tạo dữ liệu giả hay tự thay đổi bằng chứng giao nhận là cách sửa lỗi thông báo.

Kết quả cần hướng tới không phải “không bao giờ gửi trùng”, mà là **hành trình cuối cùng đúng, trách nhiệm bàn giao không bị mất và tác động nghiệp vụ không bị thực hiện nhiều lần**.

## 2. Xác định đúng đối tượng trước khi tìm thông báo thiếu

### 2.1. Bốn đối tượng không được dùng thay cho nhau

| Đối tượng | Ý nghĩa trong phân tích | Rủi ro nếu dùng nhầm làm khóa theo dõi |
|---|---|---|
| Đơn hàng | Nhu cầu mua bán, có thể tách nhiều đợt thực hiện | Một thông báo về một kiện bị hiểu thành toàn bộ đơn đã giao |
| Kiện hàng | Đơn vị vật lý được đóng gói và quét qua các điểm xử lý | Hai kiện cùng đến một kho bị gom thành một thông báo trùng |
| Vận đơn | Hồ sơ dịch vụ vận chuyển, có quan hệ với một hoặc nhiều kiện theo mô hình đã thỏa thuận | Trạng thái tổng hợp của vận đơn che khuất kiện còn tồn |
| Lần giao | Một nỗ lực giao cụ thể, có thời điểm, người thực hiện và kết quả riêng | Lần giao lại hợp lệ bị loại nhầm vì cùng vận đơn và cùng loại kết quả |

BA phải làm rõ quan hệ thực tế của đơn vị vận hành, không mặc định mọi đơn hàng đều có đúng một vận đơn hoặc mọi vận đơn đều có đúng một kiện. Khi chia kiện, tách vận đơn hoặc đổi mã nhãn, cần giữ được liên kết cũ và mới để tìm đủ bằng chứng.

Ví dụ: vận đơn `VD-410` gồm `K410-1` và `K410-2`. Trong lần giao `LG-01`, kiện thứ nhất được nhận, kiện thứ hai bị từ chối. Thông báo “kiện K410-1 đã giao” không phải thông báo “vận đơn VD-410 đã giao đủ”. Nếu bên nhận chỉ lưu mã vận đơn, họ có thể đóng toàn bộ hồ sơ sau thông báo đầu tiên rồi loại nhầm thông báo kiện thứ hai.

### 2.2. Sự kiện nghiệp vụ khác lần truyền thông báo

**Sự kiện nghiệp vụ** là điều đã xảy ra với hàng hóa hoặc trách nhiệm xử lý: nhận bàn giao, quét đến trung tâm, xuất chuyến, giao một kiện, ghi nhận giao không thành công hoặc nhận hàng hoàn.

**Thông báo** là cách một hệ thống cung cấp thông tin về sự kiện đó cho một bên nhận. Cùng một sự kiện có thể cần nhiều thông báo cho nhiều bên, và một thông báo có thể có nhiều lần gửi.

Cần tách ít nhất ba cấp nhận diện:

1. Mã sự kiện nghiệp vụ, ví dụ `EV-410-03`.
2. Mã thông báo dành cho một bên nhận, ví dụ `TB-410-03-SHOP`.
3. Mã lần gửi, ví dụ `GT-901`, `GT-902`.

Hai lần gửi cùng thông báo không tạo ra hai lần giao. Ngược lại, hai sự kiện khác nhau có cùng tên trạng thái không nhất thiết là trùng. Kiện có thể đến cùng trung tâm ở một chặng đi và sau đó ở chặng hoàn; phải xét chặng vận chuyển, chiều đi/hoàn và bằng chứng bàn giao.

## 3. Vẽ đường đi của thông tin và điểm kiểm soát

Một luồng tham khảo:

```mermaid
flowchart TD
    A["Quét mã, kết quả lần giao và POD"] --> B["Nguồn lưu sự kiện hợp lệ"]
    B --> C["Xác định nghĩa vụ theo sự kiện và bên nhận"]
    C --> D["Tạo thông báo và ghi từng lần gửi"]
    D --> E["Bên nhận lưu xác nhận tiếp nhận"]
    E --> F{"Đủ tham chiếu và nội dung nhất quán?"}
    F -->|Không| G["Chờ hồ sơ hoặc mở xác minh có người phụ trách"]
    G -->|Đã xác minh hợp lệ| F
    F -->|Có| H{"Sự kiện đã được áp dụng?"}
    H -->|Có| I["Liên kết bản gốc, không lặp tác động"]
    H -->|Chưa| J["Áp dụng lịch sử theo thời điểm xảy ra"]
    J --> K["Tổng hợp trạng thái kiện, vận đơn và tác động COD"]
    I --> L["Đối chiếu kết quả và đóng nghĩa vụ có bằng chứng"]
    K --> L
```

Mỗi mũi tên là một chỗ có thể bị chậm hoặc gián đoạn. Việc điều tra không nên chỉ hỏi “đã gọi tích hợp chưa?” mà phải hỏi đến điểm xử lý mà hai bên thực sự cam kết.

| Điểm kiểm soát | Cần xác minh | Bằng chứng có ích |
|---|---|---|
| Ghi nghiệp vụ | Sự kiện đã được lưu bền vững hay mới nằm trên thiết bị mất kết nối? | Nhật ký quét mã, bản ghi đồng bộ, hồ sơ lần giao |
| Tạo thông báo | Sự kiện có thuộc phạm vi phải thông báo cho bên này không? | Quy tắc phát thông báo, danh sách thông báo dự kiến |
| Gửi | Có lần gửi nào, kết quả và thời gian ra sao? | Nhật ký gửi, mã tương quan, lý do thất bại |
| Tiếp nhận | Bên nhận có ghi nhận yêu cầu hay chỉ phía gửi báo đã gửi? | Xác nhận tiếp nhận gắn mã thông báo |
| Áp dụng | Dữ liệu có được chấp nhận vào hồ sơ hành trình không? | Kết quả xử lý, mã hồ sơ đích, lý do từ chối/chờ |
| Sử dụng | Màn hình, báo cáo và tác động tiếp theo đã phản ánh đúng chưa? | Bản ghi hành trình đích, nhật ký tin nhắn, đối chiếu COD |

Một phản hồi kỹ thuật cho biết “đã nhận” không tự động chứng minh trạng thái đã đổi. Hệ thống bên nhận có thể nhận vào hàng chờ, sau đó từ chối vì chưa biết mã kiện. BA cần ghi rõ ý nghĩa từng loại xác nhận và cách truy vấn kết quả sau cùng; không gộp tất cả vào một cột “thành công”.

### Hai mốc thời gian tối thiểu

- **Thời điểm xảy ra:** lúc quét, bàn giao hoặc giao nhận thực sự diễn ra theo bằng chứng nguồn.
- **Thời điểm hệ thống nhận:** lúc sự kiện hoặc thông báo được lưu tại hệ thống đang xét.

Có thể bổ sung thời điểm tạo thông báo, gửi, áp dụng và hiển thị. Cần thống nhất múi giờ, độ chính xác và cách ghi nhận đồng hồ thiết bị chưa được xác minh. Sự kiện được đồng bộ sau khi có mạng không được tự đổi thành “vừa mới giao” chỉ vì giờ nhận muộn.

Độ trễ hiển thị có thể bao gồm cả thời gian thiết bị ngoại tuyến lẫn thời gian truyền giữa các hệ thống. Muốn quy trách nhiệm đúng, BA phải tách hai khoảng này thay vì quy toàn bộ cho cổng tích hợp.

## 4. Nhận diện thiếu, chậm, gửi lại và trùng

### 4.1. Khi nào gọi là thiếu?

Thông báo chỉ được coi là cần điều tra thiếu khi đã xác định đủ:

1. Có sự kiện nguồn hợp lệ hoặc có dấu hiệu nghiệp vụ cần kiểm chứng.
2. Quy tắc nghiệp vụ yêu cầu thông báo cho bên nhận đang xét.
3. Đã hết cửa sổ chờ phù hợp với loại sự kiện và điều kiện vận hành.
4. Chưa có bằng chứng bên nhận đã áp dụng thông báo, hoặc đã có chênh lệch cần xử lý.

Nếu chưa biết nhân viên đã quét hay chưa, đó có thể là **thiếu bằng chứng nghiệp vụ**, không phải chắc chắn thiếu thông báo. Nếu đối tác không đăng ký nhận một loại cập nhật trung gian, thiếu bản tin đó tại đối tác không phải lỗi truyền.

Các ngưỡng như “cảnh báo sau 10 phút” phải được thỏa thuận theo tuyến, sự kiện, khung giờ và khả năng hoạt động ngoại tuyến. Không dùng một ngưỡng duy nhất cho quét tại kho có kết nối ổn định và bằng chứng giao hàng từ thiết bị đang ngoài vùng phủ sóng.

### 4.2. Bốn kiểu lặp cần xử lý khác nhau

| Kiểu lặp | Ví dụ | Cách hiểu nghiệp vụ |
|---|---|---|
| Gửi lại cùng thông báo | Mất xác nhận nên có hai lần gửi cùng mã thông báo | Có thể cần thiết để hoàn tất cung cấp thông tin; chỉ áp dụng tác động một lần |
| Nhận cùng sự kiện qua hai kênh đã được phép | Bản tin trực tiếp đến trước, tệp đối soát đến sau | Đối chiếu thành một sự kiện; không tạo lại giao hàng hoặc khoản thu |
| Quét vật lý lặp ngoài ý muốn | Nhân viên quét hai lần khi kiện không thay đổi điểm bàn giao | Giữ dấu vết quét, xác định có thực sự phát sinh hai sự kiện hay không |
| Hoạt động mới nhưng nhìn giống | Kiện được giao lại trong `LG-02` sau `LG-01` thất bại | Là hoạt động mới, không được loại bỏ chỉ vì cùng mã vận đơn và tên trạng thái |

“Mã thông báo khác nhau” cũng chưa chứng minh hai hoạt động nghiệp vụ khác nhau. Một lỗi nguồn có thể tạo hai thông báo cho cùng một lần quét. Khi thiếu mã sự kiện nguồn đáng tin cậy, hệ thống nên đưa vào đối chiếu theo khóa nghiệp vụ và bằng chứng, không tùy tiện gộp các bản ghi chỉ vì chúng nằm gần nhau về thời gian.

### 4.3. Sai thứ tự không đồng nghĩa sai sự thật

Bản tin “đang giao” có thể đến sau “đã giao” do mất kết nối. Nếu bằng chứng xác nhận cả hai là hợp lệ, hành trình cần lưu được mốc đi giao trước đó nhưng trạng thái hiện tại không được lùi thành đang giao.

Tuy nhiên, không nên đặt quy tắc “trạng thái chỉ được tăng” cho toàn bộ vòng đời. Hàng đã giao có thể phát sinh nhận lại hoặc hoàn theo quy trình riêng. BA phải mô tả các nhánh nghiệp vụ, điều kiện chuyển, đối tượng và bằng chứng cần có. Tên trạng thái hoặc số thứ tự của trạng thái không đủ để quyết định.

## 5. Thiết kế sổ theo dõi thông báo cho vận hành

### 5.1. Những dữ liệu cần tra cứu được

Không nhất thiết hiển thị mọi trường trên cùng một màn hình. Tuy nhiên, một hồ sơ điều tra cần nối được các nhóm dữ liệu sau:

| Nhóm | Dữ liệu tối thiểu cần làm rõ | Mục đích |
|---|---|---|
| Đối tượng hàng hóa | Đơn hàng, vận đơn, kiện, chặng, chiều vận chuyển | Không xử lý nhầm kiện hoặc nhánh hoàn |
| Sự kiện nguồn | Mã sự kiện, loại sự kiện, nơi xảy ra, thời điểm xảy ra, hệ thống nguồn | Tìm lại sự thật nghiệp vụ |
| Lần giao | Mã lần giao, kết quả theo kiện, người/bộ phận chịu trách nhiệm | Phân biệt giao lại và thông báo lặp |
| Phân phối | Mã thông báo, bên nhận, phiên bản thỏa thuận dữ liệu, thời điểm tạo | Xác định chính xác nghĩa vụ thông báo |
| Từng lần gửi | Mã lần gửi, thời điểm, kết quả, mã tương quan, nguyên nhân lỗi | Theo dõi việc gửi lại ngoài ý muốn và khôi phục |
| Kết quả bên nhận | Nhận lúc nào, áp dụng lúc nào, kết quả và lý do | Phân biệt đã gửi với đã áp dụng |
| Bằng chứng | Tham chiếu nhật ký quét, biên bản bàn giao, bằng chứng giao hàng, bảng kê COD | Chứng minh quyết định đóng hoặc sửa chênh lệch |
| Xử lý ngoại lệ | Người phụ trách, hạn xử lý, quyết định, lịch sử thay đổi | Không để vụ việc rơi giữa hai bộ phận |

Ưu tiên lưu tham chiếu có phân quyền đến bằng chứng. Không nhân bản tràn lan ảnh người nhận, chữ ký, số điện thoại hoặc chi tiết tiền thu lên nhật ký tích hợp. Nhân viên theo dõi truyền thông báo chỉ cần dữ liệu đủ để truy vết; quyền xem bằng chứng đầy đủ phải phù hợp nhiệm vụ.

### 5.2. Trạng thái theo dõi nên tách theo nghĩa

Một mô hình dễ vận hành là tách:

- **Phân phối:** chưa tạo, chờ gửi, đang chờ xác nhận, gửi lỗi, đã tiếp nhận.
- **Áp dụng nghiệp vụ:** chưa biết kết quả, chờ tham chiếu, đã áp dụng, đã đối chiếu là trùng, từ chối có lý do, cần xác minh.
- **Vụ việc:** mới phát hiện, đang xử lý, chờ đơn vị nguồn, chờ đối tác, đã đối chiếu xong.

Không dùng trạng thái “đã xử lý” cho cả thông báo đã áp dụng thành công và thông báo bị loại vì thiếu mã kiện. Một thông báo trùng được đối chiếu và bỏ qua tác động có thể kết thúc hợp lệ, nhưng vẫn cần nhìn thấy nó khác với bản ghi lần đầu đã làm đổi hành trình.

### 5.3. Định nghĩa tập thông báo dự kiến

Muốn đo thiếu, cần biết lẽ ra phải có bao nhiêu thông báo. Với mỗi sự kiện nguồn hợp lệ, xác định:

```text
Sự kiện nguồn + quy tắc phạm vi + bên nhận + thời điểm hiệu lực thỏa thuận
                         |
                         v
             Một nghĩa vụ thông báo cần theo dõi
```

Đây là đơn vị đếm nghiệp vụ. Hai lần gửi cho cùng một nghĩa vụ không làm mẫu số tăng thành hai. Một sự kiện cần gửi cho ba đối tác tạo ba nghĩa vụ riêng; một đối tác đã nhận không chứng minh hai đối tác còn lại đã nhận.

Nếu thay đổi cấu hình nhận thông báo giữa ngày, cần lưu thời điểm hiệu lực. Không lấy cấu hình hiện tại để suy ngược rằng mọi sự kiện hôm trước đều bắt buộc gửi, trừ khi có thỏa thuận bổ sung dữ liệu quá khứ.

## 6. Quy tắc khôi phục mà không tạo tác động lặp

### 6.1. Nguyên tắc áp dụng một lần về mặt nghiệp vụ

Cùng sự kiện được cung cấp lại không được làm phát sinh thêm:

- Một kiện đã giao hoặc một lần giao mới.
- Một lần chuyển trách nhiệm kho/giao nhận mới.
- Một tin báo khách hàng giống hệt nếu nghiệp vụ không yêu cầu báo lại.
- Một khoản COD phải thu, khoản đã thu, hoặc dòng thanh toán mới.
- Một chứng từ hoặc một chỉ tiêu sản lượng mới cho cùng hoạt động.

Đây là yêu cầu về kết quả nghiệp vụ. BA không cần chọn cấu trúc lưu trữ hay cơ chế kỹ thuật cụ thể, nhưng phải làm rõ phạm vi nhận diện trùng, thời gian lưu dấu xử lý và cách chứng minh đã không tạo tác động lần hai. Không hứa “chỉ gửi đúng một lần” khi việc mất xác nhận có thể buộc gửi lại.

### 6.2. Bảng quyết định tham khảo

| Điều kiện quan sát | Quyết định được phép theo quy trình | Kết quả cần bảo vệ |
|---|---|---|
| Có sự kiện hợp lệ, chưa tạo thông báo bắt buộc | Khôi phục thông báo từ sự kiện nguồn đã được duyệt | Không tạo sự kiện giao nhận mới |
| Đã gửi, chưa rõ bên nhận đã áp dụng | Tra cứu kết quả bằng mã tương quan trước; nếu vẫn chưa xác định thì gửi lại theo thỏa thuận | Chấp nhận khả năng nhận lặp nhưng tác động chỉ một lần |
| Bên nhận xác nhận đã áp dụng | Đóng nghĩa vụ thông báo khi có đủ bằng chứng; điều tra riêng nếu màn hình chưa cập nhật | Không gửi lại chỉ để làm mới màn hình một cách mù quáng |
| Bên nhận báo trùng cùng sự kiện và đã có bản ghi gốc | Liên kết với bản gốc và kết thúc theo diện trùng | Không thay thế lịch sử bằng bản gửi lại |
| Cùng mã sự kiện nhưng dữ liệu nghiệp vụ khác nhau | Tạm dừng áp dụng phần mâu thuẫn, chuyển xác minh nguồn | Không âm thầm chọn bản đến sau |
| Thiếu mã kiện vì hồ sơ tham chiếu đến muộn | Chờ hoặc xử lý hồ sơ tham chiếu theo quy trình, rồi khôi phục nghĩa vụ bị vướng | Không tự tạo kiện giả để vượt lỗi |
| Có POD nhưng số tiền không khớp bảng kê COD | Xử lý trạng thái giao theo bằng chứng hợp lệ và mở vụ việc COD riêng | Không coi thiếu tiền là thiếu thông báo giao hàng |
| Không có bằng chứng nguồn chứng minh giao thành công | Chuyển kho/giao nhận xác minh, không tự tạo thông báo thành công | Không biến nghi vấn thành sự thật nghiệp vụ |

Các quyết định trên phải gắn quyền thực hiện. Nhân viên chăm sóc khách hàng có thể tra cứu và mở vụ việc; người được phân quyền mới được yêu cầu khôi phục thông báo hoặc xác nhận điều chỉnh nghiệp vụ. Việc sửa nội dung sai phải đi theo quy trình điều chỉnh có dấu vết, không sửa bản cũ đến mức mất lịch sử.

### 6.3. Hết hạn lưu dấu xử lý là một yêu cầu nghiệp vụ

Nếu bên gửi có thể cung cấp lại dữ liệu trong nhiều ngày nhưng bên nhận chỉ nhớ mã đã xử lý trong vài giờ, việc gửi lại hợp lệ có thể tạo tác động trùng. Hai bên phải thống nhất thời gian lưu dấu dựa trên cửa sổ khôi phục, đối soát và yêu cầu lưu hồ sơ của dịch vụ.

Với dữ liệu cũ ngoài cửa sổ đã thỏa thuận, nên có quy trình đối chiếu và phê duyệt riêng trước khi áp dụng. Không tự xem dữ liệu cũ là mới. Đây là kiểm soát an toàn vận hành, không phải lý do bỏ qua chênh lệch chưa được giải quyết.

## 7. Sản phẩm mẫu: theo dõi giao một phần và mất kết nối

### 7.1. Dữ kiện học tập

Toàn bộ mã và dữ kiện dưới đây là giả định để luyện phân tích, không đại diện một nhà vận chuyển cụ thể.

Ngày `10/06/2026`, đơn `DH-410` có vận đơn `VD-410` gồm hai kiện. Theo thỏa thuận trong tình huống này, COD được phân bổ cố định theo kiện và chỉ thu cho kiện được người nhận chấp nhận:

| Kiện | COD phải thu khi giao thành công | Kết quả lần giao `LG-01` |
|---|---:|---|
| `K410-1` | 300.000 đồng | Người nhận nhận hàng; có POD xác nhận một kiện |
| `K410-2` | 450.000 đồng | Người nhận từ chối; nhân viên vẫn giữ kiện |
| Tổng | 750.000 đồng nếu cả hai kiện được nhận | Chỉ giao một phần |

POD là bằng chứng giao hàng. Trong tình huống này POD tham chiếu rõ `VD-410`, `K410-1`, `LG-01`, thời điểm giao và số tiền ghi nhận 300.000 đồng. Không suy rộng cơ chế phân bổ COD này cho mọi dịch vụ; dịch vụ khác có thể không cho phép giao một phần.

Cả hai kiện rời điểm phát lúc 08:00. Thiết bị ghi nhận kết quả lần giao lúc 09:00 nhưng mất kết nối đến 09:08. Thời gian trong ví dụ cùng một múi giờ và đồng hồ thiết bị đã được xác minh. Bên bán phải nhận các cập nhật theo kiện. Thỏa thuận minh họa yêu cầu áp dụng trong 10 phút từ lúc sự kiện được lưu tại hệ thống nguồn trung tâm; thời gian thiết bị chưa đồng bộ được theo dõi riêng.

### 7.2. Sự kiện nguồn và nghĩa vụ thông báo

| Mã sự kiện | Thời điểm xảy ra | Nguồn trung tâm lưu lúc | Nội dung có bằng chứng | Thông báo cho bên bán |
|---|---|---|---|---|
| `EV-410-01` | 08:00 | 08:01 | `K410-1` rời điểm phát, thuộc `LG-01` | `TB-01` |
| `EV-410-02` | 08:00 | 08:01 | `K410-2` rời điểm phát, thuộc `LG-01` | `TB-02` |
| `EV-410-03` | 09:00 | 09:08 | `K410-1` giao thành công, POD, COD ghi nhận 300.000 đồng | `TB-03` |
| `EV-410-04` | 09:00 | 09:08 | `K410-2` giao không thành công, lý do từ chối | `TB-04` |

Các sự kiện rời điểm phát dựa trên nhật ký quét xuất phát; kết quả giao dựa trên hồ sơ lần giao và POD tương ứng. Đây là bốn sự kiện, không phải bốn lần giao.

### 7.3. Nhật ký truyền và tình trạng quan sát lúc 09:20

| Thông báo | Nhật ký gửi và xác nhận | Tình trạng bên nhận |
|---|---|---|
| `TB-01` | Gửi 08:02, bên nhận lưu vào hàng chờ nhưng chưa áp dụng vì lỗi xử lý; áp dụng lúc 09:12 sau khi khôi phục | Có mốc rời điểm phát đến muộn trong lịch sử của `K410-1` |
| `TB-02` | Gửi 08:02, áp dụng 08:03 | `K410-2` có mốc rời điểm phát |
| `TB-03` | Gửi 09:09, áp dụng 09:10 nhưng xác nhận bị thất lạc; gửi lại 09:11, bên nhận ghi nhận trùng lúc 09:12 | Chỉ có một mốc giao thành công cho `K410-1`; chỉ một tin báo giao kiện này |
| `TB-04` | Không có thông báo được tạo do lỗi xử lý sau khi lưu sự kiện nguồn | `K410-2` vẫn hiển thị đang giao |

Bảng kê COD cuối ca cho `LG-01` ghi số tiền nhân viên nộp là **280.000 đồng**, trong khi POD và hồ sơ ghi nhận thu cho `K410-1` đều là **300.000 đồng**. Chưa có dữ kiện xác định nguyên nhân chênh lệch.

### 7.4. Phân tích cần rút ra

**Với `TB-01`:** lỗi nằm sau tiếp nhận và trước áp dụng, không phải chưa gửi. Thông báo trễ phải bổ sung lịch sử nhưng không kéo `K410-1` từ đã giao về đang giao. Từ 08:01 đến 09:12 là 71 phút, vượt ngưỡng minh họa 10 phút dù cuối cùng đã áp dụng thành công. Khôi phục được dữ liệu không xóa đi việc trễ cam kết.

**Với `TB-03`:** một sự kiện, một nghĩa vụ thông báo, hai lần gửi và một lần áp dụng nghiệp vụ. Gửi lại không tạo thêm 300.000 đồng đã thu, không tạo `LG-02` và không báo khách lần hai. Xác nhận trùng cần nối được về bản ghi đã áp dụng, không chỉ trả một nhãn “trùng” không thể kiểm chứng.

**Với `TB-04`:** có sự kiện nguồn và nghĩa vụ phải báo nhưng chưa tạo thông báo tương ứng trong luồng thực thi. Lúc 09:20 đã qua 12 phút từ lúc nguồn trung tâm lưu, nên vượt ngưỡng 10 phút của tình huống. Cần khôi phục thông báo theo sự kiện có sẵn, không yêu cầu nhân viên giao hàng thực hiện lại lần giao. Chỉ gửi lại các thông báo đã tồn tại sẽ không sửa được lỗi chưa từng tạo thông báo này.

**Với trạng thái tổng hợp:** vận đơn và đơn hàng chưa được đóng là giao đủ. Cần phản ánh `K410-1` đã giao, `K410-2` giao không thành công và đang chờ quyết định tiếp theo. Việc đưa kiện còn lại đi giao lại cần quyết định nghiệp vụ và một mã lần giao mới; không tự phát sinh vì bản tin bị thiếu.

**Với COD:** số tiền phải thu cho phần đã giao là 300.000 đồng, không phải toàn bộ 750.000 đồng. Chênh lệch giữa tiền ghi nhận thu và tiền nộp cuối ca là:

```text
300.000 - 280.000 = 20.000 đồng thiếu nộp cần xác minh
```

Khoản 450.000 đồng của kiện chưa được nhận không phải tiền đã thu còn thiếu nộp. Thông báo trùng `TB-03` cũng không làm số đã thu thành 600.000 đồng. Sau khi khôi phục đủ hành trình, vụ việc chênh lệch 20.000 đồng vẫn phải mở cho đến khi được đối soát theo thẩm quyền. Không kết luận gian lận hoặc tự điều chỉnh tiền chỉ từ dữ kiện trên.

### 7.5. Sản phẩm đầu ra: sổ đối chiếu và bộ quy tắc chốt yêu cầu

Sổ sau chốt tình trạng thông báo tại **09:20**, không phải cam kết rằng mọi lỗi đã được sửa. Mỗi dòng nối một sự kiện với một bên nhận; các lần gửi nằm dưới dòng đó, không tạo thêm nghĩa vụ. Phần COD được bổ sung khi có bảng kê cuối ca, không giả định tiền nộp cuối ca đã được biết vào 09:20.

| Nghĩa vụ cho bên bán | Hạn áp dụng | Kết quả đã chứng minh | Quyết định và bằng chứng để kết thúc |
|---|---|---|---|
| `EV-410-01` / `TB-01` / `K410-1` | 08:11 | Áp dụng 09:12; hoàn tất muộn | Lưu kết quả áp dụng và hành trình có mốc 08:00; xác minh trạng thái hiện tại vẫn đã giao; giữ số đo 71 phút từ nguồn đến áp dụng và kết quả quá hạn |
| `EV-410-02` / `TB-02` / `K410-2` | 08:11 | Áp dụng 08:03; đúng hạn | Lưu xác nhận áp dụng gắn đúng sự kiện và kiện; không cần gửi lại |
| `EV-410-03` / `TB-03` / `K410-1` | 09:18 | Áp dụng 09:10; lần gửi sau được đối chiếu là trùng | Nối hai lần gửi với bản áp dụng gốc; đối chiếu đúng một mốc giao, một tin báo và 300.000 đồng ghi nhận thu |
| `EV-410-04` / chưa tạo `TB-04` / `K410-2` | 09:18 | Quá hạn, bên bán chưa biết kết quả từ chối | Mở việc cho đơn vị tích hợp nguồn; khôi phục thông báo từ sự kiện có sẵn; chỉ đóng khi bên nhận áp dụng đúng kết quả `LG-01` và tổng hợp lại vận đơn |

Bộ yêu cầu đầu-cuối cho dòng còn mở được chốt như sau:

| Mã | Quy tắc / tiêu chí kết quả bàn giao |
|---|---|
| R-01 | Đầu vào là `EV-410-04`, `VD-410`, `K410-2`, `LG-01`, thời điểm xảy ra 09:00 và lý do từ chối đã có trong hồ sơ nguồn; không yêu cầu quét hoặc thực hiện lần giao lại |
| R-02 | Người được phân quyền khôi phục thông báo cho đúng bên bán theo thỏa thuận đang có hiệu lực; lưu người thao tác, mã thông báo và kết quả tiếp nhận/áp dụng |
| R-03 | Khi bên bán áp dụng kết quả, `K410-2` thể hiện giao không thành công; `K410-1` vẫn đã giao; `VD-410` và `DH-410` thể hiện giao một phần, chưa đóng giao đủ |
| R-04 | Nếu thông báo khôi phục được cung cấp lại trong phạm vi thỏa thuận, các lần nhận phải nối về cùng sự kiện; không tạo lần giao mới, tin báo trùng hoặc ghi nhận COD mới |
| R-05 | Nếu cùng mã nhưng nội dung khác kết quả nguồn, dừng áp dụng phần mâu thuẫn và chuyển người phụ trách nguồn xác minh; không dùng bản đến sau để ghi đè lịch sử |
| R-06 | Sau khôi phục, vận hành đối chiếu nhật ký nguồn, lịch sử thông báo và hồ sơ đích rồi đóng riêng vụ việc thông báo; vụ việc thiếu nộp 20.000 đồng vẫn chuyển bộ phận đối soát COD xử lý có thẩm quyền |

Ba lựa chọn thiết kế then chốt là: **đếm theo sự kiện–bên nhận** để không bỏ sót thông báo chưa tạo; **giữ kết quả theo kiện và lần giao** để giao một phần không bị đóng thành giao đủ; **tách kết quả áp dụng khỏi xác nhận truyền và tách vụ việc COD** để mất xác nhận không tạo khoản thu lần hai. Nhánh biên R-05 bảo vệ trường hợp bản cùng mã chứa nội dung mâu thuẫn; trong nhánh này, chưa đủ bằng chứng để đóng theo diện trùng.

Sản phẩm trên đi từ sự kiện gốc, phát hiện nghĩa vụ quá hạn, phân công khôi phục đến điều kiện đóng có bằng chứng. Nó không tự phê duyệt giao lại kiện còn giữ hoặc điều chỉnh tiền; hai việc đó cần quyết định nghiệp vụ riêng.

## 8. Quy trình xử lý một cảnh báo thiếu hoặc lặp

### Bước 1: Khoanh đúng phạm vi

Xác định bên nhận, loại cập nhật, ngày nghiệp vụ, vận đơn, kiện, chặng và lần giao. Ghi nhận màn hình hoặc báo cáo nào đang sai. Không bắt đầu bằng yêu cầu gửi lại toàn bộ lịch sử cả ngày khi chỉ một nghĩa vụ có vấn đề.

### Bước 2: Xác minh sự kiện và nghĩa vụ thông báo

Tra nhật ký quét, bàn giao hoặc POD theo quyền được cấp. Kiểm tra quy tắc nhận cập nhật có hiệu lực lúc sự kiện xảy ra. Nếu chưa có bằng chứng, chuyển người phụ trách vận hành xác minh; giữ trạng thái “chưa xác định” thay vì tự suy diễn.

### Bước 3: Tìm điểm cuối đã chứng minh được

Đi theo chuỗi: sự kiện nguồn → thông báo → lần gửi → tiếp nhận → áp dụng → tác động. Mã tương quan giúp hai đơn vị cùng xem một vụ việc, nhưng vẫn cần kiểm tra mã kiện và sự kiện khớp nhau.

### Bước 4: Chọn cách khôi phục nhỏ nhất đủ giải quyết

Ví dụ: tạo thông báo bị bỏ sót từ sự kiện hợp lệ; khôi phục xử lý tại bên nhận; hoặc gửi lại đúng nghĩa vụ chưa rõ kết quả. Trước thao tác, xác nhận quyền thực hiện, cửa sổ dữ liệu, khả năng nhận diện trùng và phạm vi ảnh hưởng. Với cùng mã nhưng nội dung mâu thuẫn, chuyển xác minh thay vì dùng thao tác gửi lại để quyết định bản nào đúng.

### Bước 5: Đối chiếu sau khôi phục

Kiểm tra cả kết quả trực tiếp và tác động đi kèm:

- Đúng kiện, đúng chặng, đúng lần giao đã có cập nhật cần thiết.
- Trạng thái hiện tại không bị lùi bởi thông báo đến muộn.
- Không tăng số kiện, số lần giao, số tin báo hoặc số tiền do xử lý lặp.
- Trạng thái tổng hợp của vận đơn phản ánh phần còn tồn.
- Các vụ việc COD, mất hàng hoặc sai bằng chứng chưa giải quyết vẫn được giữ riêng.

### Bước 6: Đóng có bằng chứng và phòng ngừa tái diễn

Ghi sự kiện gốc, nghĩa vụ đã xử lý, nguyên nhân ở mức đã xác minh, người thao tác, thời gian, kết quả bên nhận và chênh lệch còn mở. Phân biệt “đã hết ảnh hưởng hiện tại” với “đã sửa nguyên nhân gốc”. Một lần khôi phục thủ công thành công chưa chứng minh lỗi không còn tái diễn.

## 9. Cảnh báo và số đo phục vụ vận hành

### 9.1. Đo theo nghĩa vụ, không chỉ theo số yêu cầu gửi

Gọi `N` là số nghĩa vụ thông báo đến hạn trong một tập được chốt rõ theo loại sự kiện, bên nhận và thời gian hiệu lực. Không lấy số lần gửi làm `N`.

- **Tỷ lệ áp dụng đúng hạn:** số nghĩa vụ có bằng chứng áp dụng trong ngưỡng / `N`.
- **Số nghĩa vụ quá hạn chưa hoàn tất:** đến hạn nhưng chưa có kết quả áp dụng hoặc đối chiếu hợp lệ.
- **Số nghĩa vụ có gửi lại:** số nghĩa vụ có từ hai lần gửi trở lên; tách riêng tổng số lần gửi thêm.
- **Số tác động nghiệp vụ trùng:** giao hàng, khoản thu, chứng từ hoặc tin báo bị tạo lặp ngoài quy tắc.
- **Tuổi vụ việc lâu nhất:** tính từ thời điểm cảnh báo theo định nghĩa đã thống nhất, không đặt lại khi chuyển người xử lý.
- **Thời gian từ xảy ra đến nguồn trung tâm:** chỉ tiêu riêng để nhìn ảnh hưởng của mất kết nối thiết bị.

Tập mẫu tại 09:20 trong tình huống trên có bốn nghĩa vụ đã đến hạn: hai nghĩa vụ đúng hạn (`TB-02`, `TB-03`), một nghĩa vụ hoàn tất muộn (`TB-01`) và một nghĩa vụ quá hạn chưa tạo thông báo (`TB-04`). Tỷ lệ đúng hạn là `2 / 4 = 50%`. Một nghĩa vụ có gửi lại là `TB-03`; tỷ lệ nghĩa vụ có gửi lại trong tập này là `1 / 4 = 25%`. Đây là số liệu bài tập nhỏ, không dùng để đánh giá toàn bộ chất lượng một hệ thống.

Nếu chỉ kiểm tra danh sách thông báo đã tạo, `TB-04` sẽ không xuất hiện và báo cáo có thể đánh giá tốt hơn thực tế. Vì vậy, việc phát hiện thiếu phải bắt đầu từ sự kiện nguồn và quy tắc nghĩa vụ, không chỉ từ bảng lỗi gửi.

### 9.2. Ưu tiên theo ảnh hưởng cụ thể

Cảnh báo nên thể hiện số kiện, số vận đơn, bên nhận và loại ảnh hưởng. Ví dụ:

- Ưu tiên cao khi kết quả giao thành công chưa đến bên bán, có nguy cơ tiếp tục điều phối giao hoặc giải quyết khiếu nại sai.
- Ưu tiên cao khi thông báo lặp tạo thêm tiền thu hoặc thay đổi trách nhiệm bàn giao.
- Ưu tiên phù hợp hơn với độ trễ cho phép khi một mốc trung gian đến chậm nhưng trạng thái cuối và hàng hóa đã được đối chiếu đúng.

Không gửi một cảnh báo riêng cho mọi lần gửi lỗi nếu chúng cùng thuộc một sự cố. Có thể gom theo bên nhận, nhóm nguyên nhân và cửa sổ thời gian, nhưng vẫn phải giữ danh sách nghĩa vụ bị ảnh hưởng để khôi phục và đối chiếu đủ.

## 10. Tiêu chí nghiệm thu gắn bằng chứng logistics

Các tiêu chí dưới đây mô tả kết quả quan sát được, không áp đặt giải pháp kỹ thuật.

| Mã | Điều kiện và thao tác kiểm tra | Kết quả cần đạt |
|---|---|---|
| AC-01 | Có sự kiện quét hợp lệ và bên nhận thuộc phạm vi phải được cập nhật, nhưng chưa tạo thông báo quá ngưỡng | Xuất hiện vụ việc đúng mã kiện/sự kiện/bên nhận; phân biệt lỗi chưa tạo với lỗi gửi |
| AC-02 | Bên nhận đã áp dụng thành công nhưng xác nhận bị thất lạc, sau đó nhận lại cùng thông báo | Vẫn một sự kiện hành trình, một tác động nghiệp vụ; truy được bản đã áp dụng và các lần gửi |
| AC-03 | Hai lần quét ngoài ý muốn được xác nhận cùng một hoạt động bàn giao | Giữ dấu vết cả hai lần quét nhưng không nhân đôi bàn giao; quyết định đối chiếu có căn cứ |
| AC-04 | Nhận mốc rời điểm phát đến muộn sau mốc giao thành công của cùng kiện | Bổ sung đúng lịch sử, không làm mất trạng thái giao thành công và POD |
| AC-05 | Vận đơn có hai kiện, chỉ một kiện được giao theo quy tắc cho phép giao một phần | Trạng thái theo kiện đúng; vận đơn/đơn không bị đóng giao đủ; COD chỉ phản ánh phần hợp lệ |
| AC-06 | Lần giao mới hợp lệ có mã lần giao mới và bằng chứng riêng | Không bị bỏ nhầm như thông báo trùng của lần giao trước |
| AC-07 | Thiết bị mất kết nối rồi đồng bộ | Giữ được thời điểm xảy ra và thời điểm nhận; đo riêng độ trễ ngoại tuyến và tích hợp |
| AC-08 | Cùng mã sự kiện nhưng một bản ghi nhận 300.000 đồng, bản khác ghi 280.000 đồng | Không ghi đè âm thầm; mở xác minh và giữ dấu vết hai nội dung mâu thuẫn |
| AC-09 | Hồ sơ hành trình đúng sau khôi phục nhưng bảng kê nộp tiền lệch 20.000 đồng | Đóng đúng vụ việc thông báo khi đủ bằng chứng; không tự đóng vụ việc COD |
| AC-10 | Bên nhận tiếp nhận thông báo nhưng từ chối áp dụng vì thiếu hồ sơ kiện | Không hiển thị đã cập nhật thành công; có lý do, người phụ trách và đường xử lý hồ sơ tham chiếu |

Bằng chứng nghiệm thu cần bao gồm hồ sơ nguồn, lịch sử thông báo, kết quả bên nhận, hành trình trước/sau và các tác động liên quan. Một màn hình ghi “gửi thành công” không đủ để nghiệm thu AC-02 hoặc AC-05.

## 11. Lỗi thường gặp và cách sửa

| Lỗi / biểu hiện sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Dùng vận đơn và tên trạng thái làm khóa duy nhất, gộp hai kết quả của hai kiện | Bỏ qua kiện và lần giao; có thể đóng giao đủ dù còn kiện bị từ chối | Sai: mọi bản “đã giao” của `VD-410` là một. Đúng: đối chiếu sự kiện, kiện, chặng và lần giao; tổng hợp vận đơn theo phần đã hoàn tất |
| Thấy phản hồi tiếp nhận thì đánh dấu hành trình đã cập nhật | Bên nhận còn chờ xử lý hoặc thiếu tham chiếu; CSKH thông báo kết quả chưa thực sự có | Tách tiếp nhận và áp dụng, lưu lý do chờ/từ chối và truy kết quả đích trước khi đóng nghĩa vụ |
| Báo cáo thiếu chỉ lấy danh sách thông báo đã tạo | Thông báo chưa từng tạo như `TB-04` không xuất hiện; tỷ lệ đúng hạn tăng giả | Từ sự kiện hợp lệ và thỏa thuận có hiệu lực lập tập nghĩa vụ dự kiến, rồi nối với thông báo và kết quả bên nhận |
| Cứ nhận bản đến sau là ghi đè trạng thái hiện tại | Đồng nhất thời điểm nhận với thời điểm xảy ra; mốc xuất phát đến muộn có thể kéo lùi kiện đã giao | Lưu cả hai thời điểm; bổ sung lịch sử và áp dụng quy tắc chuyển trạng thái theo bằng chứng, không theo thứ tự đến |
| Gửi lại thông báo để tạo lại lần giao hoặc thu thêm COD | Nhầm lần truyền với hoạt động hàng hóa; tăng sản lượng, tiền thu và tin báo sai | Dùng lại liên kết sự kiện gốc trong phạm vi được phép; nghiệm thu số lần giao, tiền và thông báo khách trước/sau không tăng vì bản trùng |
| Cùng mã sự kiện nhưng số tiền khác vẫn kết thúc là “trùng” | Chỉ so mã, bỏ qua nội dung mâu thuẫn; có thể che lỗi nguồn và làm sai đối soát | Giữ dấu vết cả hai nội dung, tạm dừng phần mâu thuẫn và giao nguồn xác minh; không tự chọn bản đến sau hay sửa POD |
| Lấy COD toàn vận đơn trừ tiền nộp khi mới giao một phần | Chưa phân biệt phải thu, đã ghi nhận thu và đã nộp; quy sai trách nhiệm cho 450.000 đồng chưa phát sinh thu | Đối chiếu theo kiện và điều khoản dịch vụ: trong mẫu chỉ so 300.000 với 280.000; mở việc 20.000 đồng riêng, không tự kết luận nguyên nhân |

## 12. Bài thực hành

Các bài dưới đây là bốn ca giả định **độc lập**, không cộng số liệu với nhau hoặc với `VD-410`. Mọi giờ trong từng bài cùng múi giờ; chỉ sử dụng bằng chứng và quyền tra cứu được mô tả, không tạo chứng từ thay cho dữ kiện còn thiếu.

### Bài 1 — Phân loại đối tượng và số lần thực hiện

**Đầu vào:** `DH-720` có `VD-720` gồm `K720-1`, `K720-2`. Nhật ký `SC-01` và `SC-02` đã được trưởng ca xác minh là hai lần quét ngoài ý muốn của **cùng một lần bàn giao** `K720-1` tại kho. Nguồn liên kết cả hai với `EV-720-01`. Sự kiện phải báo một bên bán qua `TB-720-01`; có hai lần gửi `GT-11`, `GT-12`. Chưa có POD hoặc sự kiện giao thành công; `K720-2` chưa có sự kiện mới.

**Đầu ra:** Lập bảng số lượng lần quét, hoạt động bàn giao, nghĩa vụ thông báo và lần gửi. Nêu dữ liệu nào phải giữ lại và có được kết luận vận đơn đã giao đủ không, kèm lý do.

### Bài 2 — Phát hiện thông báo chưa tạo và đo đúng hạn

**Đầu vào:** Bốn sự kiện `E-A`, `E-B`, `E-C`, `E-D` thuộc bốn kiện khác nhau, đều hợp lệ, được nguồn trung tâm lưu 14:00 và đều phải báo cho cùng một bên bán. Hạn áp dụng là 10 phút từ khi nguồn lưu. Tại 14:15:

| Sự kiện | Kết quả theo dõi |
|---|---|
| `E-A` | Một lần gửi, áp dụng 14:04 |
| `E-B` | Hai lần gửi, áp dụng lần đầu 14:09; lần nhận sau đã đối chiếu trùng và không lặp tác động |
| `E-C` | Một lần gửi, tiếp nhận 14:01 nhưng chưa áp dụng |
| `E-D` | Chưa tạo thông báo |

**Đầu ra:** Lập sổ bốn nghĩa vụ với tình trạng và việc tiếp theo. Tính tỷ lệ áp dụng đúng hạn, số nghĩa vụ quá hạn chưa hoàn tất và tỷ lệ nghĩa vụ có gửi lại. Giải thích sai lệch nếu báo cáo chỉ dùng ba thông báo đã tạo.

### Bài 3 — Bảo vệ trạng thái và COD khi đến sai thứ tự

**Đầu vào:** `K830-1` thuộc `VD-830`, lần giao `LG830-01`. Sự kiện rời điểm phát xảy ra 09:00, nguồn lưu 09:01 nhưng bên nhận chỉ nhận lúc 09:30, áp dụng lúc 09:31. Sự kiện giao thành công xảy ra 09:20, nguồn lưu 09:21, có POD và COD ghi nhận thu 180.000 đồng, đã áp dụng 09:22. Bản cùng sự kiện giao, cùng nội dung được nhận lại 09:25 do mất xác nhận. Bảng kê nộp tiền ghi 180.000 đồng; không có quyết định giao lại hay nhận hàng hoàn.

**Đầu ra:** Viết bảng quyết định cho hai bản nhận lúc 09:25 và 09:30. Nêu lịch sử, trạng thái hiện tại, số lần giao, số tiền ghi nhận thu và đối chiếu tiền nộp cần thấy tại 09:35. Liệt kê ít nhất ba bằng chứng để nghiệm thu không lặp tác động.

### Bài 4 — Thiết kế nghiệm thu cho giao một phần, ngoại tuyến và lệch COD

**Đầu vào:** `DH-940` có `VD-940` gồm `K940-1` COD 220.000 đồng và `K940-2` COD 330.000 đồng. Dịch vụ cho phép giao một phần, chỉ thu theo kiện được chấp nhận. Trong `LG940-01` lúc 16:00, `K940-1` được nhận với POD ghi thu 220.000 đồng; `K940-2` bị từ chối và nhân viên còn giữ. Thiết bị ngoại tuyến, nguồn trung tâm lưu cả hai kết quả 16:12; hạn áp dụng là 10 phút từ mốc này. Bản giao thành công áp dụng 16:15, bản cùng nội dung nhận lại 16:17 đã nối với bản gốc. Bản từ chối được tiếp nhận 16:16 nhưng chưa áp dụng vì bên nhận thiếu hồ sơ tham chiếu của `K940-2`. Nguồn vẫn có hồ sơ kiện hợp lệ; tại 16:25 chưa sửa xong. Bảng kê nộp cuối ca là 200.000 đồng, chưa rõ nguyên nhân chênh lệch; số liệu này dùng ở bước đối soát cuối ca, không giả định đã có vào 16:25.

**Đầu ra:** Viết ít nhất năm tiêu chí Given–When–Then bao phủ ngoại tuyến, bản trùng, thiếu tham chiếu, giao một phần và COD. Phân công trách nhiệm theo vai trò cho việc đang mở; nêu điều kiện đóng vụ việc thông báo khác điều kiện đóng vụ việc tiền như thế nào. Không tự giả định đã có lần giao mới hoặc đã được phép sửa số tiền.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

**Bài 1.** Có 2 lần quét, 1 hoạt động bàn giao đã xác minh, 1 nghĩa vụ cho bên bán và 2 lần gửi. Giữ cả `SC-01`, `SC-02`, kết luận xác minh, liên kết `EV-720-01` và lịch sử gửi; không xóa dấu vết chỉ để số liệu nhìn hết trùng. Không được kết luận giao đủ: bằng chứng hiện có chỉ xác nhận một bàn giao tại kho cho một kiện, không xác nhận giao hàng cho cả hai kiện hoặc cho người nhận.

**Bài 2.** Cả bốn nghĩa vụ cùng hạn 14:10. `E-A` và `E-B` hoàn tất đúng hạn; lưu kết quả áp dụng, riêng `E-B` phải nối được hai lần gửi với bản gốc. `E-C` quá hạn ở khâu sau tiếp nhận, cần chủ xử lý phía nhận xác minh và khôi phục áp dụng. `E-D` quá hạn ở khâu tạo, cần phía nguồn khôi phục từ sự kiện hợp lệ. Tỷ lệ đúng hạn là `2/4 = 50%`; có 2 nghĩa vụ quá hạn chưa hoàn tất; tỷ lệ nghĩa vụ có gửi lại là `1/4 = 25%`. Nếu chỉ đếm thông báo đã tạo thì mẫu số còn 3 và tỷ lệ đúng hạn thành `2/3` (khoảng 66,7%), đồng thời bỏ mất `E-D`; đó là sai tập nghĩa vụ chứ không phải chất lượng tốt lên.

**Bài 3.** Quyết định cần ghi rõ:

| Bản nhận | Quyết định | Kết quả được bảo vệ |
|---|---|---|
| 09:25, kết quả giao đã áp dụng | Nối về cùng sự kiện và bản áp dụng 09:22; ghi nhận lần nhận trùng | Không thêm lần giao, khoản thu hay tin báo khách giống hệt |
| 09:30, sự kiện rời điểm phát hợp lệ | Bổ sung mốc lịch sử xảy ra 09:00, lưu giờ nhận và áp dụng tương ứng | Không kéo trạng thái hiện tại từ đã giao về đang giao |

Tại 09:35, lịch sử có mốc rời điểm phát 09:00 và giao thành công 09:20; hiện tại vẫn đã giao, có 1 lần giao `LG830-01`, ghi nhận thu 180.000 đồng và nộp 180.000 đồng, nên không có chênh lệch tiền theo dữ kiện bài. Bằng chứng tối thiểu gồm nhật ký quét xuất phát, POD/hồ sơ lần giao, lịch sử nhận và kết quả áp dụng gốc/trùng; để nghiệm thu COD và tin báo còn phải đối chiếu dòng ghi nhận thu, bảng kê và nhật ký thông báo khách. Chỉ giờ nhận muộn không làm thay đổi sự thật giao nhận.

**Bài 4.** Một bộ tiêu chí đạt yêu cầu:

1. **Given** thiết bị đã ghi kết quả 16:00 và nguồn lưu 16:12, **When** đối chiếu độ trễ, **Then** giữ cả hai mốc, ghi 12 phút từ xảy ra đến nguồn; hạn tích hợp là 16:22. Tách hai khoảng vì mất kết nối thiết bị không phải toàn bộ thời gian xử lý giữa các hệ thống.
2. **Given** kết quả giao `K940-1` đã áp dụng 16:15, **When** nhận bản cùng nội dung 16:17, **Then** nối bản gốc, vẫn một kết quả giao và 220.000 đồng ghi nhận thu, không tạo lần giao mới hoặc tin khách trùng.
3. **Given** bản từ chối `K940-2` mới được tiếp nhận và thiếu tham chiếu, **When** xem tại 16:25, **Then** hiển thị quá hạn chưa áp dụng, lý do chờ và người phụ trách; không gọi là đã cập nhật thành công. Phía nhận xác minh/khôi phục hồ sơ tham chiếu từ nguồn hợp lệ cùng phía quản lý dữ liệu; không tạo kiện giả để vượt kiểm tra.
4. **Given** hồ sơ tham chiếu đã được xác minh đúng và kết quả từ chối được khôi phục áp dụng, **When** tổng hợp hành trình, **Then** `K940-1` đã giao, `K940-2` giao không thành công và vẫn thuộc trách nhiệm giữ của nhân viên theo bằng chứng; vận đơn/đơn chưa giao đủ. Không tự khởi tạo `LG940-02`.
5. **Given** POD ghi thu 220.000 đồng và bảng kê nộp 200.000 đồng, **When** đối soát, **Then** mở chênh lệch 20.000 đồng cần xác minh, không tính 330.000 đồng của kiện bị từ chối vào tiền đã thu. Bộ phận COD phụ trách; chưa có căn cứ tự sửa tiền hoặc kết luận nguyên nhân.

Vận hành giao nhận xác minh bằng chứng nguồn; đầu mối phía nhận chịu trách nhiệm vướng tham chiếu và kết quả áp dụng; đầu mối tích hợp nối hồ sơ và theo dõi hạn; bộ phận COD đối soát tiền. Vụ việc thông báo chỉ đóng khi có kết quả áp dụng và đối chiếu hành trình/tác động không trùng, vẫn lưu dấu quá hạn. Vụ việc COD chỉ đóng sau kết luận và xử lý được duyệt cùng bằng chứng tiền/chứng từ tương ứng, nên có thể còn mở dù thông báo đã sửa xong.

</details>

## 13. Câu hỏi tự kiểm tra

Dùng đúng tình huống `VD-410`, không giả định đã có lần giao thứ hai hoặc đã tìm được nguyên nhân thiếu tiền.

1. Lúc 09:20, hãy phân loại riêng `TB-01`, `TB-03` và `TB-04`: lỗi ở đâu, đã hết ảnh hưởng chưa, cần làm gì tiếp?
2. Chọn đơn vị đếm cho báo cáo đúng hạn. Nếu dùng tổng số lần gửi, chỉ tiêu có thể bị sai như thế nào?
3. Viết một yêu cầu khôi phục đủ hẹp cho `TB-04`: nêu sự kiện nguồn, bên nhận, kết quả mong đợi và tác động không được tạo lại.
4. Khi nhận lại `TB-03`, bên nhận cần kiểm tra gì để kết thúc hợp lệ theo diện trùng thay vì im lặng bỏ bản tin?
5. Vì sao không được lấy 750.000 đồng trừ 280.000 đồng rồi báo thiếu nộp 470.000 đồng?
6. Nếu sau đó có quyết định giao lại `K410-2`, cần thêm dữ kiện nào để không nhầm lần giao mới với `LG-01`?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. `TB-01` lỗi sau tiếp nhận, đã áp dụng nhưng hoàn tất muộn; kiểm tra trạng thái hiện tại không bị lùi rồi lưu kết quả quá hạn, vì khôi phục không xóa vi phạm. `TB-03` đã áp dụng một lần và có gửi lại do mất xác nhận; nối bản gốc, kiểm tra không lặp tác động để kết thúc nghĩa vụ. `TB-04` thiếu từ bước tạo, quá hạn và còn ảnh hưởng; đầu mối nguồn cần khôi phục từ `EV-410-04` rồi xác nhận bên bán đã áp dụng, vì gửi lại bản tin khác không bù được nghĩa vụ này.
2. Đếm nghĩa vụ sự kiện–bên nhận. Tăng số lần gửi không làm tăng số hoạt động logistics cần thông báo; đếm theo lần gửi có thể vừa làm sai mẫu số vừa tạo cảm giác đã có thêm cập nhật.
3. Khôi phục đúng thông báo cho `EV-410-04`, kiện `K410-2`, lần giao `LG-01`, gửi bên bán theo thỏa thuận. Kết quả là biết giao không thành công, không phải phát sinh một lần giao mới hay một khoản thu mới.
4. Cần liên kết cùng sự kiện, đúng phạm vi bên nhận và nội dung nhất quán; chứng minh bản gốc đã áp dụng và các tác động không phát sinh thêm. Nếu nội dung mâu thuẫn thì không kết thúc như bản trùng thông thường.
5. Chỉ 300.000 đồng thuộc phần đã giao và ghi nhận thu. Chênh lệch với tiền nộp 280.000 đồng là 20.000 đồng cần xác minh. Phần 450.000 đồng chưa phát sinh thu theo quy tắc tình huống.
6. Cần quyết định điều phối, mã lần giao mới, kiện được đưa đi, thời điểm, người nhận trách nhiệm, kết quả và bằng chứng mới. Việc gửi lại một thông báo cũ không cung cấp các dữ kiện này.

</details>

## 14. Checklist nghiệm thu

- [ ] Đối chiếu được đơn hàng, vận đơn, kiện, chặng/chiều vận chuyển và mã lần giao; thử vận đơn nhiều kiện không bị đóng giao đủ sau một kiện thành công.
- [ ] Tạo được tập nghĩa vụ từ sự kiện hợp lệ và thỏa thuận có hiệu lực; một ca chưa tạo thông báo vẫn xuất hiện trong danh sách quá hạn.
- [ ] Tra riêng được mã sự kiện, mã thông báo theo bên nhận và các mã lần gửi; hai lần gửi không làm tăng số nghĩa vụ.
- [ ] Phân biệt được tiếp nhận với áp dụng; ca chờ hồ sơ tham chiếu có lý do, người phụ trách và hạn xử lý, không hiển thị hoàn tất sai.
- [ ] Lưu được thời điểm xảy ra, nguồn trung tâm lưu, tiếp nhận và áp dụng theo múi giờ thống nhất; có phép đo riêng cho ngoại tuyến.
- [ ] Với thông báo được cung cấp lại trong phạm vi được phép, chứng minh được liên kết bản gốc và không tăng số lần giao, dòng COD hoặc tin báo khách ngoài quy tắc.
- [ ] Với sự kiện đến sai thứ tự, lịch sử giữ đúng mốc xảy ra; trạng thái hiện tại và trách nhiệm không bị lùi hoặc đổi chỉ vì giờ nhận muộn.
- [ ] Với cùng mã nhưng nội dung mâu thuẫn, giữ dấu vết hai nội dung và chuyển xác minh có thẩm quyền, không ghi đè âm thầm.
- [ ] Tính đúng hạn trên nghĩa vụ đến hạn; vẫn ghi nhận hoàn tất muộn sau khi khôi phục và không đặt lại tuổi vụ việc khi chuyển người xử lý.
- [ ] Đối chiếu COD theo phần giao hợp lệ với POD và bảng kê; tách tiền chưa phát sinh thu khỏi tiền thiếu nộp, không đóng COD theo việc đã sửa thông báo.
- [ ] Quyền tra cứu, khôi phục và điều chỉnh được phân vai; nhật ký chỉ lưu dữ liệu đủ dùng và tham chiếu bằng chứng có phân quyền, không sao chép tràn lan dữ liệu người nhận.
- [ ] Hồ sơ đóng việc có sự kiện gốc, nghĩa vụ, các lần gửi, kết quả đích, người xử lý và tác động trước/sau; phân biệt hết ảnh hưởng hiện tại với đã sửa nguyên nhân gốc.

## 15. Những điều cần giữ khi chốt yêu cầu

Theo dõi thông báo hành trình là bảo đảm mọi bên nhìn thấy đúng sự thật logistics, không phải chỉ bảo đảm có lưu lượng truyền dữ liệu. Một thiết kế đủ dùng cần nối được **bằng chứng nguồn → nghĩa vụ thông báo → các lần gửi → kết quả áp dụng → tác động nghiệp vụ**.

Đừng để “đã gửi” thay cho “đã áp dụng”, đừng để “gửi lại” tạo một lần giao mới, và đừng để “đã giao một kiện” đóng cả vận đơn. Khi dữ liệu đến muộn hoặc bị lặp, kết quả cần bảo vệ là đúng kiện, đúng lần giao, đúng trách nhiệm và đúng số tiền, với lịch sử đủ rõ để kho, giao nhận, đối tác và bộ phận đối soát cùng kiểm chứng.

## 16. Tài liệu tham khảo

- [GS1 — EPCIS](https://www.gs1.org/standards/epcis): Tra cứu mô hình sự kiện truy xuất hàng hóa, bối cảnh thời gian/địa điểm và chia sẻ sự kiện giữa các bên; dùng để rà tính đầy đủ của dữ liệu hành trình, không coi một sự kiện là bằng chứng đã phân phối thành công.
- [Cloud Native Computing Foundation — CloudEvents](https://cloudevents.io/): Tra cứu đặc tả mô tả sự kiện và các thuộc tính nhận diện/ngữ cảnh; hỗ trợ thảo luận nhận diện sự kiện độc lập với từng lần truyền, không tự thay thế quy tắc nhận diện trùng nghiệp vụ logistics.
- [W3C — Trace Context](https://www.w3.org/TR/trace-context/): Tra cứu chuẩn truyền ngữ cảnh truy vết giữa các hệ thống; dùng khi thống nhất khả năng lần theo luồng xử lý, không dùng mã truy vết kỹ thuật thay cho mã kiện, mã lần giao hoặc bằng chứng áp dụng nghiệp vụ.
