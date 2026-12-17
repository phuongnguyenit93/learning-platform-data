# Thực hành xác định chặng cần tra soát khi bao đủ nhưng thiếu kiện bên trong

> **Trọng tâm bài học:** Khoanh vùng chặng cần tra soát từ bằng chứng hiện diện và vắng mặt của từng kiện, ngay cả khi số bao đã nhận đủ. **Nguyên tắc cốt lõi:** Nhận bao không tự xác nhận thành phần bên trong; ưu tiên kiểm tra một công đoạn không đồng nghĩa kết luận trách nhiệm của công đoạn đó.

## Mục tiêu học tập

- Tách chênh lệch số bao khỏi chênh lệch thành phần kiện trong bao.
- Đối chiếu danh sách kiện theo đúng phiên bản đóng bao, không dùng danh sách hiện tại để sửa lại lịch sử.
- Phân biệt sự kiện quét vật lý, thao tác gán kiện vào danh sách và bản tin đồng bộ.
- Xác định khoảng tra soát có căn cứ, sau đó chọn điểm ưu tiên điều tra trong khoảng đó.
- Viết yêu cầu tra soát và tiêu chí nghiệm thu để không đóng nhầm sự cố khi đã nhận đủ bao nhưng vẫn thiếu kiện.

Trong nhận chuyến và dỡ tải, câu “đã nhận đủ bao” chỉ xác nhận ở cấp bao. Nó không tự xác nhận rằng mọi kiện dự kiến bên trong đã đến nơi. Một bao có thể được mở hợp lệ tại điểm trung chuyển rồi đóng lại; danh sách kiện có thể được kế thừa từ lần đóng trước; một bản tin quét có thể tới hệ thống muộn. Nếu chỉ nhìn trạng thái chuyến hoặc tổng số lượt quét, người phân tích dễ chuyển yêu cầu tra soát nhầm cho nhà xe, kho gửi hoặc kho nhận.

Bài thực hành này tập trung vào việc khoanh vùng chặng và công đoạn cần tra soát bằng chuỗi bằng chứng bàn giao. Mục tiêu không phải suy đoán ai làm mất hàng, mà là trả lời được: **kiện được xác nhận hiện diện lần cuối ở đâu, lần kiểm tra đầu tiên nào chứng minh kiện không có mặt, và cần kiểm chứng khoảng trống nào giữa hai mốc đó?**

## 1. Bối cảnh và giới hạn tình huống

Toàn bộ mã, thời điểm và số liệu dưới đây là **dữ liệu giả định phục vụ học tập**, không mô tả một vụ việc thực tế. Hàng hóa là hàng thông thường, được vận chuyển theo quy trình hợp lệ. Không có dữ liệu thực hành bên ngoài cần tra cứu.

Phạm vi bài là từ kho gom, qua điểm trung chuyển, đến kiểm đếm tại kho nhận. Chưa có giao hàng cho người nhận cuối và chưa phát sinh thu hộ. Các quy tắc về hợp đồng vận chuyển, bồi thường hoặc xử lý trách nhiệm tài chính không được suy ra chỉ từ kết quả tra soát vận hành.

## 2. Khung phân tích: đúng đối tượng, đúng mốc, đúng bằng chứng

### 2.1. Đơn hàng, kiện hàng, vận đơn, bao và lần giao

| Đối tượng | Ý nghĩa trong bài | Không được suy ra từ đối tượng này |
|---|---|---|
| Đơn hàng | Yêu cầu mua bán hoặc yêu cầu thực hiện đơn của khách hàng | Một đơn không nhất thiết tương ứng đúng một kiện |
| Kiện hàng | Đơn vị vật lý mang mã riêng để quét và bàn giao | Có tên trên danh sách không đồng nghĩa đang nằm trong bao |
| Vận đơn | Hồ sơ vận chuyển liên kết các kiện theo cấu hình nghiệp vụ | Trạng thái vận đơn không thay thế bằng chứng từng kiện |
| Bao | Đơn vị gom nhiều kiện, có mã bao và lịch sử đóng, mở, niêm phong | Nhận đủ bao không đồng nghĩa nhận đủ các kiện dự kiến |
| Lần giao | Một lần thực hiện giao tới người nhận cuối | Nhận chuyến hoặc nhận bao tại kho không phải một lần giao |

Trong tình huống này, một vận đơn được phép liên kết nhiều kiện. Đây là giả định của bài, không phải quy tắc bắt buộc cho mọi doanh nghiệp. Với vận đơn nhiều kiện, chỉ cần một kiện chưa được xác nhận thì không được tự kết luận toàn bộ vận đơn đã được nhận đủ tại kho đích.

### 2.2. Ba lớp đối chiếu cần tách riêng

**Lớp 1: Bao trên chuyến.** Đối chiếu tập mã bao phải nhận với tập mã bao thực nhận. Không chỉ so tổng số: nhận nhầm một bao vẫn có thể làm tổng số bằng nhau.

**Lớp 2: Vòng đời đóng bao.** Đối chiếu mã bao, lần đóng, phiên bản bảng kê và mã niêm phong. Cùng một mã bao có thể có hai lần đóng khác nhau sau khi được mở tại điểm trung chuyển.

**Lớp 3: Thành phần kiện.** Đối chiếu tập mã kiện phải có trong lần đóng đang được giao nhận với tập mã kiện thực tế quan sát được khi mở bao.

Ba lớp này có thể cho ba kết luận khác nhau, ví dụ: đủ bao, niêm phong khớp, nhưng thiếu hai kiện. Không ép chúng về một cờ “đã nhận đủ” duy nhất.

### 2.3. Hai mốc khoanh vùng tra soát

Với từng kiện đang thiếu, xác định:

1. **Mốc hiện diện cuối cùng đã được xác thực:** một sự kiện vật lý đủ tin cậy để nói kiện đã ở địa điểm đó, không chỉ có mã kiện trong bảng kê.
2. **Mốc vắng mặt đầu tiên đã được xác thực:** lần mở bao hoặc kiểm đếm có kiểm soát cho thấy kiện không có trong tập thực nhận.

Khoảng giữa hai mốc là phạm vi cần làm rõ. Trong phạm vi ấy, có thể ưu tiên một công đoạn vì bằng chứng nghiêng về công đoạn đó. Tuy nhiên, **ưu tiên tra soát không phải kết luận mất hàng hay quy trách nhiệm**.

Một sự kiện “đã xuất bao” chứng minh việc di chuyển bao theo mức kiểm soát đã ghi nhận. Nó không tự tạo thêm bằng chứng hiện diện cho từng kiện nếu điểm xuất không kiểm tra thành phần bên trong.

## 3. Sản phẩm mẫu: hồ sơ tra soát đầu-cuối

Sản phẩm mẫu gồm hồ sơ đầu vào, năm yêu cầu SM1–SM5 và bộ đầu ra đối chiếu tương ứng. Kết quả đi từ kiểm đếm tại C đến khoanh vùng, lập phiếu và đặc tả nghiệm thu; điểm kết thúc là một hồ sơ tra soát còn mở đúng căn cứ, không phải một kết quả tìm thấy hàng được tự thêm vào đề.

### 3.1. Tuyến vận chuyển và quy trình được phép

```mermaid
flowchart TD
    A["Kho A: đóng B01 và B02"] --> B["AB-01: bàn giao đúng hai bao"]
    B --> C["Trung chuyển B: nhận và đối chiếu bao"]
    C --> D["B01: mở hợp lệ và kiểm đếm từng kiện"]
    D --> E["B01: đóng lần 2 và lập bảng kê v2"]
    C --> F["B02: giữ nguyên lần đóng 1"]
    E --> G["BC-01: bàn giao bao và niêm phong tương ứng"]
    F --> G
    G --> H["Kho C: nhận đủ hai mã bao"]
    H --> I["Mở có kiểm soát và đối chiếu thành phần"]
    I --> J["Đủ thành phần: xác nhận riêng từng kiện"]
    I --> K["Thiếu thành phần: giữ chênh lệch và khoanh vùng tra soát"]
```

