# Thực hành lần theo chuỗi bàn giao để xác định phạm vi trách nhiệm tổn thất

> **Trọng tâm bài học:** Lần theo từng kiện qua chứng từ bàn giao, nhật ký quét và bằng chứng hiện diện để khoanh vùng tổn thất có căn cứ. **Nguyên tắc cốt lõi:** Tách bên đang giữ hàng, bên chủ trì xử lý và bên gây tổn thất; không dùng trạng thái tổng hoặc số tiền COD để thay thế chứng cứ trách nhiệm.

## Mục tiêu học tập

- Dựng chuỗi bàn giao riêng cho từng kiện, liên kết được mã kiện, chứng từ, tình trạng và phạm vi chữ ký.
- Khoanh vùng khoảng cần điều tra, phân biệt điều đã xác nhận với giả thuyết và chỉ định chứng cứ cần bổ sung.
- Kiểm chứng tác động của quét trùng, sự kiện đến muộn và trạng thái nhận hàng tự gán sai đến kết quả truy vết.
- Tính riêng nghĩa vụ COD, chênh lệch bảng kê và chênh lệch tiền thực nộp khi giao một phần.
- Viết hồ sơ xử lý và tiêu chí nghiệm thu không suy diễn trách nhiệm bồi thường từ người giữ hàng gần nhất.

## Bối cảnh thực hành

Một màn hình đang hiển thị “đã đến kho” không chứng minh kiện hàng đã được kho nhận đủ. Một chữ ký cuối bảng kê cũng không luôn có nghĩa người ký đã nhận mọi dòng trong bảng. Khi phát sinh hư hỏng hoặc thất lạc, người phân tích nghiệp vụ cần nối được **đối tượng hàng hóa, sự hiện diện thực tế, tình trạng hàng và sự chấp nhận bàn giao** qua từng chặng.

Bài thực hành này tập trung vào việc dựng lại chuỗi bàn giao, khoanh vùng khoảng phát sinh tổn thất và xác định đơn vị phải cung cấp chứng cứ, xử lý tiếp. Phạm vi là hàng hóa thông thường, không nguy hiểm, không có yếu tố sinh học, trong quy trình vận chuyển và kiểm tra đã được cho phép. Các mã, thời điểm và quy định dưới đây là dữ liệu giả lập phục vụ học tập, không phải quy định bồi thường chung của ngành.

Kết quả cần đạt không phải là tìm một người để quy lỗi thật nhanh. Kết quả là một hồ sơ mà vận hành có thể dùng để tìm hàng, giữ chứng cứ, phân công xử lý và đưa ra quyết định có căn cứ.

## Phân biệt đối tượng trước khi lần theo trách nhiệm

Trong bài, bốn đối tượng có liên hệ nhưng không thể dùng thay thế nhau:

| Đối tượng | Ý nghĩa trong tình huống | Điều không được suy ra |
|---|---|---|
| Đơn hàng `DH-28010` | Cam kết mua bốn bộ sổ tay giữa khách và người bán | Đơn có giao một phần không có nghĩa mọi kiện đã được giao |
| Kiện hàng `K01`–`K04` | Bốn đơn vị đóng gói có mã riêng, mỗi kiện chứa một bộ sổ tay | Quét một kiện không đại diện cho ba kiện còn lại |
| Vận đơn `VD-28010` | Hồ sơ dịch vụ vận chuyển liên kết bốn kiện thuộc đơn | Trạng thái vận đơn không thay thế chứng cứ nhận từng kiện |
| Lần giao `LG-01` | Một lần nhân viên giao hàng mang `K01`, `K02` đến khách | Không bao gồm `K03`, `K04` chỉ vì chúng cùng vận đơn |

Ngoài ra cần tách ba loại kết luận:

- **Người giữ hàng đang được ghi nhận:** bên gần nhất đã xác nhận nhận kiện theo quy tắc bàn giao. Đây là điểm xuất phát để truy vết, không phải bằng chứng tuyệt đối về vị trí hiện tại.
- **Phạm vi điều tra trách nhiệm tổn thất:** khoảng vận hành và những bên có khả năng liên quan dựa trên chứng cứ về tình trạng, hiện diện và thao tác.
- **Trách nhiệm bồi thường cuối cùng:** quyết định theo hồ sơ đã xác minh, nguyên nhân, thỏa thuận dịch vụ và thẩm quyền phê duyệt. Không tự suy từ “bên giữ hàng cuối” hay từ số tiền COD.

Một kho có thể đang giữ kiện hỏng để bảo quản chứng cứ nhưng không phải nơi làm hỏng kiện. Ngược lại, kiện có thể đã được dỡ xuống sân kho dù kho chưa ký nhận. Không được bỏ qua chứng cứ hiện diện thực tế chỉ vì chưa có chữ ký trong hệ thống.

## Hồ sơ tình huống và quy tắc áp dụng

### Tuyến vận hành và lượng hàng

Ngày nghiệp vụ giả lập: **12/08/2026**, mọi giờ trong bài cùng múi giờ UTC+7. Không có chênh lệch đồng hồ đã biết giữa các thiết bị. Các nguồn dưới đây đã được đối chiếu đúng mã và người lập; phần chưa có chứng cứ sẽ được ghi rõ.

Tuyến kế hoạch là A → T → B → D → khách C. Sơ đồ dưới thể hiện kết quả bàn giao theo từng nhánh; nhánh nét đứt của `K04` là ngoại lệ đối chiếu thiếu, **không** xác nhận kiện đã có mặt tại B.

```mermaid
flowchart TD
    A["A giao và T ký nhận bốn kiện"] --> T["T vận chuyển đến B"]
    T --> X["Dỡ hàng và đối chiếu từng mã tại B"]
    X --> N["K01, K02: B ký nhận bình thường"]
    X --> H["K03: B nhận giữ có ngoại lệ hư hỏng"]
    X -.-> M["K04: chưa nhận, mở tìm kiếm"]
    N --> D["D nhận hai kiện đi giao"]
    D --> C["Khách nhận hai kiện, COD 600.000 đồng"]
    H --> I["Giữ chứng cứ và điều tra chặng liên quan"]
    M --> I
```

- Đơn `DH-28010`, vận đơn `VD-28010` có đúng bốn kiện `K01`, `K02`, `K03`, `K04`.
- Mỗi kiện chứa một bộ sổ tay. Bốn mã kiện khác nhau, không có kiện con, không ghép hoặc tách kiện giữa đường.
- COD được phân bổ cố định: **300.000 đồng/kiện được khách nhận**, tổng ban đầu 1.200.000 đồng. Bài không có phí thu thêm, giảm giá, đặt cọc hoặc tiền trả trước.
- Người bán đã cho phép giao một phần theo kiện. Kiện bị giữ tại hub hoặc chưa tìm thấy không nằm trong số tiền được thu của lần giao này.
- Chưa có dữ liệu giá trị bồi thường đã duyệt. Số tiền COD không được dùng thay cho giá trị tổn thất được công nhận.

### Quy tắc bàn giao nội bộ của tình huống

1. Bàn giao phải chỉ rõ mã kiện, bên giao, bên nhận, thời điểm kiểm đếm, kết quả tình trạng và ngoại lệ. Chữ ký chỉ có hiệu lực trong phạm vi các dòng được xác nhận.
2. Bảng kê in từ kế hoạch là danh sách **dự kiến**. Dòng chưa kiểm đếm không tự trở thành dòng đã nhận khi người dùng ký phần đầu bảng.
3. Với kiện bình thường, bên nhận ký nhận sau khi đối chiếu mã và kiểm tra tình trạng bên ngoài. Việc nhận nguyên vẹn bên ngoài không xác nhận chất lượng bên trong nếu chưa được kiểm tra.
4. Khi phát hiện dấu hiệu hư hỏng, hai bên lập ngoại lệ trước khi đóng bàn giao. Việc nhận giữ một kiện hỏng phải ghi “nhận có ngoại lệ”, không được chuyển thành “nhận tốt”.
5. Mở kiện chỉ theo quyền đã cấp. Trong bài, việc mở `K03` tại Hub B đã có chấp thuận của người bán và được lập biên bản có đại diện T cùng chứng kiến.
6. Quét mã hỗ trợ đối chiếu hiện diện. Chuyển trách nhiệm bàn giao cần thêm sự xác nhận của bên nhận theo các dòng thực nhận; không chỉ dựa vào một trạng thái do phần mềm tự gán.
7. Một sự kiện gửi lại giữ nguyên `source_event_id` và nội dung được xử lý một lần về nghiệp vụ. Bản gửi lại vẫn được lưu dấu vết nhưng không tăng số kiện hoặc số lần bàn giao.
8. Sự kiện mất kết nối phải giữ cả giờ phát sinh và giờ hệ thống tiếp nhận. Dữ liệu đến muộn được đối chiếu lại, không tự ghi đè kết luận đang có theo thứ tự nhận bản tin.