Sơ đồ mô tả các mốc vận hành và quan hệ bằng chứng, không hướng dẫn kỹ thuật mở hay can thiệp niêm phong. Việc mở, kiểm đếm và đóng lại chỉ thuộc quy trình được ủy quyền.

Có hai bao trên toàn tuyến: `B01` và `B02`. Bao `B02` không được mở tại B. Bao `B01` được mở hợp lệ tại B và có lần đóng thứ hai trước khi chuyển tới C.

Các giả định kiểm soát của bài:

- Mọi thời điểm đều thuộc ngày N, cùng múi giờ UTC+7. Đồng hồ thiết bị đã được đối chiếu và sai số không làm thay đổi thứ tự các mốc chính trong hồ sơ.
- Mã kiện gắn với kiện vật lý. Các sự kiện được gọi là “xác thực” đã được đối chiếu với biên bản hoặc hình ảnh phù hợp, không phải chỉ quét nhãn rời.
- Mỗi kiện chỉ có một quan hệ bao có hiệu lực tại một thời điểm. Chưa có lệnh tách kiện, chuyển bao, chuyển tuyến hoặc sửa bảng kê hợp lệ nào giải thích việc vắng mặt của `K04`, `K05`.
- Một danh sách được kế thừa chỉ là dữ liệu dự kiến. Để xác nhận thành phần đóng bao, quy trình yêu cầu quét vật lý từng kiện ở công đoạn đóng.
- Nhân viên tại B đã có thể hoàn tất đóng bao dù chưa quét đủ. Đây là lỗ hổng cần phân tích, không phải quy tắc đúng cần giữ lại.

### 3.2. Quan hệ hàng hóa dự kiến tới C

| Bao dự kiến | Kiện | Đơn hàng | Vận đơn | Ghi chú |
|---|---|---|---|---|
| B01 | K01 | DH01 | VD01 | Cùng vận đơn với K02 |
| B01 | K02 | DH01 | VD01 | Cùng vận đơn với K01 |
| B01 | K03 | DH02 | VD02 | Một kiện |
| B01 | K04 | DH03 | VD03 | Có yêu cầu thu hộ 420.000 đồng khi giao cuối |
| B01 | K05 | DH04 | VD04 | Không thu hộ |
| B02 | K06 | DH05 | VD05 | Một kiện |
| B02 | K07 | DH06 | VD06 | Một kiện |
| B02 | K08 | DH07 | VD07 | Một kiện |
| B02 | K09 | DH08 | VD08 | Một kiện |

Tổng dự kiến là **2 bao, 9 kiện, 8 vận đơn và 8 đơn hàng**. Số lần giao tới người nhận cuối bằng 0. Việc `VD01` có hai kiện không làm số vận đơn tăng thành 9.

### 3.3. Lịch sử bao và bảng kê

| Bao và lần đóng | Nơi đóng | Bảng kê chốt | Kiện trong bảng kê | Niêm phong | Căn cứ xác nhận thành phần |
|---|---|---|---|---|---|
| B01, lần 1 | A | BK-B01-v1 | K01, K02, K03, K04, K05 | NP-A01 | Đủ 5 mã quét vật lý khi đóng; có kiểm đếm đối chiếu |
| B01, lần 2 | B | BK-B01-v2 | K01, K02, K03, K04, K05 | NP-B01 | Danh sách kế thừa 5 kiện; chỉ 3 kiện có quét vật lý khi đóng |
| B02, lần 1 | A | BK-B02-v1 | K06, K07, K08, K09 | NP-A02 | Đủ 4 mã quét vật lý khi đóng; bao không mở tại B |

`BK-B01-v1` và `BK-B01-v2` đều có năm mã kiện nhưng **không tương đương về chất lượng bằng chứng**. V1 có đủ quét đóng thực tế. V2 giữ nguyên danh sách nhưng thiếu hai xác nhận vật lý. C không được nhận lại niêm phong `NP-A01` cho B01 vì niêm phong đó đã được mở hợp lệ tại B.

### 3.4. Dòng sự kiện chính

| Thời điểm phát sinh | Địa điểm | Sự kiện | Bằng chứng và giới hạn |
|---|---|---|---|
| 07:40 | A | Chốt B01 lần 1 | 5 kiện được quét vào bao; bảng kê v1; niêm phong NP-A01 |
| 07:45 | A | Chốt B02 lần 1 | 4 kiện; bảng kê v1; niêm phong NP-A02 |
| 08:00 | A | Bàn giao chuyến AB-01 | Bàn giao đúng hai mã bao B01, B02; không kiểm đếm lại từng kiện tại cửa xe |
| 09:30 | B | Nhận chuyến AB-01 | Đúng hai mã bao; niêm phong NP-A01 và NP-A02 khớp, không ghi nhận bất thường |
| 09:38 | B | Mở B01 tại bàn phân loại | Hai nhân viên đối chiếu đủ 5 kiện K01–K05; hình ảnh hỗ trợ việc kiểm đếm |
| 09:46 | B | Quét đóng B01 lần 2 | Chỉ có K01, K02, K03 được quét vật lý vào lần đóng này |
| 09:50 | B | Chốt BK-B01-v2 và đóng lại B01 | Danh sách vẫn gồm 5 kiện do kế thừa; dùng NP-B01; chưa có hình ảnh đủ rõ để kết luận toàn bộ thành phần khi đóng |
| 10:00 | B | Xuất chuyến BC-01 | Đúng B01, B02; người nhận chuyến ký nhận hai bao và các mã niêm phong tương ứng |
| 11:20 | C | Nhận chuyến BC-01 | Đúng hai mã bao; NP-B01 và NP-A02 khớp; không thấy hư hỏng bên ngoài |
| 11:26 | C | Mở B01 có kiểm soát | Chỉ có K01, K02, K03; biên bản và hình ảnh liên tục xác nhận ba kiện |
| 11:30 | C | Mở B02 có kiểm soát | Có đủ K06, K07, K08, K09 |
| 11:40 | Hệ thống | Nhận bổ sung log từ thiết bị tại B | Có log quét K04, K05 phát sinh lúc mở B01 ở 09:38; không phải quét đóng bao ở 09:46 |

Tại thời điểm khóa hồ sơ thực hành là **12:00**, chưa tìm được `K04`, `K05`. Chưa có bằng chứng chứng minh vị trí của hai kiện sau khi mở bao tại B. Không được tự bổ sung một kết quả tìm thấy vào dữ kiện đề bài.

### 3.5. Chi tiết log cần diễn giải đúng

Dưới đây là phần log rút gọn. Mỗi mã sự kiện là một nghiệp vụ gốc; thời điểm hệ thống nhận bản tin không nhất thiết trùng thời điểm thao tác ngoài hiện trường.

| Mã sự kiện | Mã kiện | Loại thao tác | Nơi phát sinh | Thời điểm phát sinh | Thời điểm nhận hệ thống | Ghi chú |
|---|---|---|---|---|---|---|
| E404 | K04 | Quét lấy kiện ra khi mở bao | B | 09:38:14 | 11:40:00 | Thiết bị mất kết nối rồi đồng bộ |
| E405 | K05 | Quét lấy kiện ra khi mở bao | B | 09:38:19 | 11:40:02 | Thiết bị mất kết nối rồi đồng bộ |
| E461 | K01 | Quét đưa kiện vào bao | B | 09:46:01 | 09:46:02 | Gắn với B01 lần đóng 2 |
| E462 | K02 | Quét đưa kiện vào bao | B | 09:46:08 | 09:46:09 | Gắn với B01 lần đóng 2 |
| E463 | K03 | Quét đưa kiện vào bao | B | 09:46:14 | 09:46:15 | Gắn với B01 lần đóng 2 |
| E404 | K04 | Quét lấy kiện ra khi mở bao | B | 09:38:14 | 11:41:00 | Gửi lại cùng sự kiện E404, không phải lần hiện diện mới |
| C263 | K03 | Quét nhận khi mở bao | C | 11:26:12 | 11:26:13 | Một trong ba kiện thực nhận ở B01 |
| C264 | K03 | Quét nhận khi mở bao | C | 11:26:15 | 11:26:16 | Quét lặp mã K03 trong cùng lần kiểm đếm |