Các quy tắc này là đầu vào của bài tập. Trong dự án thực, BA phải xác nhận chúng với đơn vị vận hành và chủ hợp đồng, đặc biệt ở ranh giới dỡ hàng, kiểm đếm và ký nhận.

### Chứng từ và bằng chứng có sẵn

| Mã | Nội dung có thể dùng để kết luận | Giới hạn cần giữ lại |
|---|---|---|
| `BK-A-T` | Bốn dòng `K01`–`K04` được A và T ký lúc 06:20; mỗi dòng ghi đã đối chiếu mã, bao bì khô, không móp rách nhìn thấy | Không có mở kiểm bên trong tại A |
| `ANH-A` | Ảnh đóng chuyến gắn mã bốn kiện, đối chiếu được với bảng kê; ảnh `K03` cho thấy bao bì ngoài bình thường | Ảnh tại một thời điểm không chứng minh mọi thao tác về sau |
| `BK-T-B` | Bảng in dự kiến bốn kiện; phần thực nhận ký lúc 09:15 ghi `K01`, `K02` bình thường; `K03` nhận có ngoại lệ ướt; `K04` chưa đối chiếu, chưa nhận | Ô tổng dự kiến “4” không phải tổng thực nhận; chữ ký ghi rõ phạm vi ba dòng đã kiểm |
| `BB-HH03` | Phát hiện `K03` ướt lúc 09:08; mở kiểm có phép lúc 09:12, xác nhận sổ tay bên trong bị ngấm nước; đại diện T và B ký | Không xác định được nước tác động ở đâu hoặc ai gây ra |
| `ANH-B03` | Ảnh mã `K03`, bao bì ướt và bộ sổ bị ngấm nước, liên kết `BB-HH03` | Không tự chứng minh lỗi bảo quản của một bên cụ thể |
| `BB-TH04` | 09:25 kiểm lại xe và khu nhận tại B, chưa thấy `K04`; mở hồ sơ tìm kiếm, chưa chốt mất vĩnh viễn | “Chưa thấy” không chứng minh kiện đã bị tiêu hủy, chiếm đoạt hay không thể tìm lại |
| `BK-B-D` | 10:00 B giao D đúng `K01`, `K02`, hai bên xác nhận đủ hai kiện và tình trạng ngoài bình thường | Không có dòng giao `K03` hoặc `K04` |
| `POD-LG01` | 11:30 khách xác nhận nhận `K01`, `K02`; bằng chứng giao hàng liên kết hai mã kiện và lần giao `LG-01` | Không xác nhận nhận đủ đơn ban đầu |
| `PT-LG01`, `BN-D` | Phiếu thu khách ký 600.000 đồng; D nộp quỹ 600.000 đồng, quỹ xác nhận lúc 13:00 | Không tự giải quyết được nguyên nhân sai số trên bảng kê xuất từ hệ thống |

Không có đoạn camera đủ dùng để theo dõi liên tục chuyến T và khu dỡ hàng B trong khoảng liên quan. Không được tự bổ sung một đoạn camera tưởng tượng vào lời giải.

### Nhật ký quét và trạng thái ứng dụng

`Giờ phát sinh` là thời điểm thao tác nghiệp vụ trên thiết bị. `Giờ tiếp nhận` là lúc máy chủ nhận bản tin. Các dòng “ứng dụng gán” cần được kiểm tra điều kiện hợp lệ, không được mặc nhiên coi là sự kiện bàn giao vật lý.

| Sự kiện nguồn | Giờ phát sinh | Giờ tiếp nhận | Đối tượng và nội dung |
|---|---|---|---|
| `EV-A01` | 06:10 | 06:10 | A quét xuất `K01` |
| `EV-A02` | 06:11 | 06:11 | A quét xuất `K02` |
| `EV-A03` | 06:12 | 06:12 | A quét xuất `K03` |
| `EV-A04` | 06:13 | 09:40 | A quét xuất `K04`; thiết bị mất mạng, gửi bù sau |
| `EV-T01` | 06:20 | 06:21 | Hoàn tất `BK-A-T`, T nhận thực tế bốn kiện |
| `EV-B01` | 08:55 | 08:55 | Xe T đến B; đây là sự kiện xe đến, không phải B nhận từng kiện |
| `EV-B02` | 09:02 | 09:02 | Bắt đầu dỡ hàng; nhân viên B thao tác, đại diện T chứng kiến |
| `EV-B03` | 09:04 | 09:04 | B quét thực nhận `K01` |
| `EV-B04` | 09:05 | 09:05 | B quét thực nhận `K02` |
| `EV-B04` gửi lại | 09:05 | 09:26 | Cùng mã sự kiện nguồn và nội dung quét `K02` do thiết bị thử gửi lại |
| `EV-B05` | 09:08 | 09:30 | B ghi nhận `K03` ướt; gửi muộn vì thiết bị mất mạng |
| `EV-B06` | 09:15 | 09:16 | Chốt `BK-T-B`: nhận ba kiện; `K03` có ngoại lệ, `K04` chưa nhận |
| `EV-B07` | 09:16 | 09:16 | Ứng dụng gán `K04 = ĐÃ NHẬN TẠI B` từ danh sách dự kiến của vận đơn; không có quét hoặc chữ ký dòng `K04` |
| `EV-D01` | 10:00 | 10:00 | Hoàn tất `BK-B-D`, D nhận `K01`, `K02` |
| `EV-D02` | 11:30 | 11:31 | Hoàn tất `LG-01`: khách nhận hai kiện; thu 600.000 đồng |
| `EV-COD01` | 12:00 | 12:00 | Bản xuất bảng kê COD ghi D phải nộp 900.000 đồng cho `LG-01` |
| `EV-COD02` | 13:00 | 13:00 | Quỹ xác nhận nhận từ D 600.000 đồng |

Bảng kê COD lúc 12:00 chưa được xác minh nguồn công thức. Nhiệm vụ của BA là chỉ ra số liệu nào không khớp và cần kiểm tra quy tắc nào, không tự khẳng định đã tìm ra lỗi chương trình.

## Phiếu nhiệm vụ của tình huống tổng hợp

### Nhiệm vụ A: dựng chuỗi theo kiện

Lập một dòng thời gian riêng cho từng kiện, không bắt đầu bằng trạng thái tổng của vận đơn. Mỗi mốc tối thiểu cần có:

```text
Mã kiện | Giờ phát sinh | Bên giao → bên nhận | Tình trạng được xác nhận
Chứng cứ | Phạm vi chữ ký | Điểm còn thiếu | Tác động đến kết luận
```

Với `K03`, phân biệt thời điểm cuối có chứng cứ bao bì ngoài bình thường với thời điểm đầu xác nhận hư hỏng bên trong. Với `K04`, phân biệt bên nhận bàn giao gần nhất, trạng thái ứng dụng và nơi đang có bằng chứng hiện diện vật lý.

### Nhiệm vụ B: khoanh vùng điều tra

Trả lời cho từng kiện liên quan tổn thất:

1. Điều gì đã được xác nhận? Điều gì mới là giả thuyết?
2. Khoảng vận hành cần điều tra bắt đầu và kết thúc ở mốc nào?
3. Những bên nào phải cung cấp chứng cứ? Chứng cứ cụ thể cần bổ sung là gì?
4. Có đủ căn cứ loại trừ hoàn toàn A, T, B hoặc D khỏi mọi dạng trách nhiệm chưa? Nếu chưa, chỉ rõ dạng trách nhiệm nào vẫn chưa được kiểm chứng.
5. Đơn vị nào giữ hàng hoặc chủ trì tìm kiếm ngay, tách biệt với bên có thể phải bồi thường sau này?

Không viết kết luận kiểu “mất ở T vì T là người cầm cuối” hay “B chịu vì B ký cuối” nếu không nêu phạm vi chữ ký và khoảng chưa quan sát được.

### Nhiệm vụ C: phát hiện ba bẫy dữ liệu

- Nếu đếm số bản tin quét ở B, có thể bị tính thừa kiện nào? Số kiện B thực nhận hợp lệ là bao nhiêu?
- Nếu sắp xếp chỉ theo giờ tiếp nhận, mốc nào bị đưa sai vị trí? Điều đó có thể làm sai kết luận trách nhiệm như thế nào?
- Vì sao `EV-B07` không đủ để kết luận `K04` đã được B nhận? Nếu trạng thái sai đã dùng để đóng chuyến, cần xử lý lại những kết quả nào?

### Nhiệm vụ D: đối chiếu giao một phần và COD

Tính COD hợp lệ của `LG-01`, số tiền đã thu, số tiền đã nộp và hai loại chênh lệch:

- Chênh giữa bảng kê ứng dụng với nghĩa vụ thu đã được đối chiếu.
- Chênh giữa tiền phải nộp theo giao nhận thực tế và tiền quỹ xác nhận đã nhận.

Giải thích vì sao không được cộng khoản lệch bảng kê vào giá trị tổn thất của `K03`, `K04`.

### Nhiệm vụ E: viết kết luận có thể giao việc

Viết một ghi nhận ngắn, đủ để vận hành tiếp nhận: mã hồ sơ, kiện liên quan, sự kiện cuối đáng tin, phạm vi điều tra, người chủ trì, việc cần làm, điều kiện cập nhật kết luận và việc chưa được phép chốt.

Dừng lại để làm các nhiệm vụ trên trước khi đọc phần tự đối chiếu.

---

## Sản phẩm mẫu: Hồ sơ truy vết đầu-cuối

Sản phẩm dưới đây dùng toàn bộ dữ kiện ở phần hồ sơ tình huống, từ nhận hàng tại A đến giao một phần và nộp quỹ. Đây cũng là đáp án cho phiếu nhiệm vụ A–E: A đối chiếu ma trận và chuỗi từng kiện; B đối chiếu phạm vi điều tra và bốn lớp trách nhiệm; C đối chiếu xử lý sự kiện; D đối chiếu bảng COD; E đối chiếu mẫu kết luận và tiêu chí cập nhật.

<details>
<summary>Mở sản phẩm mẫu và đáp án phiếu nhiệm vụ A–E</summary>

### Tự đối chiếu: dựng lại chuỗi bàn giao hợp lệ

#### Ma trận nhận hàng theo từng chặng

| Kiện | A → T, 06:20 | T → B, 09:15 | B → D, 10:00 | D → khách, 11:30 | Điểm đang được xác nhận cuối hồ sơ |
|---|---|---|---|---|---|
| `K01` | Nhận, ngoài bình thường | Nhận, ngoài bình thường | Nhận, ngoài bình thường | Khách nhận | Đã giao `K01` thuộc `LG-01` |
| `K02` | Nhận, ngoài bình thường | Nhận một kiện; bản quét gửi lại không thêm hàng | Nhận, ngoài bình thường | Khách nhận | Đã giao `K02` thuộc `LG-01` |
| `K03` | Nhận, ngoài bình thường, chưa kiểm trong | Nhận có ngoại lệ; đã xác nhận hàng bên trong ngấm nước | Không giao | Không giao | B đang giữ kiện hư hỏng theo biên bản |
| `K04` | Nhận thực tế | Chưa nhận; thiếu tại đối chiếu | Không giao | Không giao | Chưa tìm thấy; T là bên nhận bàn giao hợp lệ gần nhất |

B thực nhận **ba kiện**, không phải bốn hay năm. Số lượng này đến từ ba mã kiện có xác nhận đúng phạm vi, không phải số dòng nhật ký, số dòng kế hoạch hay số bản tin đến máy chủ.

Vận đơn chưa thể kết luận “đã giao đủ”. `LG-01` đã hoàn thành giao hai kiện theo phạm vi được phép. Đơn hàng vẫn còn phần chưa được thực hiện đối với `K03`, `K04`; việc xử lý tiếp theo có thể là giao bù, hoàn tiền, tìm hàng hoặc xử lý khiếu nại theo quyết định riêng. Không tự tạo lần giao mới trong hồ sơ nếu thực tế chưa diễn ra.

#### Chuỗi của kiện hư hỏng K03

```text
06:20  T nhận K03: bao bì ngoài khô, không móp rách nhìn thấy
   ↓   Khoảng vận chuyển và giao diện dỡ hàng cần điều tra
09:02  B bắt đầu dỡ hàng, T chứng kiến
   ↓   Chưa có chứng cứ liên tục về tình trạng từng kiện khi dỡ
09:08  Phát hiện bao bì K03 ướt
09:12  Mở kiểm có phép: sổ tay ngấm nước
09:15  B nhận K03 với ngoại lệ, chuyển giữ chờ xử lý
```

Mốc 06:20 và 09:08 khoanh vùng **sự thay đổi nhìn thấy của bao bì ngoài**. Mốc 09:12 xác nhận hư hỏng bên trong. Vì A không mở kiểm lúc xuất, không thể dùng tình trạng ngoài bình thường để khẳng định hàng bên trong chắc chắn tốt lúc 06:20.

Phạm vi điều tra ưu tiên là chặng T vận chuyển và giao diện dỡ hàng tại B. Cần xem điều kiện bảo quản trên xe, tình trạng khu dỡ, biên bản sự cố nếu có, trình tự dỡ và lời xác nhận của người thao tác. Đồng thời có thể cần hồ sơ đóng gói tại A để xác minh chất lượng ban đầu và khả năng bảo vệ hàng; không được coi đó là lỗi đã được chứng minh.

B đang giữ `K03` từ 09:15 với tình trạng đã ghi nhận. Điều đó tạo trách nhiệm bảo quản tiếp và giữ chứng cứ cho B, **không tự chuyển trách nhiệm gây hư hỏng trước 09:15 sang B**. Nếu phát hiện hư hỏng tăng thêm sau mốc này, phải tách phần phát sinh sau nhận thay vì gộp vào cùng kết luận.

#### Chuỗi của kiện chưa tìm thấy K04

```text
06:13  Quét xuất tại A; bản tin chỉ đến máy chủ lúc 09:40
06:20  T ký nhận thực tế K04 trên BK-A-T
08:55  Xe đến B, chưa có xác nhận nhận từng kiện
09:15  B chưa kiểm thấy K04 và không ký nhận dòng K04
09:16  Ứng dụng tự gán “đã nhận tại B” từ kế hoạch, thiếu chứng cứ vật lý
09:25  Kiểm tra lại tại B và trên xe: chưa tìm thấy, mở hồ sơ tìm kiếm
```

T là bên nhận hợp lệ gần nhất, vì vậy phải phối hợp giải trình và cung cấp chứng cứ chặng mình giữ hàng. B cũng phải phối hợp rà khu dỡ, vị trí tạm, tuyến chia chọn nhầm và chứng từ phát sinh tại nơi nhận. Mốc “xe đã đến” không đủ chứng minh kiện đã xuống xe; chiều ngược lại, “chưa ký nhận” cũng không chứng minh kiện chưa từng xuống sân B.

Phạm vi ban đầu trải từ sau lần T xác nhận nhận `K04` đến khâu vận chuyển, dỡ hàng và đối chiếu tại B. **09:15 là mốc phát hiện thiếu khi đối chiếu, không phải giờ mất được xác định.** Tình trạng nghiệp vụ phù hợp là “chưa tìm thấy, đang truy vết” với hồ sơ ngoại lệ, chưa phải kết luận mất vĩnh viễn.

D không có bàn giao `K04`, không có lượt mang kiện này đi giao, và khách không xác nhận nhận. Hồ sơ hiện tại không cung cấp căn cứ quy tổn thất vận chuyển `K04` cho D hoặc cho khách. Đây là kết luận theo phạm vi chứng cứ hiện có, không phải tuyên bố loại trừ mọi khả năng bằng suy đoán.

### Tự đối chiếu: trách nhiệm xử lý khác trách nhiệm gây tổn thất

Có thể tổ chức hồ sơ trách nhiệm thành bốn lớp để không đẩy toàn bộ vụ việc cho một đầu mối chỉ vì người đó đang cầm hồ sơ:

| Lớp trách nhiệm | Với K03 | Với K04 |
|---|---|---|
| Giữ hàng, giữ chứng cứ hiện tại | B giữ kiện, ảnh, biên bản và kiểm soát mọi di chuyển tiếp | B và T giữ chứng từ, nhật ký; không ghi một vị trí hàng chưa xác minh |
| Chủ trì xử lý ngoại lệ | Điều phối sự cố tại B nhận hồ sơ, phối hợp A và T | Điều phối tìm hàng tại B làm đầu mối, T phối hợp rà chặng trước |
| Phạm vi điều tra nguyên nhân | Vận chuyển T, dỡ hàng B; kiểm tra đầu vào đóng gói A khi cần | Sau xác nhận nhận của T, qua vận chuyển và giao diện dỡ/nhận B |
| Phê duyệt trách nhiệm và bồi thường | Bộ phận có thẩm quyền khi đủ hồ sơ và căn cứ áp dụng | Chỉ sau xác minh tìm kiếm, phân loại sự cố và căn cứ áp dụng |

Việc chọn điều phối B làm đầu mối là phân công xử lý trong tình huống, không có nghĩa B mặc nhiên chịu tổn thất. Quy trình phải có đầu mối rõ để vụ việc không nằm giữa hai đơn vị trong khi mỗi bên chờ bên kia nhận lỗi.

#### Bảng câu hỏi truy vết đủ cụ thể

| Cần làm rõ | Bên cần phối hợp | Chứng cứ cần yêu cầu, trong quyền truy cập được cấp | Tác động nếu có thêm dữ liệu |
|---|---|---|---|
| `K03` có dấu hiệu ướt trước khi dỡ không? | T, B | Ảnh lúc mở cửa xe, ghi nhận tình trạng khi bắt đầu dỡ, xác nhận người kiểm | Thu hẹp phía vận chuyển hoặc giao diện dỡ; không suy từ tình trạng cả xe |
| Ai thao tác với `K03` trong lúc dỡ? | B, T | Phân công dỡ, nhật ký thao tác, biên bản sự cố liên quan | Làm rõ khoảng có tiếp xúc, chưa đủ một mình để kết luận gây hỏng |
| `K04` có từng xuất hiện vật lý tại B? | B, T | Quét có nguồn gốc, ảnh có mã rõ, bảng kê vị trí tạm, xác nhận đối chiếu | Có thể chuyển trọng tâm tìm kiếm sang một khu hoặc sau một mốc cụ thể |
| `K04` có lên chuyến khác do chia chọn nhầm? | Điều phối B | Bảng kê chuyến đi liên quan trực tiếp, sự kiện liên kết mã kiện | Tìm được dòng bàn giao mới thì nối chuỗi; không tạo bàn giao giả để khớp hệ thống |
| Số 900.000 đồng hình thành thế nào? | Đối soát, chủ hệ thống COD | Phiên bản bảng kê, phạm vi kiện tính tiền, nguồn tính và thay đổi sau giao một phần | Xác định cần điều chỉnh dữ liệu hay quy tắc; chưa kết luận thiếu tiền mặt |

Không yêu cầu xem toàn bộ hoạt động hoặc dữ liệu cá nhân không liên quan. Chỉ thu thập chứng cứ đủ cho các chặng, kiện và khoản tiền đang được điều tra; việc tiếp cận camera, mở hàng hay chia sẻ hồ sơ phải theo quyền đã cấp.

#### Mẫu kết luận có căn cứ

> Hồ sơ `SC-28010` liên quan `K03`, `K04` của vận đơn `VD-28010`. `K03` được T nhận với bao bì ngoài bình thường lúc 06:20, phát hiện ướt lúc 09:08 và xác nhận sổ bên trong ngấm nước lúc 09:12 tại B. B nhận giữ có ngoại lệ lúc 09:15. Phạm vi điều tra ưu tiên gồm vận chuyển T và dỡ hàng B; cần đối chiếu thêm hồ sơ đóng gói A, chưa đủ căn cứ chốt bên gây hư hỏng. `K04` được T ký nhận lúc 06:20 nhưng B chưa nhận khi đối chiếu lúc 09:15, chưa tìm thấy qua kiểm tra lúc 09:25. Trạng thái tự gán “đã nhận tại B” không có chứng cứ nhận dòng kiện. Điều phối B chủ trì tìm kiếm cùng T, lưu riêng sai lệch trạng thái và cập nhật khi có bằng chứng hiện diện hoặc bàn giao mới. Chưa đóng hồ sơ mất hàng và chưa chốt bồi thường. `K01`, `K02` đã giao trong `LG-01`; không có căn cứ kéo D vào trách nhiệm tổn thất hai kiện chưa giao cho D.

Một kết luận tốt chỉ rõ cái gì sẽ làm thay đổi nó. Ví dụ: ảnh gốc có mã `K04` tại một vị trí của B, một bản bàn giao mới được xác minh, hoặc chứng cứ tình trạng `K03` trước khi dỡ. “Chờ kiểm tra thêm” mà không nói kiểm tra gì không đủ để giao việc.

### Tự đối chiếu: xử lý quét trùng, sai thứ tự và mất kết nối

#### Quét trùng không làm tăng số hàng

`EV-B04` đến hai lần nhưng giữ cùng sự kiện nguồn và cùng nội dung. Có một thao tác nhận `K02`, không phải hai kiện và không phải hai lần chuyển quyền giữ hàng.

Yêu cầu nghiệp vụ cần thể hiện:

- Nhận diện sự kiện nguồn duy nhất trong phạm vi nguồn phát; lưu được bản gửi lại để phục vụ kiểm tra.
- Không cộng số lượng thực nhận hoặc tạo thêm dòng bàn giao từ bản gửi lại.
- Nếu cùng mã sự kiện mà nội dung khác nhau, đưa vào ngoại lệ dữ liệu để đối chiếu, không tự chọn bản đến sau.
- Một thao tác quét khác thật sự có thể có mã sự kiện khác, nhưng vẫn không được tự coi cùng mã kiện là hai kiện. Phải kiểm tra đó là quét lại, đổi vị trí hay bàn giao mới có căn cứ.

#### Đến muộn không có nghĩa nghiệp vụ xảy ra muộn

`EV-A04` được nhận lúc 09:40 nhưng phát sinh lúc 06:13. Nó bổ sung chứng cứ xuất hàng trước lần T ký nhận, không kéo `K04` trở lại A sau khi B phát hiện thiếu.

Tương tự, `EV-B05` đến lúc 09:30 nhưng mô tả phát hiện hỏng lúc 09:08. `BK-T-B` ký 09:15 đã ghi nhận ngoại lệ. Không được biến câu chuyện thành “B nhận tốt lúc 09:15, sau đó làm hỏng lúc 09:30” chỉ vì màn hình sắp xếp theo giờ nhận bản tin.