Log K01, K02 tại C và K06–K09 ở B02 có đủ nhưng không liệt kê chi tiết. Tổng tại C có 8 lượt quét nhận, trong đó K03 được quét hai lần, nên chỉ có 7 mã kiện duy nhất.

Hai bản ghi nhận `E404` là một sự kiện gốc được truyền hai lần. `C263` và `C264` là hai sự kiện quét khác nhau nhưng cùng một kiện, cùng lần kiểm đếm. Cả hai loại trùng đều không được làm tăng số kiện thực nhận.

### 3.6. Yêu cầu đầu ra của sản phẩm mẫu

Dùng hồ sơ đã có lúc 12:00 để lập năm đầu ra dưới đây. Có thể tự thử trước khi mở bộ sản phẩm đối chiếu; các bài thực hành độc lập nằm sau phần lỗi thường gặp.

#### Yêu cầu SM1: Chốt chênh lệch theo đúng cấp

Lập bảng cho B01, B02 và toàn chuyến, gồm:

- Tập mã bao dự kiến và thực nhận.
- Số kiện dự kiến, số mã kiện thực nhận duy nhất.
- Tập kiện thiếu, tập kiện thừa nếu có.
- Kết luận nào đã xác minh, kết luận nào chưa đủ cơ sở.

Không dùng “8 lượt quét” thay cho “8 kiện”. Không dùng việc đủ hai bao để đóng chênh lệch ở cấp kiện.

#### Yêu cầu SM2: Vẽ lại chuỗi bằng chứng của K04 và K05

Với từng kiện, chỉ ra:

1. Bằng chứng hiện diện cuối cùng đủ tin cậy.
2. Bằng chứng vắng mặt đầu tiên đủ tin cậy.
3. Khoảng tra soát tối thiểu còn phải làm rõ.
4. Công đoạn nên kiểm tra trước và lý do.
5. Bằng chứng nào sẽ khiến bạn đổi thứ tự ưu tiên tra soát.

Giải thích tại sao chữ ký nhận chuyến ở 10:00 không tự xác nhận đủ hai kiện này bên trong B01.

#### Yêu cầu SM3: Xử lý log đến muộn và log trùng

Trả lời ngắn:

- Khi E404 tới lúc 11:40, có được đổi trạng thái K04 từ “chưa nhận tại C” sang “đã nhận tại C” không?
- Bản tin gửi lại E404 lúc 11:41 có làm xuất hiện một lần di chuyển mới không?
- Hai lượt C263, C264 được tính như thế nào khi so thành phần bao?
- Nếu màn hình trước 11:40 từng hiển thị A là nơi hiện diện cuối, cần thay đổi nhận định tra soát ra sao sau khi log B được xác thực?

#### Yêu cầu SM4: Soạn yêu cầu tra soát có thể hành động

Viết một yêu cầu ngắn gửi bộ phận xử lý tại B, chứa đúng phạm vi, mã đối tượng, mốc thời gian, bằng chứng đã có và bằng chứng cần tìm. Không dùng ngôn ngữ kết tội. Chỉ rõ vì sao yêu cầu được ưu tiên tại B, đồng thời giữ mở phần nào của chuỗi bàn giao.

#### Yêu cầu SM5: Đề xuất quy tắc chặn lỗi và nghiệm thu

Viết ít nhất năm quy tắc hoặc kịch bản nghiệm thu, bao phủ:

- Nhận đủ bao nhưng thiếu thành phần.
- Đóng lại bao sau khi mở tại điểm trung chuyển.
- Quét trùng và bản tin truyền lại.
- Cập nhật sai thứ tự do mất kết nối.
- Ảnh hưởng tới vận đơn và tiền thu hộ.

Có thể trình bày kết quả bằng một bảng chênh lệch, một chuỗi thời gian cho hai kiện thiếu và một phiếu tra soát. Không cần thiết kế màn hình hay cơ sở dữ liệu để giải bài. Điều quan trọng là mọi nhận định về vị trí và trách nhiệm đều có bằng chứng đi kèm.

### 3.7. Đáp án sản phẩm mẫu

<details>
<summary>Xem bộ đầu ra và giải thích cho SM1–SM5</summary>

#### Đáp án SM1: Chênh lệch đúng

Tập bao dự kiến và thực nhận đều là `{B01, B02}`. Không có bao thiếu, bao thừa hay bao nhầm mã trong dữ kiện đã cho.

| Phạm vi | Kiện dự kiến | Kiện thực nhận duy nhất | Kiện thiếu | Kiện thừa |
|---|---:|---:|---|---|
| B01 | 5 | 3 | K04, K05 | Không |
| B02 | 4 | 4 | Không | Không |
| Toàn chuyến | 9 | 7 | K04, K05 | Không |

Có thể biểu diễn phép đối chiếu thành phần B01 như sau:

```text
Dự kiến theo BK-B01-v2 = {K01, K02, K03, K04, K05}
Thực nhận duy nhất      = {K01, K02, K03}
Thiếu                  = Dự kiến \ Thực nhận = {K04, K05}
Thừa                   = Thực nhận \ Dự kiến = {}
```

Nhận định đúng là: **C đã nhận đủ hai bao của chuyến BC-01 nhưng mới xác nhận 7/9 kiện. B01 có chênh lệch thành phần, đang tra soát K04 và K05.**

Không đổi con số dự kiến từ 9 thành 7 chỉ để làm chênh lệch về 0. Nếu sau này có một điều chỉnh hợp lệ về thành phần, điều chỉnh đó phải có căn cứ, người phê duyệt, thời điểm hiệu lực và lịch sử đối chiếu riêng.

#### Đáp án SM2: Khoanh vùng chặng cần tra soát

Chuỗi của cả K04 và K05 có cùng cấu trúc:

```text
A: đóng B01 đủ 5 kiện
      ↓
B 09:38: xác thực cả hai kiện hiện diện khi mở bao
      ↓
B 09:46–09:50: thiếu quét đưa lại hai kiện vào bao;
               danh sách 5 kiện chỉ được kế thừa
      ↓
B → C: có bàn giao bao, chưa có bằng chứng thành phần mới
      ↓
C 11:26: mở có kiểm soát, xác thực không có hai kiện
```

| Câu hỏi | Kết quả đối chiếu |
|---|---|
| Hiện diện cuối cùng đã xác thực ở đâu? | Tại B khi mở B01 lúc 09:38; E404 và E405 có thời điểm phát sinh cụ thể, được hồ sơ kiểm đếm hỗ trợ |
| Vắng mặt đầu tiên đã xác thực ở đâu? | Khi C mở B01 lúc 11:26 |
| Khoảng chưa giải thích được? | Từ sau kiểm đếm ở B lúc 09:38 đến lúc kiểm đếm mở bao tại C lúc 11:26 |
| Nơi ưu tiên tra soát? | Công đoạn xử lý và đóng lại B01 tại B, trước hết là bàn phân loại và việc đưa kiện vào lần đóng 2 |
| Vì sao ưu tiên? | Hai kiện đã tới B, nhưng lần đóng tiếp theo không có quét vật lý của chúng; bảng kê v2 không chứng minh chúng được đặt lại vào bao |

Kết quả nhận đủ năm kiện tại B là căn cứ để **không ưu tiên chặng vận chuyển A → B** cho vấn đề hai kiện đang thiếu. Không nên phát hành một yêu cầu chung “kho A kiểm tra vì danh sách xuất có K04, K05” mà bỏ qua bằng chứng hiện diện mới hơn tại B.

Bằng chứng hiện có khiến công đoạn tại B đáng kiểm tra trước, nhưng chưa đủ để tuyên bố hai kiện chắc chắn bị bỏ lại tại B. Khoảng tra soát đầy đủ vẫn bao gồm đóng bao tại B, bàn giao, vận chuyển B → C và quá trình nhận, mở bao tại C. Chưa có hình ảnh đủ rõ về toàn bộ thành phần lúc đóng B01 lần 2.

Cần phân biệt hai câu:

- **Đúng:** “Ưu tiên xác minh công đoạn đóng lại B01 tại B vì thiếu bằng chứng đưa K04, K05 vào lần đóng 2.”
- **Chưa đủ căn cứ:** “B làm mất K04, K05, nhà xe không liên quan.”