Giờ thiết bị cũng không phải chân lý tuyệt đối. Trong bài, đồng hồ đã được đối chiếu; ở quy trình thực, nếu có dấu hiệu giờ sai hoặc sự kiện được nhập bù, phải giữ nguồn giờ và xác nhận lại bằng biên bản, ảnh, người thao tác. Không tự đổi giờ để làm cho chuỗi trông hợp lý.

#### Trạng thái tự gán sai phải được sửa có dấu vết

`EV-B07` vi phạm điều kiện nhận `K04`: lấy danh sách dự kiến thay cho đối chiếu thực nhận. Kết quả cần làm là:

1. Giữ bản ghi gốc để biết hệ thống đã từng báo gì và vì sao.
2. Ghi nhận sai lệch, liên kết `BK-T-B`, xác nhận `K04` chưa được nhận hợp lệ tại B.
3. Điều chỉnh trạng thái hiệu lực qua thao tác được phân quyền, có lý do và người duyệt theo quy trình; không lặng lẽ xóa lịch sử.
4. Kiểm tra các kết quả đã dùng trạng thái sai: đóng chuyến, báo đủ hàng, phân công giao, thông báo khách, bảng kê và báo cáo trách nhiệm.
5. Tính lại hoặc mở lại kết quả bị ảnh hưởng đúng phạm vi, không sửa trạng thái của `K01`, `K02` đã giao hợp lệ.

BA cần mô tả tác động đến vận hành: một trạng thái nhận sai có thể khiến T được báo đã bàn giao đủ, B không mở tìm kiếm kịp thời và khách nhận thông báo không đúng. Mục tiêu không chỉ là làm nhãn trên màn hình khớp lại.

### Tự đối chiếu: tiền COD là một chuỗi trách nhiệm riêng

Không trộn dòng hàng và dòng tiền thành một phép cộng tổn thất. D có thể không liên quan đến kiện thất lạc nhưng vẫn phải đối soát tiền đã thu trên những kiện thực giao.

| Đại lượng | Cách xác định trong bài | Kết quả |
|---|---|---:|
| COD dự kiến ban đầu của cả đơn | 4 × 300.000 | 1.200.000 đồng |
| COD phải thu của `LG-01` | Chỉ `K01`, `K02` được nhận: 2 × 300.000 | 600.000 đồng |
| Tiền thực thu có chứng từ | `PT-LG01` | 600.000 đồng |
| Tiền D đã nộp, quỹ đã nhận | `BN-D` | 600.000 đồng |
| Bảng kê ứng dụng yêu cầu D nộp | `EV-COD01` | 900.000 đồng |
| Bảng kê vượt nghĩa vụ đã đối chiếu | 900.000 − 600.000 | 300.000 đồng |
| Thiếu nộp so với nghĩa vụ thực tế | 600.000 − 600.000 | 0 đồng |

Với dữ kiện hiện có, có **sai lệch bảng kê 300.000 đồng**, chưa có bằng chứng thiếu tiền mặt của D. Cần kiểm tra bảng kê đã loại đúng kiện chưa giao chưa, có giữ phiên bản kế hoạch cũ không, và có cập nhật kết quả giao một phần không. Đó là các hướng kiểm tra, không phải nguyên nhân đã xác nhận.

Cũng không được gọi 600.000 đồng COD chưa thu của `K03`, `K04` là 600.000 đồng “mất tiền”. Khách chưa nhận hai kiện nên khoản ấy không phát sinh nghĩa vụ thu trong lần giao. Hư hỏng hàng, thất lạc hàng, khoản phải thu và tiền thực nộp là các đối tượng đối soát khác nhau. Khi duyệt bồi thường phải tránh tính trùng hoặc dùng phân bổ COD thay cho giá trị thiệt hại được xác minh.

### Chuyển kết quả truy vết thành quy tắc và tiêu chí nghiệm thu

Bài tập có ích khi kết quả không chỉ nằm trong một bảng điều tra. BA phải giúp hệ thống và vận hành ngăn tái diễn cách suy luận sai.

#### Các quy tắc rút ra

| Quy tắc cần mô tả | Dữ liệu tối thiểu | Hệ quả vận hành |
|---|---|---|
| Xác nhận bàn giao theo kiện và ngoại lệ | Mã kiện, bảng kê, bên nhận, thời điểm, kết quả tình trạng, phạm vi xác nhận | Không chuyển nhận toàn bộ từ tổng dự kiến |
| Tách người giữ hiện tại và phạm vi điều tra nguyên nhân | Lần nhận hợp lệ gần nhất, dấu vết hiện diện, hồ sơ ngoại lệ | Không quy lỗi cho kho chỉ vì kho đang giữ kiện hỏng |
| Một sự kiện nguồn không làm phát sinh hai lần nhận | Nguồn phát, `source_event_id`, nội dung, dấu gửi lại | Không đếm thừa hàng khi thiết bị gửi lại |
| Đối chiếu sự kiện đến muộn trước khi cập nhật trạng thái | Giờ phát sinh, giờ tiếp nhận, nguồn giờ, chứng cứ liên kết | Không đảo ngược trách nhiệm theo thứ tự bản tin |
| Giao một phần cập nhật COD theo đúng kiện thực nhận | Lần giao, danh sách kiện nhận, phân bổ tiền đã được phê duyệt, phiếu thu | Không đòi nhân viên nộp tiền của phần chưa giao |
| Điều chỉnh trạng thái phải truy được lịch sử | Giá trị cũ, giá trị mới, căn cứ, người thực hiện, người duyệt khi cần | Sửa sai mà không xóa dấu vết tranh chấp |

Một trạng thái phục vụ vận hành không cần chứa tất cả thông tin trong tên gọi. Có thể lưu riêng “đang giữ tại B”, “có hư hỏng” và “đang điều tra chặng T–B”. Quan trọng là không để một nhãn “tại B” bị hiểu thành “B gây tổn thất”.

#### Tiêu chí nghiệm thu theo chính dữ liệu bài tập

**Tình huống 1: nhận thiếu tại hub**

- Với `BK-T-B` có bốn dòng dự kiến nhưng chỉ ba dòng được xác nhận, khi hoàn tất bàn giao, hệ thống ghi B nhận ba kiện và giữ `K04` trong ngoại lệ chưa nhận.
- Chữ ký phạm vi ba dòng không chuyển `K04` sang đã nhận; không được báo “đủ 4/4”.
- Có thể mở hồ sơ tìm `K04` mà không hủy bàn giao hợp lệ của ba kiện còn lại.

**Tình huống 2: nhận kiện hỏng có ngoại lệ**

- Khi B nhận `K03` kèm `BB-HH03`, lịch sử thể hiện B nhận giữ kiện hỏng, không thể hiện B nhận tốt.
- Có thể truy từ kiện tới ảnh, biên bản và thời điểm phát hiện. Màn hình phân công xử lý không tự gán bên gây hỏng.
- Không tự phân công `K03` sang lần giao `LG-01` chỉ vì cùng vận đơn với hai kiện đủ điều kiện giao.

**Tình huống 3: quét trùng và sự kiện đến muộn**

- Khi `EV-B04` được gửi lại, số kiện B nhận vẫn là ba và `K02` chỉ có một kết quả nhận hợp lệ của chặng này.
- Khi `EV-B05` đến sau lúc ký nhận, thời điểm phát hiện hỏng vẫn là 09:08; ngoại lệ không bị ghi thành hư hỏng mới phát sinh lúc 09:30.
- Khi `EV-A04` đến lúc 09:40, dữ liệu truy vết đặt mốc quét tại 06:13, giữ giờ nhận bản tin để kiểm tra; không chuyển người giữ hàng về A.

**Tình huống 4: điều chỉnh trạng thái nhận sai**

- Khi đối chiếu `EV-B07`, người được phân quyền có thể ghi nhận và điều chỉnh trạng thái hiệu lực `K04` theo bằng chứng chưa nhận.
- Sau điều chỉnh vẫn xem được trạng thái cũ và lý do. Các kết quả đóng chuyến hoặc thông báo dựa trên nhận đủ được đưa vào danh sách rà lại.
- Trạng thái giao của `K01`, `K02` không bị lùi vì sai lệch riêng của `K04`.