Niêm phong khớp và không có hư hỏng nhìn thấy làm giảm dấu hiệu bất thường trên chặng B → C theo hồ sơ hiện có. Chúng không tự chứng minh thành phần lúc đóng, cũng không thay thế việc kiểm chứng toàn bộ chuỗi bàn giao khi cần.

**Thứ tự tra soát gợi ý cho SM2**

1. **Xác thực lại mốc B 09:38:** đúng mã kiện, đúng bàn xử lý, không quét nhãn rời, hồ sơ đủ năm kiện không phải kết quả tự cộng từ danh sách dự kiến. Trong đề bài, bước xác thực này đã đạt.
2. **Kiểm tra công đoạn sau khi mở và trước khi đóng lại tại B:** bàn phân loại, khu chờ xử lý ngoại lệ, thùng hoặc vị trí lưu tạm liên quan. Mục đích là tìm đường đi tiếp của K04, K05, không tìm một người để quy lỗi trước.
3. **Đối chiếu đóng bao lần 2:** ai chốt v2, hệ thống đã cảnh báo thiếu quét hay chưa, có xử lý ngoại lệ được phê duyệt không, hình ảnh có cho thấy hai kiện được đưa vào bao khác hoặc đặt ở vị trí khác không.
4. **Đối chiếu bàn giao B → C:** đúng mã bao, đúng lần đóng, đúng niêm phong, các lần chuyển quyền giữ bao và bất thường nếu có.
5. **Kiểm chứng khâu mở ở C:** đúng bao, không bỏ sót kiện trong vật chứa hoặc khu vực dỡ, bảo toàn biên bản và hình ảnh. Đề bài đã xác thực thiếu tại C, nhưng vẫn cần liên kết bằng chứng này với phiếu tra soát.

Việc kiểm tra ưu tiên tại B không ngăn C bảo toàn ngay bằng chứng nhận hàng và niêm phong. Không trì hoãn lưu bằng chứng có thể mất trước chỉ vì một bộ phận khác đang được giao xử lý chính.

**Bằng chứng đổi hướng tra soát cho SM2**

| Bằng chứng bổ sung được xác thực | Tác động tới nhận định |
|---|---|
| Tìm thấy K04, K05 ở vị trí chờ xử lý tại B, mã kiện và vật lý đều khớp | Có căn cứ xác định hai kiện chưa đi cùng lần đóng B01 tới C; xử lý chuyển tiếp theo quy trình và giữ lịch sử sự cố |
| Hình ảnh rõ, liên tục chứng minh K04, K05 được đưa vào B01 trước khi niêm phong NP-B01 | Mốc hiện diện cuối tiến tới công đoạn đóng tại B; tăng ưu tiên kiểm tra chuỗi bàn giao và quá trình từ sau niêm phong tới mở tại C |
| Có biên bản hợp lệ về thay niêm phong trên đường | Phải nối thêm sự kiện mở, kiểm đếm, đóng lại; không tiếp tục coi đoạn đó là “không mở bao” |
| Log E404 thực ra quét tại công đoạn khác hoặc gắn sai kiện | Mốc hiện diện cuối phải được xét lại; chưa thể loại chặng A → B khỏi ưu tiên chỉ bằng bản tin đó |
| Có chứng từ chuyển K04 sang bao khác trước giờ xuất nhưng chưa đối soát | Kiểm tra tính hợp lệ và hiệu lực chuyển bao; đối chiếu bao mới, không tự đánh dấu đã nhận tại C |

Một ảnh tìm thấy mã nhãn hoặc một thao tác sửa danh sách chưa đủ để đóng sự cố. Bằng chứng mới phải trả lời được đúng câu hỏi nghiệp vụ: kiện nào, ở đâu, lúc nào, trong công đoạn nào và ai xác nhận.

#### Đáp án SM3: Diễn giải log trùng và log đến muộn

- E404 nhận lúc 11:40 là bằng chứng của hành động tại B lúc 09:38, không phải lần nhận mới ở C. K04 vẫn chưa được xác nhận nhận tại C.
- E404 được truyền lại lúc 11:41 không tạo thêm một lần di chuyển hay một kiện. Nhật ký có thể giữ dấu vết truyền lại, nhưng kết quả nghiệp vụ chỉ áp dụng sự kiện gốc một lần.
- C263 và C264 là hai lượt quét K03. Thành phần thực nhận B01 vẫn chỉ có ba mã duy nhất. Hệ thống nên báo quét lặp hoặc hiển thị lịch sử lặp, không tăng tổng thành bốn kiện.
- Log B đến sau làm thay đổi độ đầy đủ của hồ sơ quá khứ. Nếu hồ sơ tra soát trước đó tạm ưu tiên A → B vì chưa có log B, sau khi xác thực phải cập nhật sang ưu tiên xử lý tại B. Giữ lại lịch sử thay đổi và lý do, không xóa nhận định cũ như thể chưa từng tồn tại.

Không sắp trạng thái đơn giản theo thứ tự bản tin tới máy chủ. Cần hiểu cả thời điểm phát sinh, địa điểm, loại công đoạn và quan hệ với lần đóng bao. Nếu đồng hồ có sai lệch chưa được giải thích hoặc ngữ cảnh thao tác không khớp, đưa sự kiện vào diện cần xác minh thay vì tự ép vào chuỗi di chuyển.

#### Đáp án SM4: Mẫu yêu cầu tra soát

> **Đối tượng:** K04, K05, thuộc B01, lần đóng 2, BK-B01-v2, niêm phong NP-B01, chuyến BC-01 ngày N.
>
> **Chênh lệch:** C nhận đúng B01 và mở lúc 11:26, thực nhận K01–K03, thiếu K04 và K05 so với bảng kê năm kiện. Đã có biên bản và hình ảnh mở bao tại C.
>
> **Căn cứ ưu tiên tại B:** Hai kiện đã được xác thực có mặt khi mở B01 ở B lúc 09:38. Lần đóng lại chỉ có quét vào bao của K01–K03; hai mã còn lại trong v2 là dữ liệu kế thừa. Log E404, E405 đồng bộ muộn nhưng phát sinh trong công đoạn mở bao.
>
> **Đề nghị xác minh:** Kiểm tra bàn phân loại, vị trí chờ xử lý và bằng chứng thao tác liên quan từ sau kiểm đếm 09:38 đến đóng bao 09:50; đối chiếu người chốt bảng kê, chuyển vị trí hoặc chuyển bao nếu có. Phản hồi bằng mã kiện, vị trí và bằng chứng cụ thể, kể cả kết quả chưa tìm thấy trong phạm vi đã kiểm tra.
>
> **Phạm vi còn mở:** Chưa kết luận trách nhiệm. Tiếp tục bảo toàn bằng chứng bàn giao B → C và nhận, mở tại C cho đến khi đường đi hai kiện được làm rõ.

Trong triển khai thật, phiếu cần thêm mã vụ việc, bộ phận chủ trì, bộ phận phối hợp và hạn phản hồi theo thỏa thuận vận hành của doanh nghiệp. Bài không tự đặt một thời hạn bắt buộc chung cho mọi mạng lưới logistics.

#### Đáp án SM5: Bộ quy tắc nghiệp vụ và tiêu chí nghiệm thu

##### Trạng thái phải phản ánh đúng mức xác nhận

Tên trạng thái dưới đây là gợi ý diễn đạt, có thể ánh xạ vào hệ thống thực tế:

| Cấp đối tượng | Trạng thái sau kiểm đếm ở C | Lưu ý |
|---|---|---|
| Chuyến BC-01 | Đã nhận đủ bao, còn chênh lệch kiện | Không ghi một trạng thái chung làm mất thông tin thiếu kiện |
| B01 | Đã mở kiểm đếm, thiếu thành phần, đang tra soát | Giữ danh sách thiếu K04, K05 và bằng chứng |
| B02 | Đã kiểm đếm đủ thành phần | Không giữ toàn bộ bao này ở trạng thái thiếu theo B01 |
| K01, K02, K03, K06–K09 | Đã xác nhận nhận tại C | Được xử lý bước tiếp theo nếu đáp ứng các kiểm soát khác |
| K04, K05 | Chưa xác nhận nhận tại C, đang tra soát | Không tự ghi “đã nhận” do bao mẹ đã nhận |
| VD01 | Hai kiện đã được nhận tại C | Không đồng nghĩa đã giao cho người nhận cuối |
| VD03, VD04 | Chưa đủ bằng chứng nhận kiện tại C | Không chuyển thành hoàn tất giao hàng |