**Tình huống 5: giao một phần và đối soát COD**

- Với `POD-LG01` chỉ xác nhận hai kiện, kết quả lần giao là giao phần được giao hợp lệ, không phải giao đủ đơn.
- Nghĩa vụ thu và nộp của lần này là 600.000 đồng; có phiếu thu và nộp quỹ cùng số tiền thì chênh thiếu tiền mặt bằng 0.
- Bảng kê 900.000 đồng được đánh dấu lệch 300.000 đồng để kiểm tra, không tự chuyển sang khoản D làm mất và không cộng vào hồ sơ hư hỏng/thất lạc hàng.

Các tiêu chí trên cần được kiểm tra cả ở màn hình thao tác, lịch sử kiện, bảng kê và kết quả đối soát. Chỉ sửa giao diện nhưng báo cáo vẫn dùng trạng thái sai thì chưa đạt mục tiêu nghiệp vụ.

### Các quyết định thiết kế và lý do

1. **Lấy dòng kiện làm đơn vị chốt bàn giao:** cùng một vận đơn nhưng ba kết quả khác nhau: giao thành công, nhận hỏng và chưa nhận. Nếu chỉ có trạng thái vận đơn, việc sửa `K04` có thể làm mất kết quả giao hợp lệ của `K01`, `K02`.
2. **Lưu riêng tình trạng, người giữ và phạm vi điều tra:** B phải bảo quản `K03` sau nhận nhưng chưa được chứng minh gây hỏng trước nhận. Tách ba lớp giúp vừa giao được việc ngay vừa không biến phân công xử lý thành kết luận quy lỗi.
3. **Dùng định danh sự kiện kèm hai mốc thời gian:** cùng nguồn và cùng mã sự kiện chỉ có một hiệu lực nghiệp vụ; giờ phát sinh dùng dựng chuỗi khi đã xác minh, giờ tiếp nhận dùng giải thích độ trễ. Cách này giữ được bằng chứng mất mạng mà không làm tăng hàng hoặc đảo người giữ.
4. **Đối soát COD theo lần giao và kiện được khách nhận:** tiền của `LG-01` chỉ gắn `K01`, `K02`; sai lệch bảng kê là hồ sơ dữ liệu riêng. Nhờ vậy không biến 300.000 đồng bảng kê vượt nghĩa vụ thành thiếu quỹ hoặc cộng trùng vào tổn thất hàng.

Nhánh ngoại lệ quan trọng là `K04`: dù ứng dụng từng báo đã nhận tại B, sản phẩm vẫn giữ lịch sử sai, mở tìm kiếm và chỉ điều chỉnh trạng thái hiệu lực theo chứng cứ. Nếu tìm được bằng chứng mới, cập nhật phạm vi điều tra có phiên bản, không viết lại quá khứ cho khớp một kết luận có sẵn.

</details>

## Biến thể kiểm tra cách lập luận

Các biến thể sau **độc lập**, không cộng dồn vào tình huống gốc hoặc vào nhau.

### Biến thể A: tìm thấy chứng cứ K04 đã ở B

Bổ sung một ảnh gốc đã xác minh, thấy rõ mã `K04` trên xe đẩy của B lúc 09:04 và nhật ký vị trí tạm tương ứng. Chưa có bằng chứng kiện đi đâu sau đó.

<details>
<summary>Đáp án gợi ý cho biến thể này</summary>

Không còn được nói “không có bằng chứng hiện diện tại B”. Ưu tiên tìm tại khu dỡ, khu tạm và luồng di chuyển của B sau 09:04. Tuy vậy, ảnh không tự tạo chữ ký nhận kiện hay chứng minh ai làm mất. Phải giữ hai sự thật: T là bên nhận bàn giao hợp lệ gần nhất theo chứng từ đang có; B đã có chứng cứ hiện diện vật lý của kiện. Cần làm rõ quyền kiểm soát thực tế ở giao diện này để điều chỉnh phạm vi điều tra.

</details>

### Biến thể B: phát hiện mức hư hỏng tăng sau khi B nhận

Giả sử hồ sơ nhận `K03` ghi chỉ một góc của bộ sổ bị ướt. Một lần kiểm lại có phép tại B sau đó ghi toàn bộ bộ sổ ngấm nước, có chuỗi ảnh và niêm giữ đủ để đối chiếu.

<details>
<summary>Đáp án gợi ý cho biến thể này</summary>

Phải tách tình trạng đã nhận và tình trạng tăng thêm trong thời gian B giữ. Mở phạm vi điều tra bảo quản sau nhận, không sửa biên bản ban đầu để biến toàn bộ hư hỏng thành đã có trước. Cũng không dùng hư hỏng tăng thêm để xóa trách nhiệm điều tra nguyên nhân phần hỏng ban đầu. Chưa có nguyên nhân và định lượng thì chưa phân bổ bồi thường bằng tỷ lệ tùy ý.

</details>

### Biến thể C: tiền nộp thấp hơn phiếu thu

Chỉ thay dữ kiện nộp quỹ: D nộp 500.000 đồng và quỹ xác nhận đúng 500.000 đồng; phiếu thu khách vẫn là 600.000 đồng, bảng kê ứng dụng vẫn 900.000 đồng.

<details>
<summary>Đáp án gợi ý cho biến thể này</summary>

Chênh thiếu so với tiền phải nộp của lần giao là 100.000 đồng, còn bảng kê vẫn lệch tăng 300.000 đồng so với nghĩa vụ đúng. Hai khoản cần hai hướng xác minh khác nhau. Không gọi toàn bộ 400.000 đồng chênh giữa 900.000 và 500.000 là tiền D làm mất. Chênh thiếu 100.000 đồng cần đối chiếu việc thu, giữ và nộp tiền; chưa đủ một mình để khẳng định chiếm dụng hay nguyên nhân cụ thể.

</details>

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Dùng “xe đến B” để chốt B nhận mọi kiện | Nhầm sự kiện phương tiện với kiểm đếm kiện; có thể đóng thiếu hàng thành đủ | Sai: xe đến = B nhận 4. Đúng: đối chiếu từng dòng `BK-T-B`; B nhận 3, `K04` chưa nhận. |
| Quy toàn bộ hư hỏng cho B vì B ký cuối | Bỏ qua ngoại lệ và thời điểm phát hiện; hồ sơ xử lý bị biến thành kết luận gây lỗi | Ghi rõ B nhận giữ `K03` đã hỏng lúc 09:15; điều tra riêng tình trạng trước nhận và bảo quản sau nhận. |
| Đếm một bản gửi lại là một kiện mới | Đếm bản tin thay vì đối tượng và sự kiện nghiệp vụ; tồn kho, đóng chuyến bị tăng ảo | Nhận diện theo nguồn phát và `source_event_id`, đối chiếu nội dung; lưu dấu gửi lại nhưng không thêm hiệu lực cho `EV-B04`. |
| Xếp chuỗi chỉ theo giờ máy chủ tiếp nhận | Không phân biệt thao tác với đồng bộ; có thể quy hỏng sau nhận hoặc kéo người giữ về chặng trước | Giữ hai mốc giờ và nguồn giờ; đặt `EV-B05` tại 09:08 trong dòng nghiệp vụ, vẫn lưu giờ nhận 09:30. |
| Xóa `EV-B07` để trạng thái nhìn có vẻ đúng | Xem sửa dữ liệu như xóa lỗi; mất căn cứ giải thích thông báo hoặc đóng chuyến sai | Lưu bản gốc, ghi căn cứ `BK-T-B`, người sửa và lịch sử trạng thái hiệu lực; rà các kết quả phụ thuộc đúng phạm vi. |
| Kết luận D thiếu 300.000 đồng từ bảng kê 900.000 đồng | Lấy nghĩa vụ chưa đối chiếu làm tiền mặt phải nộp; có thể đòi tiền sai người | Đối chiếu `POD-LG01`, phân bổ COD, phiếu thu, xác nhận quỹ: phải nộp 600.000, đã nộp 600.000; bảng kê lệch tăng 300.000. |
| Chốt mất vĩnh viễn hoặc bồi thường từ “chưa tìm thấy” | Nhầm kết quả tìm kiếm hiện tại với kết luận sự cố cuối cùng; đóng hồ sơ khi chứng cứ chưa đủ | Duy trì hồ sơ truy vết, đầu mối và chứng cứ cần bổ sung; chỉ trình quyết định cuối khi đạt điều kiện tìm kiếm, căn cứ và thẩm quyền được xác nhận. |