Có thể cho phép xử lý tiếp bảy kiện đã xác minh mà vẫn giữ mở chênh lệch hai kiện. Đây là **tiếp nhận một phần về thành phần**, không phải giao hàng một phần tới người nhận cuối. Nếu doanh nghiệp buộc giữ hàng theo lô hoặc theo điều kiện riêng, cần xác định quy tắc ấy trước khi tự động giải phóng.

##### Các quy tắc cần được đặc tả rõ

**Quy tắc 1: Bao đủ và kiện đủ là hai kết quả độc lập.** Xác nhận nhận đủ bao chỉ cập nhật cấp bao/chuyến tương ứng. Cấp kiện cần bằng chứng ở mức kiện hoặc cơ chế xác nhận thành phần đã được doanh nghiệp chấp nhận rõ ràng.

**Quy tắc 2: Mở bao kết thúc hiệu lực niêm phong cũ.** Đóng lại tạo một lần đóng mới, liên kết bảng kê và niêm phong mới. Không ghi đè lịch sử lần đóng 1 để người tra soát còn xác định được kiện đã đi qua điểm mở nào.

**Quy tắc 3: Danh sách kế thừa không thay thế quét đóng thực tế.** Nếu quy trình yêu cầu đủ quét, thiếu K04 và K05 phải chặn xác nhận “đóng đủ”. Nếu có ngoại lệ được phép xuất thiếu, ngoại lệ phải nêu rõ các kiện không đi cùng, phê duyệt và bảng kê hiệu lực tương ứng; không giữ bảng kê năm kiện rồi báo đủ.

**Quy tắc 4: Đếm theo mã kiện duy nhất trong đúng ngữ cảnh.** Quét lặp cùng kiện không tăng số kiện của lần nhận. Tuy nhiên, không được xóa mọi sự kiện trùng mã kiện trong cả ngày: cùng kiện có thể được mở bao tại B, đóng lại tại B rồi nhận tại C, đều là các thao tác hợp lệ khác nhau.

**Quy tắc 5: Bản tin truyền lại không áp dụng nghiệp vụ lần hai.** Cùng mã sự kiện gốc phải cho cùng kết quả đối soát, dù thiết bị gửi lại sau khi có kết nối. Nếu chưa có định danh sự kiện đáng tin cậy, BA cần thống nhất cách phân biệt truyền lại với thao tác mới và trường hợp chuyển sang xác minh thủ công.

**Quy tắc 6: Log đến muộn bổ sung lịch sử, không tự đảo trạng thái hiện tại.** Một quét mở bao ở B không thể xác nhận nhận tại C, không thể đóng phiếu thiếu tại C, và không thể đổi thành quét đóng bao chỉ vì bản tin tới sau sự kiện xuất.

**Quy tắc 7: Đóng tra soát khác với hoàn tất di chuyển.** Tìm thấy hàng tại B có thể xác định nguyên nhân, nhưng C vẫn chưa nhận hai kiện. Phiếu chỉ được đóng theo điều kiện xử lý đã thống nhất; yêu cầu vận chuyển tiếp hoặc bàn giao bổ sung vẫn phải được theo dõi riêng đến khi có kết quả.

**Quy tắc 8: Không chuyển sự cố hàng hóa thành giao dịch thu hộ.** K04 có yêu cầu COD 420.000 đồng khi giao cuối, nhưng trong bài chưa có lần giao, chưa có bằng chứng giao hàng và chưa có khoản thu. Thiếu K04 ở C không tạo khoản “đã thu”, “thiếu tiền thu hộ” hoặc khoản bù trừ tiền mặt. Bảng kê COD nếu được dùng ở bước sau phải dựa vào giao dịch thu và bàn giao tiền thực tế, không dựa riêng vào trạng thái bao.

Chữ ký nhận hai bao tại cửa xe là bằng chứng bàn giao bao trong phạm vi được ký. Nó không phải bằng chứng giao hàng cho người nhận cuối, cũng không chứng minh người nhận cuối đã trả COD. Không dùng một ảnh chữ ký chung cho nhiều mục đích vượt quá nội dung bàn giao.

##### Thông tin tối thiểu cần giữ trong hồ sơ

Không nhất thiết mọi hệ thống có cùng tên trường, nhưng hồ sơ phải giúp tái dựng được:

- Mã vụ việc; mã kiện thiếu; vận đơn liên quan; mã bao; lần đóng; phiên bản bảng kê.
- Chuyến, chặng, điểm vận hành và mốc chuyển quyền giữ hàng.
- Mã niêm phong trước và sau khi mở; lý do mở; người xác nhận theo vai trò.
- Mã sự kiện gốc, loại thao tác, thiết bị, thời điểm phát sinh, thời điểm nhận hệ thống và dấu hiệu đồng bộ muộn.
- Tập dự kiến, tập thực nhận duy nhất, tập thiếu/thừa tại thời điểm kiểm đếm.
- Bằng chứng hiện diện cuối, vắng mặt đầu, mức độ xác thực và tài liệu tham chiếu.
- Phạm vi tra soát, nơi chủ trì, kết quả kiểm tra, quyết định tiếp theo và lịch sử điều chỉnh.

Chỉ truy cập và lưu bằng chứng phù hợp với công việc tra soát, quyền của vai trò và chính sách lưu giữ. Không cần đưa thông tin cá nhân của người nhận cuối vào một phiếu kiểm tra thành phần bao nếu mã kiện và mã vận đơn đã đủ cho người xử lý.

##### Bộ tiêu chí nghiệm thu gợi ý

Các kịch bản sau kiểm tra hành vi nghiệp vụ, không chỉ kiểm tra màn hình có một nhãn trạng thái.

| Mã | Điều kiện và thao tác | Kết quả cần nghiệm thu |
|---|---|---|
| NT01 | Chuyến dự kiến B01, B02; nhận đúng hai mã bao nhưng chưa mở | Hiển thị nhận đủ bao; chưa tự xác nhận đủ chín kiện hoặc hoàn tất giao hàng |
| NT02 | Mở B01 theo bảng kê v2, chỉ quét K01–K03 | Tạo chênh lệch thiếu K04, K05; số kiện thực nhận B01 là 3/5; giữ bằng chứng phiên bản v2 |
| NT03 | Quét nhận K03 thêm lần nữa trong cùng lần kiểm đếm | Số kiện thực nhận không tăng; có thể xem cảnh báo hoặc lịch sử quét lặp |
| NT04 | Gửi lại đúng sự kiện E404 sau khi đã xử lý | Không tạo thêm di chuyển, không tăng số kiện, không mở hoặc đóng lại phiếu do lặp bản tin |
| NT05 | E404 và E405 phát sinh 09:38 tại B nhưng nhận sau kiểm đếm C | Bổ sung lịch sử tại B; cập nhật mốc hiện diện cuối đã xác thực; K04, K05 vẫn chưa nhận tại C |
| NT06 | Mở B01 tại B rồi chuẩn bị đóng lại | Phải có lần đóng mới; niêm phong cũ không còn là niêm phong của chuyến BC-01; lịch sử lần đóng 1 vẫn đọc được |
| NT07 | Lần đóng 2 có danh sách năm kiện nhưng mới có ba xác nhận vật lý | Không cho xác nhận “đóng đủ” theo quy trình chuẩn; yêu cầu hoàn tất quét hoặc xử lý ngoại lệ hợp lệ |
| NT08 | Có yêu cầu sửa bảng kê sau khi C phát hiện thiếu | Không xóa chênh lệch lịch sử; thay đổi phải có căn cứ, người duyệt và khả năng đối chiếu trước/sau |
| NT09 | B02 đủ bốn kiện, B01 thiếu hai kiện | Ghi đủ riêng B02; toàn chuyến vẫn còn chênh lệch; không gộp cả chuyến thành đã nhận đủ kiện |
| NT10 | K04 thuộc vận đơn COD nhưng chưa có lần giao hoặc thu tiền | Không phát sinh bút toán thu, bàn giao hoặc thiếu tiền COD chỉ từ kết quả kiểm đếm bao |
| NT11 | Tìm thấy K04 tại B nhưng chưa chuyển tới C | Có thể cập nhật kết quả tra soát K04, vẫn không ghi đã nhận tại C; K05 tiếp tục mở; theo dõi hành động chuyển tiếp |
| NT12 | Bổ sung bằng chứng vật lý đáng tin cậy của cả hai kiện lúc đóng B01 lần 2 | Cho cập nhật mốc hiện diện cuối và ưu tiên tra soát, kèm lý do; không tự quy trách nhiệm nhà xe |

Để kiểm thử NT05, nên chạy cả hai thứ tự nhận bản tin: log B tới trước và log B tới sau log kiểm đếm C. Khi đủ cùng một tập bằng chứng đã xác thực, kết quả cuối phải nhất quán: nhận đủ hai bao, thực nhận bảy kiện, thiếu K04 và K05, ưu tiên kiểm tra công đoạn đóng lại tại B theo hồ sơ hiện tại.

Nếu một bản tin đến muộn mâu thuẫn với bằng chứng vật lý đã xác thực, không nghiệm thu bằng cách chọn bản tin mới nhận nhất. Kết quả đúng là giữ dấu vết mâu thuẫn và chuyển người có thẩm quyền xác minh, tránh âm thầm sửa lịch sử vận hành.

##### Ba quyết định thiết kế cần bảo vệ

| Quyết định | Lý do chọn trong hồ sơ này | Kiểm chứng thiết kế |
|---|---|---|
| Tách xác nhận bao khỏi xác nhận kiện | Tránh chữ ký nhận hai bao làm mất chênh lệch K04, K05 | NT01 và NT02 phải cho hai kết quả đồng thời: đủ bao, thiếu kiện |
| Giữ lần đóng và bảng kê theo phiên bản | V2 kế thừa danh sách nhưng không có chất lượng bằng chứng như v1; ghi đè sẽ làm sai nơi cần tra soát | NT06 và NT08 phải còn truy lại được v1 và lý do chuyển sang v2 |
| Tái dựng theo sự kiện đã xác thực, không theo bản tin tới cuối | Log mở bao đồng bộ muộn không phải xác nhận nhận hàng mới; truyền lại không phải thao tác mới | NT04 và NT05 phải giữ kết quả thiếu hai kiện bất kể thứ tự đồng bộ |

Ngoại lệ NT11 và NT12 cho thấy hồ sơ vẫn thay đổi được khi có chứng cứ mới: có thể tìm thấy một kiện hoặc tiến mốc hiện diện cuối, nhưng không tự xác nhận kiện đã tới C và không tự kết luận trách nhiệm. Nhờ đó sản phẩm mẫu đi trọn từ dữ liệu đầu vào đến quyết định vận hành có thể kiểm thử, kể cả trường hợp biên.

</details>

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| “Đủ hai bao là kho nhận đủ hàng” | Trộn cấp bao với cấp kiện, làm đóng chênh lệch khi K04, K05 vẫn chưa tới C | Đối chiếu thành phần từng lần đóng bao |
| “Bảng kê có K04 nên chắc chắn đã đưa K04 lên xe” | Bảng kê v2 được kế thừa, không có quét đóng K04; nhầm dữ liệu dự kiến thành bằng chứng sẽ khoanh vùng sai | Tìm bằng chứng hiện diện trong công đoạn đóng hoặc bàn giao tương ứng |
| “Niêm phong nguyên nên chỉ kho gửi đầu tuyến phải giải trình” | Bỏ qua lần mở và đóng lại ở B, khiến tra soát lùi về A dù hai kiện đã được xác thực tại B | Theo dõi niêm phong và bảng kê theo từng lần đóng |
| “Log mới nhất tới lúc 11:40 nghĩa là K04 vừa xuất hiện sau khi C nhận” | Nhầm thời điểm truyền tin với thời điểm thao tác, khiến vị trí hiện tại bị cập nhật sai | Đọc cả thời điểm phát sinh, địa điểm và loại công đoạn |
| “Có 8 lượt quét, chỉ thiếu một kiện” | K03 bị quét lặp; cộng lượt quét sẽ che mất một trong hai kiện thiếu | Tính tập mã kiện duy nhất, vẫn giữ lịch sử lượt quét |
| “C đã ký đủ, không được lập thiếu sau mở bao” | Chữ ký nhận bao có phạm vi khác kiểm đếm thành phần; suy rộng chữ ký sẽ chặn ghi nhận sự cố thực tế | Nêu rõ cấp xác nhận trong mỗi lần bàn giao |
| “Tìm thấy ở B là tự đóng toàn bộ vụ việc” | Đóng vụ việc theo một kết quả tìm thấy làm bỏ quên K05 hoặc việc chuyển tiếp tới C | Theo dõi kết quả từng kiện và hành động khắc phục còn mở |
| “Kiện COD bị thiếu nghĩa là thiếu tiền 420.000 đồng” | Chưa có thu hộ và bàn giao tiền; suy diễn sẽ tạo chênh lệch tiền giả hoặc bù trừ không có giao dịch gốc | Tách chênh lệch hàng khỏi chênh lệch giao dịch tiền |

## Bài thực hành

Bốn bài dưới đây là **bốn hồ sơ giả định độc lập**, không cộng dồn với nhau hoặc với B01 trong sản phẩm mẫu. Các mốc trong từng bài cùng ngày và cùng múi giờ; bằng chứng được ghi là xác thực đã được kiểm chứng. Chỉ dùng hàng thông thường và hồ sơ mà vai trò tra soát được phép truy cập.

### Bài 1. Đối chiếu đúng cấp và loại trùng

**Đầu vào:** Chuyến T-01 dự kiến và thực nhận đều có hai bao T01, T02. Bảng kê hiệu lực T01 gồm P01, P02, P03; T02 gồm P04, P05. Khi mở kiểm đếm, T01 có các lượt quét P01, P02, P02; T02 có P04, P05. Kiểm đếm vật lý xác thực đúng các mã duy nhất này; không có kiện thừa.

**Yêu cầu đầu ra:** Lập ba dòng đối chiếu T01, T02, toàn chuyến với số dự kiến, thực nhận duy nhất và tập thiếu. Viết một câu kết luận cấp bao và cấp kiện, kèm số lượt quét để giải thích tại sao không dùng lượt quét làm số kiện.

### Bài 2. Khôi phục chuỗi khi mất kết nối

**Đầu vào:** Bao R01 dự kiến chứa Q01, Q02, được mở tại M lúc 08:10; cả hai kiện hiện diện đã xác thực. Lần đóng tiếp theo lúc 08:25 chỉ có quét đưa Q02 vào bao nhưng vẫn kế thừa danh sách hai kiện. Tại N lúc 10:00, mở đúng R01 và xác thực chỉ có Q02. Sự kiện X1 quét Q01 khi mở ở M phát sinh 08:10, tới hệ thống 10:20 và được gửi lại cùng mã X1 lúc 10:21. Chưa có bằng chứng khác sau mốc mở tại M.

**Yêu cầu đầu ra:** Viết bảng thời gian có cả thời điểm phát sinh và nhận hệ thống cho X1; xác định số sự kiện nghiệp vụ gốc X1, trạng thái Q01 tại N, hai mốc khoanh vùng và nơi ưu tiên kiểm tra. Nêu một điều chưa được kết luận từ hồ sơ này.

### Bài 3. Điều chỉnh hướng tra soát theo chứng cứ mới

**Đầu vào chung:** U01 hiện diện xác thực tại D lúc 07:15. Bao G01 đóng tại D lúc 07:30 theo danh sách kế thừa U01, U02, nhưng chưa có xác nhận vật lý đưa U01 vào lần đóng. E mở G01 lúc 09:00 và xác thực chỉ có U02. Phạm vi ban đầu là sau 07:15 tại D đến 09:00 tại E, ưu tiên công đoạn đóng tại D.