## Bài thực hành

Bốn bài dưới đây là **bốn ca độc lập**, không cộng dồn vào `SC-28010` hay vào nhau. Mọi mốc giờ trong từng ca cùng ngày, cùng múi giờ UTC+7, đồng hồ đã đối chiếu; hàng hóa đều là hàng thông thường không nguy hiểm. Quy tắc chung: chỉ chuyển nhận theo dòng kiện đã kiểm đếm và bên nhận xác nhận; dự kiến, xe đến hoặc quét đơn lẻ không thay thế việc đó.

### Bài 1 — Đọc phạm vi chữ ký

Vận đơn `VD-P1` có `P11`, `P12`, `P13`. X và T ký bảng bàn giao đủ ba kiện lúc 07:00, bao bì ngoài bình thường. Lúc 09:00, bảng T → Y in dự kiến ba dòng nhưng bên nhận chỉ xác nhận `P11`, `P12`; dòng `P13` ghi “chưa thấy, chưa nhận”. Chưa có bằng chứng vật lý khác về `P13`.

**Đầu ra:** lập bảng ba dòng với kết quả nhận tại Y và bên nhận hợp lệ gần nhất; ghi một kết luận về `P13` cùng hai hướng tìm kiếm cụ thể. Không kết luận bên gây mất.

### Bài 2 — Đồng bộ muộn và bản gửi lại

T ký nhận `P21` từ X lúc 07:00, bao bì ngoài khô. Nhật ký tại Y gồm: nguồn `Y-SCAN`, sự kiện `E21` ghi nhận bao bì ướt lúc 09:03, nhận máy chủ 09:20; cùng `E21` và cùng nội dung được gửi lại lúc 09:22. Biên bản có chữ ký T và Y lúc 09:08 ghi Y nhận giữ `P21` có ngoại lệ ướt. Không có mở kiểm bên trong và không có chứng cứ đủ xác định thời điểm tác động nước.

**Đầu ra:** dựng thứ tự nghiệp vụ; xác định số kiện thực nhận, số lần hiệu lực của `E21`; viết kết luận tối đa ba câu phân biệt bao bì ngoài với hàng bên trong và phạm vi cần điều tra.

### Bài 3 — Giao một phần và hai loại lệch COD

Đơn `DH-P3`, vận đơn `VD-P3` có `P31`, `P32`, `P33`; mỗi kiện phân bổ COD 200.000 đồng. Người bán cho phép giao một phần. D nhận và mang đúng hai kiện trong lần giao `LG-P3`: `P31`, `P32`, khách nhận cả hai và ký phiếu thu 400.000 đồng; `P33` còn ở hub, chưa giao. Quỹ xác nhận D nộp 350.000 đồng. Bảng kê ứng dụng yêu cầu nộp 600.000 đồng; không có phí, đặt cọc hay điều chỉnh khác.

**Đầu ra:** tính nghĩa vụ thu/nộp, lệch tăng của bảng kê so với nghĩa vụ và thiếu nộp so với nghĩa vụ; đề xuất hai luồng xác minh riêng. Nêu điều không được suy ra về `P33` hoặc ý định của D.

### Bài 4 — Thiết kế cập nhật kết luận khi tìm được chứng cứ mới

T ký nhận `P41` lúc 07:00. Lúc 09:15, Y không kiểm thấy và chưa ký nhận `P41`; hệ thống lại gán “Y đã nhận” từ kế hoạch lúc 09:16. Hồ sơ `SC-P4` mở lúc 09:25 ghi T là bên nhận hợp lệ gần nhất và chưa có chứng cứ kiện ở Y. Lúc 10:00, người được quyền xác minh nhận ảnh gốc cho thấy rõ `P41` trên xe đẩy Y lúc 09:04, kèm nhật ký vị trí tạm phù hợp; chưa biết kiện đi đâu sau đó. Không bổ sung chữ ký nhận hay bằng chứng giao khách.

**Đầu ra:** viết bản cập nhật hồ sơ gồm dữ kiện thay đổi, điều giữ nguyên, phạm vi điều tra, đầu mối và việc cần làm; đề xuất ít nhất ba tiêu chí Given–When–Then cho điều chỉnh có dấu vết mà không tự chốt người gây mất.

<details>
<summary>Đáp án gợi ý cho Bài 1–4</summary>

**Bài 1.**

| Kiện | Kết quả nhận tại Y | Bên nhận hợp lệ gần nhất |
|---|---|---|
| `P11` | Y đã nhận theo dòng xác nhận | Y |
| `P12` | Y đã nhận theo dòng xác nhận | Y |
| `P13` | Y chưa nhận, đang thiếu khi đối chiếu | T |

`P13` chưa tìm thấy khi đối chiếu, không phải đã xác định mất ở T. T cần rà xe và chứng từ chặng từ 07:00; Y cùng T rà khu dỡ, khu tạm và thao tác nhận thiếu. Hai hướng cần chạy song song vì chưa có chữ ký tại Y không chứng minh kiện chưa từng xuống khu Y.

**Bài 2.** Thứ tự đúng: 07:00 T nhận ngoài khô → 09:03 phát hiện bao bì ướt → 09:08 Y nhận có ngoại lệ → 09:20 máy chủ nhận `E21` → 09:22 nhận bản gửi lại. Y nhận **một kiện**, `E21` có **một hiệu lực nghiệp vụ**, dù có hai bản truyền. Kết luận: bao bì đổi từ khô sang ướt trong khoảng cần điều tra sau lần T nhận đến khi Y phát hiện; chưa biết tình trạng hàng bên trong. Y giữ kiện có ngoại lệ từ 09:08, không phải nhận tốt rồi hỏng lúc 09:20. Cần rà vận chuyển và giao diện dỡ/nhận, chưa đủ chứng cứ quy nguyên nhân cho một bên.

**Bài 3.** Nghĩa vụ thu và nộp của `LG-P3` là 2 × 200.000 = **400.000 đồng**. Bảng kê lệch tăng 600.000 − 400.000 = **200.000 đồng**; thiếu nộp so với nghĩa vụ là 400.000 − 350.000 = **50.000 đồng**. Luồng một kiểm tra danh sách kiện và phiên bản bảng kê sau giao một phần; luồng hai đối chiếu phiếu thu, việc giữ/nộp tiền và xác nhận quỹ cho 50.000 đồng. Không gộp 250.000 đồng thành tiền D làm mất; không coi `P33` chưa giao là hàng thất lạc hay tiền mặt đã bị mất, cũng chưa kết luận ý định của D từ chênh lệch.

**Bài 4.** Cập nhật `SC-P4` lúc 10:00: đã có chứng cứ hiện diện `P41` tại Y lúc 09:04; nhận định cũ “chưa có chứng cứ ở Y” chỉ còn đúng ở phiên bản trước khi bổ sung. T vẫn là bên nhận bàn giao hợp lệ gần nhất theo chữ ký đang có; ảnh không tự tạo bàn giao. Điều phối Y chủ trì cùng T rà xe đẩy, vị trí tạm và luồng di chuyển sau 09:04, lưu ảnh gốc cùng kết quả xác minh; chưa chốt người gây mất, mất vĩnh viễn hoặc bồi thường.