Xét **riêng rẽ**, không ghép hai nhánh:

- **Nhánh A:** Bổ sung hình ảnh liên tục đã xác thực, chứng minh U01 được đặt vào G01 lúc 07:28 và bao sau đó được bàn giao đúng lần đóng.
- **Nhánh B:** Không có bằng chứng của nhánh A; lúc 09:20, kiểm tra có kiểm soát tìm thấy đúng U01 tại khu chờ xử lý của D, nhưng chưa chuyển tới E.

**Yêu cầu đầu ra:** Lập hai dòng A/B nêu: nhận định được cập nhật, ưu tiên xác minh tiếp theo và trạng thái nhận U01 tại E. Mỗi dòng phải chỉ ra ít nhất một kết luận vẫn chưa được phép đưa ra; giải thích vì sao không ghép dữ kiện hai nhánh.

### Bài 4. Thiết kế bộ quy tắc nghiệm thu và phiếu tra soát

**Đầu vào:** Trong một hồ sơ mới, vận đơn VD-Z có Z01, Z02 đi từ P tới Q trong bao H01. Cả hai hiện diện tại P lúc 10:05. H01 được mở hợp lệ rồi đóng lại lúc 10:20; bảng kê kế thừa hai mã nhưng chỉ có quét đưa Z01 vào bao. Q nhận đúng H01 và lúc 12:00 xác thực chỉ có Z01; Z01 được quét hai lần với hai mã sự kiện khác nhau trong cùng lần kiểm đếm. Log quét mở của Z02 tại P phát sinh 10:05, tới máy chủ 12:10 và truyền lại đúng mã sự kiện lúc 12:11. VD-Z có yêu cầu COD 300.000 đồng khi hoàn tất giao tới người nhận cuối; chưa có lần giao, bằng chứng giao hàng hoặc giao dịch thu tiền. Chưa tìm thấy Z02.

**Yêu cầu đầu ra:** Viết sáu tiêu chí Given–When–Then lần lượt cho: đủ bao nhưng thiếu kiện; chặn đóng đủ khi thiếu quét đóng; quét lặp; bản tin truyền lại; log tới sai thứ tự; trạng thái vận đơn và COD. Soạn phiếu tra soát bốn trường: đối tượng, chênh lệch, phạm vi/ưu tiên và bằng chứng cần tìm. Không đề xuất bù trừ tiền từ sự cố thiếu hàng.

<details>
<summary>Đáp án gợi ý bài thực hành 1–4</summary>

### Đáp án bài 1

| Phạm vi | Dự kiến | Thực nhận duy nhất | Kiện thiếu |
|---|---:|---:|---|
| T01 | 3 | 2 | P03 |
| T02 | 2 | 2 | Không |
| Toàn chuyến | 5 | 4 | P03 |

Đã nhận đủ hai mã bao nhưng chỉ xác nhận 4/5 kiện. Có năm lượt quét nhận, trong đó P02 lặp một lượt; chỉ bốn mã kiện duy nhất nên không được kết luận đủ năm kiện. Giữ chênh lệch P03 dù tổng lượt quét bằng tổng dự kiến.

### Đáp án bài 2

| Bản tin X1 | Phát sinh | Nhận hệ thống | Ý nghĩa |
|---|---|---|---|
| Lần đầu tới máy chủ | 08:10 tại M | 10:20 | Bổ sung bằng chứng hiện diện quá khứ của Q01 khi mở bao |
| Truyền lại | Vẫn là 08:10 tại M | 10:21 | Cùng sự kiện gốc, không tạo di chuyển mới |

Chỉ có **một sự kiện nghiệp vụ gốc X1**; hai lần truyền có thể được lưu để đối soát. Q01 vẫn chưa được xác nhận tại N vì không có bằng chứng nhận ở N. Mốc hiện diện cuối là M 08:10, mốc vắng mặt đầu là N 10:00; ưu tiên kiểm tra xử lý và đóng lại tại M do thiếu xác nhận đưa Q01 vào lần đóng 08:25. Chưa được kết luận M làm mất kiện hoặc loại bỏ mọi công đoạn sau M khỏi phạm vi, vì danh sách kế thừa không xác định vị trí cuối của kiện.

### Đáp án bài 3

| Nhánh | Cập nhật và hướng xác minh | Trạng thái tại E và giới hạn kết luận |
|---|---|---|
| A | Mốc hiện diện cuối tiến tới 07:28 khi đưa vào G01 ở D; ưu tiên kiểm tra chuỗi bàn giao sau mốc này tới kiểm đếm E 09:00 | U01 vẫn chưa nhận tại E. Chưa thể quy trách nhiệm bên vận chuyển chỉ từ ảnh đóng bao; cần xác minh các mốc giữ hàng và mở kiểm đếm liên quan |
| B | Đã tìm thấy U01 ở D lúc 09:20; cập nhật kết quả tìm kiếm và theo dõi bàn giao chuyển tiếp hợp lệ | Chưa nhận tại E. Không đóng toàn bộ việc khắc phục chỉ vì tìm thấy ở D; còn hành động chuyển tiếp và xác nhận nhận tại E |

Hai nhánh là hai bộ chứng cứ thay thế để tập đổi nhận định, không phải hai phát hiện xảy ra đồng thời. Ghép chúng sẽ tạo một đường đi mới không có trong đề và có thể dẫn tới kết luận trách nhiệm sai. Ở nhánh B, kết quả tìm thấy sau 09:00 không phải bằng chứng U01 hiện diện ở mọi thời điểm trước đó.

### Đáp án bài 4

| Mã | Given – Điều kiện | When – Thao tác | Then – Kết quả cần đạt |
|---|---|---|---|
| BT4-01 | H01 đã nhận đúng mã, bảng kê hai kiện | Q mở và xác thực chỉ Z01 | Hiển thị đủ bao, thực nhận 1/2 kiện, thiếu Z02; không đóng chênh lệch |
| BT4-02 | Bảng kê đóng lại H01 có Z01, Z02, chỉ Z01 được quét đưa vào | Người xử lý yêu cầu chốt đóng đủ | Chặn xác nhận đóng đủ; yêu cầu đủ xác nhận hoặc ngoại lệ hợp lệ có thành phần hiệu lực và phê duyệt, giữ lịch sử bảng kê cũ |
| BT4-03 | Z01 đã nhận trong lần kiểm đếm Q 12:00 | Quét lại Z01 với mã sự kiện mới | Giữ một mã kiện thực nhận; ghi nhận/cảnh báo quét lặp trong đúng ngữ cảnh |
| BT4-04 | Sự kiện mở Z02 ở P đã xử lý lúc nhận bản tin 12:10 | Thiết bị truyền lại cùng mã lúc 12:11 | Không áp dụng nghiệp vụ lần hai; không đổi số kiện hoặc tạo di chuyển mới |
| BT4-05 | Q đã xác thực thiếu Z02 lúc 12:00 | Log P phát sinh 10:05 tới lúc 12:10 | Bổ sung lịch sử P 10:05; Z02 vẫn chưa nhận tại Q. Hai thứ tự đồng bộ phải cho kết quả cuối nhất quán |
| BT4-06 | VD-Z có hai kiện, thiếu Z02 tại Q; chưa có lần giao hay thu tiền | Tổng hợp kết quả nhận kho | VD-Z chưa đủ kiện tại Q, chưa hoàn tất giao; không sinh khoản đã thu hoặc thiếu tiền COD 300.000 đồng |

Phiếu tra soát mẫu:

1. **Đối tượng:** Z02 thuộc VD-Z, bao H01, lần đóng lại lúc 10:20 tại P; liên kết bảng kê và chuyến đúng hồ sơ gốc.
2. **Chênh lệch:** Q nhận đúng H01, kiểm đếm 12:00 chỉ có Z01, thiếu Z02; hai lượt quét Z01 chỉ là một kiện.
3. **Phạm vi/ưu tiên:** Từ hiện diện xác thực P 10:05 đến vắng mặt tại Q 12:00. Ưu tiên xử lý và đóng lại H01 tại P vì thiếu xác nhận đưa Z02 vào; chưa kết luận trách nhiệm, vẫn giữ mở chuỗi bàn giao tới Q.
4. **Bằng chứng cần tìm:** Hồ sơ xử lý sau khi mở, vị trí chờ tại P, chứng từ chuyển vị trí/chuyển bao được phép nếu có, xác nhận lần đóng và bằng chứng bàn giao/mở tại Q. Không tự gán mã bảng kê hoặc mã chuyến chưa được cung cấp; lấy từ hồ sơ có thẩm quyền.

Các tiêu chí tách ba vấn đề khác nhau: xác nhận hàng vật lý, tính duy nhất của thao tác và nghĩa vụ thu tiền. Nhận thiếu ở kho chưa tạo ra giao dịch COD, nên không có căn cứ lập thiếu tiền hay tự bù trừ tiền mặt.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao tập mã bao khớp vẫn chưa đủ để xác nhận thành phần kiện khớp?
2. Một dòng gán kiện vào bảng kê khác gì một quét vật lý đã được xác thực?
3. Vì sao phải giữ cả thời điểm phát sinh lẫn thời điểm hệ thống nhận sự kiện?
4. Khác biệt giữa truyền lại cùng sự kiện và quét lặp một kiện trong cùng lần kiểm đếm là gì?
5. Vì sao ưu tiên một điểm tra soát không phải kết luận điểm đó chịu trách nhiệm mất hàng?
6. Nhận một phần kiện tại kho khác giao hàng một phần và xác nhận thu hộ như thế nào?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. **Khớp bao chỉ xác nhận đơn vị gom:** Bao có thể đã được mở và đóng lại, hoặc chứa thành phần không đúng bảng kê. Cần kiểm chứng thành phần theo lần đóng hiệu lực, không suy từ số bao sang số kiện.
2. **Gán bảng kê là dữ liệu dự kiến hoặc quan hệ khai báo:** Quét vật lý chỉ có giá trị hiện diện khi đúng kiện, địa điểm và công đoạn, đã loại khả năng quét nhãn rời hoặc sai ngữ cảnh. Vì vậy hai loại dữ liệu không có cùng sức chứng minh.
3. **Hai thời điểm trả lời hai câu hỏi khác nhau:** Phát sinh cho biết thao tác xảy ra lúc nào; nhận hệ thống cho biết dữ liệu sẵn có từ lúc nào. Giữ cả hai mới giải thích được mất kết nối, cập nhật nhận định quá khứ và thứ tự đồng bộ lệch với vận hành.
4. **Truyền lại giữ cùng định danh sự kiện gốc; quét lặp có thể tạo sự kiện mới:** Loại thứ nhất không áp dụng nghiệp vụ hai lần, loại thứ hai không tăng số kiện duy nhất của cùng lần kiểm đếm. Vẫn giữ lịch sử để giải thích thao tác; không xóa toàn bộ mọi quét cùng mã kiện ở các công đoạn khác.
5. **Ưu tiên dựa trên khoảng trống và độ mạnh bằng chứng, không phải phán quyết:** Thiếu quét đóng là lý do kiểm tra trước, chưa chứng minh kiện chắc chắn bị bỏ lại. Chứng cứ mới có thể thay đổi mốc hiện diện và thứ tự tra soát, còn trách nhiệm cần quy trình xác minh riêng.
6. **Khác đối tượng và đích xác nhận:** Nhận kho xác nhận kiện tại điểm vận hành; giao một phần thuộc một lần giao tới người nhận cuối và điều kiện doanh nghiệp cho phép. Thu hộ cần bằng chứng thu, bàn giao và đối soát tiền thực tế; chữ ký nhận bao không thay thế bằng chứng giao hàng hoặc bảng kê COD.

</details>

## Checklist nghiệm thu

- [ ] Đối chiếu tập mã bao dự kiến và thực nhận; phát hiện được tình huống bằng tổng số nhưng nhầm mã bao.
- [ ] Liên kết mỗi chênh lệch kiện với đúng mã bao, lần đóng, phiên bản bảng kê và niêm phong tương ứng.
- [ ] Tính số kiện từ tập mã duy nhất trong đúng lần kiểm đếm, đồng thời giữ dấu vết lượt quét lặp.
- [ ] Phân biệt được danh sách kế thừa với bằng chứng đưa kiện vào lần đóng mới; chặn xác nhận đóng đủ khi chưa đạt điều kiện.
- [ ] Ghi được mốc hiện diện cuối và vắng mặt đầu đã xác thực cho từng kiện thiếu; không tự suy ra vị trí trong khoảng trống.
- [ ] Áp dụng cùng mã sự kiện gốc một lần khi truyền lại và không xóa thao tác hợp lệ ở công đoạn khác chỉ vì cùng mã kiện.
- [ ] Chạy hai thứ tự đồng bộ log mở tại B và kiểm đếm tại C; kết quả cuối cùng vẫn đủ hai bao, nhận bảy kiện, thiếu K04 và K05.
- [ ] Phiếu tra soát nêu rõ đối tượng, chênh lệch, căn cứ ưu tiên và phạm vi còn mở, không ghi suy đoán trách nhiệm như kết luận.
- [ ] Thử nhánh tìm thấy một kiện và nhánh có bằng chứng đóng bao mới; chỉ cập nhật kiện liên quan và giữ hành động chuyển tiếp chưa xong.
- [ ] Giữ riêng trạng thái vận đơn, kiện và lần giao; không dùng nhận kho để xác nhận giao cuối hoặc tạo giao dịch COD.
- [ ] Sửa bảng kê có căn cứ, người phê duyệt và lịch sử trước/sau; không giảm số dự kiến chỉ để xóa chênh lệch.
- [ ] Bằng chứng được truy cập theo vai trò, liên kết đúng hồ sơ và lưu theo chính sách; không thu thập thông tin người nhận cuối không cần cho tra soát bao.

## Ghi nhớ

Điểm chốt của bài: **tra soát theo khoảng trống bằng chứng của từng kiện, không theo cảm giác về điểm nào “có vẻ chịu trách nhiệm”.** Với hồ sơ đã cho, kết luận vận hành là nhận đủ bao nhưng thiếu hai kiện; ưu tiên kiểm tra xử lý và đóng lại B01 tại B, đồng thời chưa đóng phạm vi từ mốc hiện diện ở B đến mốc vắng mặt ở C. Mọi cập nhật tiếp theo phải làm rõ chuỗi đó, không chỉ làm cho số tổng trên màn hình trở nên bằng nhau.

## Tài liệu tham khảo

1. [GS1 Global Traceability Standard – giới thiệu chính thức về CTE và KDE](https://support.gs1.org/support/solutions/articles/43000734535-what-is-the-gs1-traceability-standard-). Tra cứu khung sự kiện truy vết và dữ liệu mô tả để xác định bằng chứng nhận, đóng, xuất và vận chuyển cần liên kết.
2. [GS1 EPCIS – giới thiệu chính thức về dữ liệu sự kiện truy vết](https://support.gs1.org/support/solutions/articles/43000755325-what-is-electronic-product-code-information-services-epcis-). Tra cứu cách mô tả đối tượng, thời điểm, địa điểm và ngữ cảnh nghiệp vụ khi đối chiếu log giữa các điểm vận hành.
3. [GS1 SSCC – định danh đơn vị logistics](https://support.gs1.org/support/solutions/articles/43000734330-what-is-an-sscc-and-how-is-it-allocated-and-structured-). Tra cứu vai trò mã định danh của một đơn vị gom hàng; dùng để phân biệt nhận diện đơn vị logistics với xác minh từng kiện thành phần.

Các nguồn trên là tài liệu tham chiếu ngành, không thay thế quy trình bàn giao và phê duyệt ngoại lệ của doanh nghiệp. Các mã B01, K04 trong bài là mã giả định, không khẳng định tuân thủ cấu trúc SSCC; quy tắc bắt buộc quét đủ khi đóng là giả định kiểm soát đã nêu của bài, không được gán thành yêu cầu phổ quát của GS1.