- **Given** hồ sơ cũ và ảnh đã xác minh, **When** bổ sung chứng cứ, **Then** lưu người cập nhật, giờ cập nhật 10:00, mốc hiện diện 09:04 và liên kết ảnh; vẫn đọc được phiên bản trước. Hai giờ phục vụ hai mục đích khác nhau.
- **Given** trạng thái nhận sai từ kế hoạch, **When** người được phân quyền điều chỉnh theo hồ sơ, **Then** ghi chưa có nhận hợp lệ, giữ trạng thái cũ/lý do/căn cứ và không tự phát sinh chữ ký hoặc giao khách. Chứng cứ hiện diện không đồng nghĩa chấp nhận bàn giao.
- **Given** đã có vị trí hiện diện mới, **When** cập nhật phạm vi điều tra, **Then** ưu tiên luồng Y sau 09:04 nhưng vẫn yêu cầu T phối hợp và không tự gán bên gây mất. Phạm vi điều tra thay đổi không phải là kết luận nguyên nhân.
- **Given** kết quả đóng chuyến từng dùng trạng thái sai, **When** rà phụ thuộc, **Then** lập danh sách cần mở lại/điều chỉnh đúng `P41`, có căn cứ và không sửa các kiện khác không liên quan. Việc sửa phải đi tới kết quả vận hành, không chỉ nhãn hiển thị.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao vận đơn “đã đến hub” không chứng minh mọi kiện đã được hub nhận?
2. “Nhận giữ có ngoại lệ” khác “gây hư hỏng” ở điểm nào?
3. Khi cùng nguồn và cùng mã sự kiện xuất hiện với hai nội dung khác nhau, có được chọn bản đến sau làm đúng không? Vì sao?
4. Vì sao cần lưu cả giờ phát sinh và giờ tiếp nhận dù đồng hồ thiết bị đã được đối chiếu?
5. Một ảnh gốc có mã kiện tại khu dỡ có thể thay đổi điều gì và chưa tự chứng minh điều gì?
6. COD chưa thu của kiện chưa giao khác tiền đã thu nhưng chưa nộp ở điểm nào khi xử lý tổn thất?

<details>
<summary>Đáp án gợi ý cho Câu hỏi 1–6</summary>

1. Đó có thể là trạng thái phương tiện hoặc tổng hợp vận đơn. Phải có phạm vi dòng kiện đã kiểm đếm và bên nhận xác nhận; nếu không, phần thiếu bị che lấp trong trạng thái tổng.
2. Nhận giữ xác định người chịu trách nhiệm bảo quản tiếp và tình trạng tại lúc nhận; gây hỏng cần chứng cứ về nguyên nhân và giai đoạn phát sinh. Người nhận kiện đã hỏng không vì thế trở thành bên gây hỏng trước nhận.
3. Không. Đây là xung đột dữ liệu, không phải bản gửi lại giống hệt; phải giữ cả hai phiên bản, nguồn gốc và mở đối chiếu với chứng từ/người thao tác để tránh ghi đè chứng cứ.
4. Giờ phát sinh giúp dựng trình tự nghiệp vụ; giờ tiếp nhận giải thích mất mạng, trễ đồng bộ và việc hệ thống đã biết gì tại từng thời điểm. Bỏ một mốc sẽ khó lý giải các kết luận hoặc thông báo từng được tạo trước khi đủ dữ liệu.
5. Ảnh đã xác minh có thể xác nhận hiện diện và thu hẹp khu vực, mốc cần tìm. Nó chưa tự chứng minh chấp nhận bàn giao, hành vi gây mất hay trách nhiệm bồi thường; cần nối thêm chứng cứ kiểm soát và di chuyển.
6. Kiện chưa giao chưa phát sinh nghĩa vụ thu trong lần giao theo quy tắc bài, nên không phải tiền mặt bị thiếu. Tiền đã thu nhưng chưa nộp là chênh cần đối soát trên chuỗi giữ/nộp tiền; phải tách khỏi thiệt hại hàng để tránh tính trùng và quy trách nhiệm sai.

</details>

## Checklist nghiệm thu

- [ ] Mọi dòng kết luận chỉ rõ mã kiện; đơn hàng, vận đơn và lần giao không bị dùng thay thế mã kiện.
- [ ] Mỗi chặng nhận có bên giao, bên nhận, mốc kiểm đếm, tình trạng, chứng từ và phạm vi dòng được xác nhận.
- [ ] Tổng thực nhận bằng số kiện có xác nhận hợp lệ, không bằng tổng kế hoạch hoặc số bản tin quét.
- [ ] Bản gửi lại cùng nguồn, mã sự kiện và nội dung không tăng số lượng hoặc tạo lần bàn giao mới; xung đột nội dung được giữ để đối chiếu.
- [ ] Sự kiện đến muộn giữ đủ hai mốc giờ, nguồn giờ và liên kết chứng cứ; không lùi người giữ theo thứ tự tiếp nhận bản tin.
- [ ] Hồ sơ hư hỏng tách tình trạng ngoài, tình trạng trong, thời điểm phát hiện và phạm vi kiểm tra được phép.
- [ ] Hồ sơ kiện chưa tìm thấy nêu lần nhận hợp lệ gần nhất, chứng cứ hiện diện, khoảng chưa quan sát và việc cần tìm tiếp; chưa tự chốt mất vĩnh viễn.
- [ ] Người giữ chứng cứ, đầu mối xử lý và phạm vi điều tra nguyên nhân được ghi riêng; kết luận bồi thường để đúng thẩm quyền.
- [ ] Trạng thái sai được điều chỉnh có lịch sử và căn cứ; các kết quả đóng chuyến, phân công hoặc thông báo bị ảnh hưởng được rà đúng phạm vi.
- [ ] Giao một phần có bằng chứng nhận theo kiện; nghĩa vụ COD, tiền thu, tiền nộp và bảng kê được đối chiếu riêng theo lần giao.
- [ ] Lệch bảng kê, thiếu tiền mặt và thiệt hại hàng được tách hồ sơ; không cộng trùng hoặc dùng COD thay giá trị bồi thường.
- [ ] Chỉ thu thập/chia sẻ chứng cứ thuộc phạm vi được cấp quyền; hồ sơ nêu bằng chứng nào sẽ làm thay đổi kết luận hiện tại.

## Kết luận

Lần theo chuỗi bàn giao là dựng lại **ai đã xác nhận nhận kiện nào, trong tình trạng nào, tại mốc nào và dựa trên chứng cứ gì**. Sau đó mới khoanh vùng khoảng chưa quan sát được và phân công tìm kiếm, điều tra, bảo quản chứng cứ.

Trong tình huống này, `K03` đang được B giữ có ngoại lệ hư hỏng; `K04` chưa tìm thấy và chưa có nhận hợp lệ tại B; `K01`, `K02` đã giao trong một lần giao một phần; COD thực thu và thực nộp của lần giao khớp 600.000 đồng. Không kết luận lỗi gây tổn thất từ một trạng thái tổng, một bản tin đến muộn, một quét trùng hay một số tiền trên bảng kê chưa được đối chiếu.

## Tài liệu tham khảo

Các nguồn dưới đây là chuẩn truy xuất để đối chiếu cấu trúc dữ liệu và chứng cứ, không tự đặt ra trách nhiệm bồi thường hay quy tắc COD cho tình huống. Liên kết dẫn tới cổng tiêu chuẩn chính thức của GS1; tra theo đúng tên và phiên bản nêu dưới đây.

1. [GS1 — EPCIS 2.0, Electronic Product Code Information Services](https://www.gs1.org/standards). Tra mô hình sự kiện truy xuất, đối tượng, thời gian sự kiện và thời gian ghi nhận; dùng để rà khả năng nối lịch sử kiện giữa các chặng.
2. [GS1 — Core Business Vocabulary 2.0](https://www.gs1.org/standards). Tra từ vựng dùng cùng EPCIS về bước nghiệp vụ, trạng thái và nguồn/đích; dùng để tránh trộn nhãn vận hành với kết luận gây tổn thất.
3. [GS1 — Global Traceability Standard, Release 2.0](https://www.gs1.org/standards). Tra các sự kiện theo dõi trọng yếu và dữ liệu cần lưu tại các điểm chuỗi cung ứng; dùng để rà phạm vi chứng cứ xuyên qua từng lần bàn giao.
