# Thực hành tìm nguyên nhân kiện đi vòng qua cùng một hub hai lần

> **Trọng tâm bài học:** Dựng lại các lần ghé hub của từng kiện bằng nhật ký quét, bảng kê đã chốt và xác nhận bàn giao, thay vì đếm số lần tên hub xuất hiện trên màn hình. **Nguyên tắc cốt lõi:** Chỉ kết luận kiện đi vòng khi có bằng chứng di chuyển vật lý và đối chiếu với tuyến được phép tại thời điểm nghiệp vụ; bản tin trùng hoặc gửi muộn không tự tạo ra một chặng vận chuyển.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt việc một hub xuất hiện lại trên màn hình theo dõi với việc kiện hàng thực sự quay lại hub.
- Nối nhật ký quét mã với bảng kê đóng bao, phiên bản tuyến và chứng từ bàn giao để giải thích từng chặng.
- Tách nguyên nhân trực tiếp, điều kiện kích hoạt và lỗ hổng kiểm soát khiến kiện đi vòng.
- Đề xuất quy tắc vận hành và tiêu chí nghiệm thu ngăn tái diễn mà không xóa lịch sử thật hoặc chặn các lượt quay lại hợp lệ.

Đối tượng điều tra là **kiện hàng**, không phải trạng thái tổng hợp của đơn hàng. Một lần qua hub cũng không phải một lần giao cho người nhận.

Một kiện xuất hiện hai lần tại cùng một hub chưa đủ để kết luận đã bị chia chọn sai. Đó có thể là hai bản ghi của cùng một lần quét, sự kiện nhận hàng được gửi lên muộn, một tuyến quay lại có chủ đích, hoặc một vòng vận chuyển thật. Bài thực hành này yêu cầu dựng lại đường đi vật lý và đường đi thông tin trước khi xác định nguyên nhân nghiệp vụ.

Toàn bộ mã, mốc giờ, quy tắc và chứng từ dưới đây là **dữ liệu giả lập để học**. Các quy tắc chuyển tuyến chỉ áp dụng cho tình huống này, không phải quy định chung của mọi doanh nghiệp logistics.

## 1. Bối cảnh và quy tắc vận hành được cung cấp

### 1.1. Phạm vi hàng hóa và các đối tượng

Tình huống chỉ có hàng thông thường, luồng vận chuyển hợp lệ giữa các cơ sở:

| Đối tượng | Ý nghĩa trong bài |
|---|---|
| `DH-704` | Đơn hàng có hai kiện cùng đến vùng giao `Z7` |
| `K-704-1` | Kiện đang điều tra; khối lượng khai báo 2,40 kg |
| `K-704-2` | Kiện đối chứng cùng đơn; khối lượng khai báo 0,90 kg |
| `VD-704-1`, `VD-704-2` | Hai vận đơn lần lượt tham chiếu hai kiện trên; ánh xạ một vận đơn–một kiện là dữ kiện riêng của bài |
| `H-A` | Hub đầu mối tiếp nhận hai kiện |
| `H-B` | Hub trung chuyển từng phục vụ vùng `Z7` |
| `D-C` | Trạm giao phụ trách vùng `Z7` |
| `S-A1`, `S-A2` | Hai điểm ra quyết định chia chọn tại `H-A` |

Đến cuối bộ dữ liệu, cả hai kiện mới đến `D-C`, chưa phân công đi giao. Số lần giao cho người nhận của mỗi kiện vẫn bằng 0. Không có bằng chứng giao hàng cho người nhận, không có nghiệp vụ thu COD hoặc bảng kê nộp COD phát sinh trong tình huống này.

Địa chỉ chuẩn của cả hai kiện là `Z7`, được giữ nguyên từ lúc tạo vận đơn. Ảnh nhãn và hồ sơ địa chỉ đã được đối chiếu, không có thay đổi địa chỉ hoặc đổi nhãn trong khoảng điều tra. Không dùng trạng thái của `DH-704` để thay thế lịch sử từng kiện.

### 1.2. Đợt thay đổi tuyến

Tất cả thời điểm thuộc cùng ngày **18/06/N**, dùng giờ địa phương UTC+7. Đồng hồ của các nguồn đã được đối chiếu, sai lệch không quá 2 giây; không có bất định đồng hồ đủ lớn để thay đổi thứ tự các chặng trong bài.

| Phiên bản | Quy tắc từ `H-A` đối với `Z7` | Quy tắc từ `H-B` đối với `Z7` |
|---|---|---|
| `V31` | Chuyển qua `H-B`, sau đó đến `D-C` | Tiếp tục đến `D-C` theo tuyến cũ |
| `V32`, có hiệu lực 08:00 | Chuyển thẳng đến `D-C` | Với kiện đến sai luồng sau thời điểm chuyển đổi: lập ngoại lệ và chuyển điều chỉnh về `H-A` |

Quy định chuyển đổi đã được phê duyệt trước ca:

1. Bao chứa kiện `Z7` **niêm phong trước 08:00** theo `V31` được tiếp tục qua `H-B` đến `D-C`, với điều kiện `H-B` nhận trước 11:00. Đây là ngoại lệ chuyển tiếp có chủ đích.
2. Bao niêm phong **từ 08:00 trở đi** phải theo `V32`. Không được dùng `V31` chỉ vì thiết bị chia chọn chưa nhận bản mới.
3. Nếu điểm chia chọn chưa xác nhận áp dụng `V32`, phải giữ các kiện bị ảnh hưởng tại khu chờ hoặc chuyển sang điểm đã xác nhận bản mới theo quy trình được phép. Không tự cho tiếp tục theo tuyến cũ.
4. Khi nhận kiện `Z7` không đáp ứng ngoại lệ chuyển tiếp, `H-B` lập ngoại lệ `ZONE_NOT_SERVED` và chuyển điều chỉnh về `H-A` bằng bảng kê riêng. Đây là chuyển điều chỉnh giữa cơ sở, **không phải hoàn hàng về người gửi**.

Mốc 08:00 được xét theo **thời điểm niêm phong bao**, không theo giờ quét nhập hub, giờ đóng bản kê nháp hay giờ sự kiện được gửi lên hệ thống. Điểm biên đúng 08:00 thuộc quy tắc mới.

Hạn tiếp nhận nội bộ tại `D-C` của `K-704-1` là 11:00. Không có dữ liệu cam kết thời gian giao cuối cùng cho người nhận.

## 2. Hồ sơ điều tra

### 2.1. Nhật ký quét và quyết định của `K-704-1`

`occurred_at` là thời điểm nghiệp vụ xảy ra tại nguồn. `received_at` là lúc hệ thống trung tâm nhận bản tin. Cột phiên bản ghi bản quy tắc đã dùng để quyết định chia chọn, không tự suy ra phiên bản từ giờ hệ thống nhận tin.

Các dòng `ARRIVAL_ITEM` trong bảng là **quét trực tiếp mã kiện sau khi mở bao**, có nguồn thiết bị xác thực; không phải sự kiện nhận kiện được tự nhân từ một lần quét mã bao.

| Dòng | event_id | occurred_at | received_at | Nơi / sự kiện | Tham chiếu và kết quả |
|---|---|---|---|---|---|
| 1 | `Q01` | 08:03 | 08:03 | `H-A` / `ARRIVAL_ITEM` | Nhận trực tiếp `K-704-1` |
| 2 | `Q02` | 08:07 | 08:07 | `H-A` / `SORT_DECISION` | `S-A2`, `V31`, chọn làn đến `H-B` |
| 3 | `Q02` | 08:07 | 08:09 | `H-A` / `SORT_DECISION` | Gửi lại cùng sự kiện, nội dung giống dòng 2 |
| 4 | `Q03` | 08:12 | 08:12 | `H-A` / `BAG_LINK` | Gắn kiện vào bao `AB-81` |
| 5 | `Q04` | 08:20 | 08:20 | `H-A` / `DEPARTURE` | Xuất theo bảng kê `M-AB-81` |
| 6 | `Q05` | 09:05 | 09:05 | `H-B` / `ARRIVAL_ITEM` | Nhận từ bao `AB-81`, mã kiện khớp nhãn |
| 7 | `Q06` | 09:12 | 09:12 | `H-B` / `ROUTE_EXCEPTION` | `V32`, `ZONE_NOT_SERVED`, không đủ điều kiện chuyển tiếp |
| 8 | `Q07` | 09:30 | 09:30 | `H-B` / `DEPARTURE` | Chuyển điều chỉnh về `H-A`, bảng kê `M-BA-19` |
| 9 | `Q08` | 10:15 | 10:27 | `H-A` / `ARRIVAL_ITEM` | Nhận từ bao `BA-19`; thiết bị mất kết nối khi quét |
| 10 | `Q09` | 10:20 | 10:20 | `H-A` / `SORT_DECISION` | `S-A2`, `V32`, chọn chuyển thẳng `D-C` |
| 11 | `Q10` | 10:35 | 10:35 | `H-A` / `DEPARTURE` | Xuất theo bảng kê `M-AC-07` |
| 12 | `Q11` | 11:25 | 11:25 | `D-C` / `ARRIVAL_ITEM` | Nhận trực tiếp `K-704-1` |

Bản tin gửi lại ở dòng 3 có cùng `source_system`, `event_id` và nội dung nghiệp vụ với dòng 2. Nếu hai lần quét có mã sự kiện khác nhau, không được chỉ dựa vào việc chúng gần giờ nhau để xóa một lần.

### 2.2. Bảng kê đóng bao và bằng chứng bàn giao

Các bảng kê sau đã chốt danh sách kiện tại thời điểm niêm phong; cả ba đều có `K-704-1`. Khi nhận, bên nhận đối chiếu niêm phong, mở bao và quét kiện, không phát hiện thiếu hoặc thừa kiện này.

| Bảng kê / bao | Chặng | Niêm phong | Bàn giao đi | Nhận tại đích | Bằng chứng |
|---|---|---|---|---|---|
| `M-AB-81` / `AB-81` | `H-A → H-B` | 08:18 | 08:20 | 09:05 | Xác nhận giao và nhận; quét kiện `Q05` |
| `M-BA-19` / `BA-19` | `H-B → H-A` | 09:25 | 09:30 | 10:15 | Phiếu điều chỉnh gắn `Q06`; xác nhận giao và nhận; quét kiện `Q08` |
| `M-AC-07` / `AC-07` | `H-A → D-C` | 10:30 | 10:35 | 11:25 | Xác nhận giao và nhận; quét kiện `Q11` |

Bảng kê `M-AB-81` ghi điểm chia chọn `S-A2`, tuyến được chọn theo `V31`. Lúc chốt bao, hệ thống chỉ kiểm tra điểm đến trên bảng kê khớp làn đang chọn; không kiểm tra phiên bản này còn được phép dùng theo thời điểm niêm phong hay không.

Bằng chứng bàn giao bao và quét kiện bổ sung cho nhau: bàn giao bao chứng minh chặng vận chuyển của đơn vị chứa hàng, còn quét trực tiếp giúp xác nhận kiện cụ thể thực sự đến nơi. Không nên chỉ dùng danh sách bao nháp để khẳng định hành trình kiện.

### 2.3. Nhật ký áp dụng tuyến và thao tác vận hành

| Thời điểm | Dữ kiện đã xác minh |
|---|---|
| 07:55 | `S-A2` đang dùng `V31` |
| 08:00 | Trung tâm công bố `V32` có hiệu lực |
| 08:00:10 | `S-A1` xác nhận áp dụng `V32` |
| 08:00:12 | `S-A2` tải cấu hình thất bại; màn hình giám sát ghi “chưa xác nhận” |
| 08:07 | `S-A2` tiếp tục ra quyết định cho `K-704-1` bằng `V31`; không có thao tác đổi làn thủ công |
| 08:18 | Chốt `M-AB-81` thành công dù điểm chia chọn chưa xác nhận `V32` |
| 09:40 | `S-A2` tải và xác nhận áp dụng `V32` thành công |
| 10:20 | `S-A2` ra quyết định mới cho kiện quay lại, dùng `V32` |

Trong triển khai hiện tại, việc công bố bản mới không gắn với việc khóa luồng `Z7` trên điểm chưa xác nhận. Cảnh báo “chưa xác nhận” không tạo công việc bắt buộc cho trưởng ca và không ngăn đóng bao.

### 2.4. Kiện đối chứng

`K-704-2` đến `H-A` lúc 08:04, được `S-A1` chia chọn lúc 08:08 bằng `V32`, đi thẳng `D-C` lúc 08:30 và được nhận lúc 09:20. Cả hai kiện cùng vùng `Z7`, không thay đổi địa chỉ.

Dữ kiện này giúp kiểm tra giả thuyết toàn bộ cấu hình trung tâm sai hoặc mọi kiện cùng đơn đều đi vòng. Nó **không** tự chứng minh `K-704-1` chắc chắn sẽ có cùng giờ đến nếu được chia đúng.

## 3. Sản phẩm mẫu: hồ sơ điều tra đầu-cuối

Bộ dữ liệu ở mục 1–2 là đầu vào của một hồ sơ mẫu hoàn chỉnh. Sản phẩm bàn giao gồm bốn phần bên dưới; phần kết quả đã điền đầy đủ nằm ở mục 4–6, không chỉ là một ảnh chụp hành trình.

| Phần sản phẩm | Nội dung đầu ra bắt buộc | Nơi có kết quả mẫu |
|---|---|---|
| 1. Hành trình đã chuẩn hóa | Số bản tin và sự kiện duy nhất; đường đi vật lý; bằng chứng cho lần quay lại; giải thích bản tin muộn; thời lượng và giới hạn kết luận | Mục 4 |
| 2. Ma trận giả thuyết | Bảy giả thuyết cạnh tranh, đánh giá có căn cứ, không quy kết từ việc thiếu dữ liệu | Mục 5.1 |
| 3. Kết luận và bàn giao | Chuỗi nhân quả; nguyên nhân trực tiếp, điều kiện kích hoạt, kiểm soát thiếu; cơ sở giữ hàng từng chặng và giới hạn phân bổ chi phí | Mục 5.2–5.3 |
| 4. Xử lý và đặc tả sửa đổi | Cách xử lý kiện hiện tại, khoanh vùng luồng ảnh hưởng; bảy quy tắc nghiệp vụ và mười ca nghiệm thu | Mục 6 |

Ba lựa chọn thiết kế quan trọng của hồ sơ:

1. **Tách bằng chứng có mặt khỏi quyết định tuyến.** Quét trực tiếp và bàn giao trả lời kiện đã đi đâu; nhật ký áp dụng tuyến trả lời vì sao được chọn đi như vậy. Dùng riêng một nguồn sẽ bỏ sót nguyên nhân hoặc khẳng định quá mức về hàng vật lý.
2. **Đánh giá tuyến theo mốc niêm phong và ngoại lệ đã duyệt.** Mốc này quyết định bao được đi chuyển tiếp hay phải theo tuyến mới; thời điểm trung tâm nhận bản tin không thay thế được mốc nghiệp vụ.
3. **Giữ cả lịch sử thật và trạng thái vận hành hiện hành.** Nhận lại một sự kiện offline phải làm giàu lịch sử mà không phát lệnh kho cũ, không xóa lần ghé thật và không sinh lần giao hoặc COD.

Nhánh biên được giải quyết xuyên suốt sản phẩm: bao niêm phong trước 08:00 và được nhận tại `H-B` trước 11:00 được phép đi tiếp theo `V31`; bao niêm phong đúng 08:00 hoặc sau đó không thuộc ngoại lệ. Kiện `K-704-1` có bao niêm phong 08:18 nên phải theo `V32`, dù `H-B` nhận trước 11:00.

### Sơ đồ hành trình và điểm phân biệt hai lần ghé

```mermaid
flowchart LR
    A["H-A: lần nhận thứ nhất 08:03"] --> B["S-A2: V31 chọn H-B 08:07"]
    B --> C["H-A: xuất theo M-AB-81 08:20"]
    C --> D["H-B: quét nhận Q05 09:05"]
    D --> E["H-B: ngoại lệ và xuất M-BA-19 09:30"]
    E --> F["H-A: lần nhận thứ hai Q08 10:15"]
    F --> G["S-A2: V32 chọn D-C 10:20"]
    G --> H["H-A: xuất M-AC-07 10:35"]
    H --> I["D-C: nhận Q11 11:25"]
```

Hai nút nhận tại `H-A` biểu diễn hai lần ghé của cùng một kiện, không phải hai kiện và cũng không phải hai lần giao người nhận. Chặng có xác nhận đi–về nằm giữa chúng là yếu tố phân biệt với bản tin gửi lại.

## 4. Kết quả mẫu: hành trình và bằng chứng

### 4.1. Chuẩn hóa không có nghĩa là xóa lịch sử

Có **12 dòng bản tin, 11 sự kiện nghiệp vụ duy nhất**. Dòng 3 là lần truyền lại `Q02`, được nhận diện bằng khóa nguồn và mã sự kiện cùng nội dung. Chỉ một `SORT_DECISION` được tính vào diễn biến nghiệp vụ; vẫn giữ dấu vết nhận lại để điều tra việc truyền tin.

`Q08` không trùng `Q01`: khác mã sự kiện, khác lần đến, khác bao nhận, cách nhau một chặng đi và một chặng quay lại có chứng từ. Gộp hai sự kiện chỉ vì cùng `parcel_id` và cùng `hub_id` sẽ làm mất sự cố thật.

Trình tự vật lý đã được xác minh:

```text
08:03  Nhận K-704-1 tại H-A
08:07  S-A2 dùng V31, chọn H-B
08:18  Niêm phong AB-81 sau giờ bắt buộc dùng V32
08:20  H-A xuất kiện đi H-B
09:05  H-B nhận và quét trực tiếp kiện
09:12  H-B lập ngoại lệ vì không đủ điều kiện đi tiếp theo V31
09:30  H-B chuyển điều chỉnh kiện về H-A
10:15  H-A nhận lại kiện thật; bản tin chỉ lên trung tâm lúc 10:27
10:20  S-A2 đã dùng V32, chọn thẳng D-C
10:35  H-A xuất kiện đi D-C
11:25  D-C nhận kiện
```

Đường đi thực tế là `H-A → H-B → H-A → D-C`. Đường đi phải áp dụng cho bao niêm phong lúc 08:18 là `H-A → D-C`. Không chọn `V31` làm đường chuẩn chỉ vì quyết định sai đầu tiên đã ghi `V31`.

Hai nhóm bằng chứng chính:

- Quét trực tiếp `Q01`, `Q05`, `Q08`, `Q11` xác nhận kiện có mặt tại các cơ sở tương ứng.
- Các bảng kê đã niêm phong và xác nhận giao–nhận `M-AB-81`, `M-BA-19`, `M-AC-07` giải thích cách kiện di chuyển giữa những lần có mặt đó.

Nhật ký cấu hình cung cấp nhóm bằng chứng bổ sung để giải thích **vì sao chọn đường**, không thay thế chứng cứ hàng thực sự đã đi đường đó.

### 4.2. Hai nhiễu dữ liệu không phải nguyên nhân đi vòng

**Quét trùng:** bản tin `Q02` gửi lại làm tăng số dòng nếu đếm thô, nhưng không tạo chặng vận chuyển `H-B → H-A`.

**Gửi lên muộn:** trung tâm nhận `Q09` lúc 10:20 trước khi nhận `Q08` lúc 10:27. Nếu chỉ sắp theo giờ nhận bản tin, màn hình có thể thể hiện “đã chia chọn rồi mới nhập hub”. Điều đó không chứng minh hàng di chuyển ngược thời gian. Quét offline có thời điểm nguồn và chứng từ nhận cùng xác nhận lần nhận thật lúc 10:15.

Cần lưu cả hai thời điểm. Khi bản tin muộn đến, cập nhật lịch sử theo ngữ cảnh chặng và kiểm tra tính hợp lệ, không ghi đè mù trạng thái mới hơn bằng “đã nhận tại H-A”. Trong hồ sơ thật, nếu đồng hồ thiết bị chưa đáng tin, phải đối chiếu chứng từ và các sự kiện liên quan trước khi quyết định thứ tự; không mặc nhiên coi mọi `occurred_at` đều đúng.

### 4.3. Các phép tính có thể kết luận

| Chỉ số | Tính toán | Kết quả và giới hạn |
|---|---|---|
| Từ lần xuất `H-A` đầu đến lần xuất thứ hai | 10:35 − 08:20 | 2 giờ 15 phút, gồm vận chuyển vòng và xử lý lại |
| Từ lần nhận `H-A` đầu đến khi nhận tại `D-C` | 11:25 − 08:03 | 3 giờ 22 phút |
| Lệch hạn nhận nội bộ `D-C` | 11:25 − 11:00 | Muộn 25 phút so với hạn đã cho |

Không được gọi toàn bộ 2 giờ 15 phút là thời gian trễ giao cho người nhận hoặc thời gian tăng thêm so với phương án đúng. Muốn tính phần tăng thêm phải có hành trình đối chứng phù hợp, thời gian chờ chuyến và năng lực xử lý liên quan. Kiện đối chứng cho thấy tuyến trực tiếp đã hoạt động, không tạo ra một thời gian đến phản thực tế chắc chắn cho kiện đang xét.

## 5. Kết quả mẫu: nguyên nhân gốc và trách nhiệm bàn giao

### 5.1. Đánh giá các giả thuyết

| Giả thuyết | Đánh giá trong bộ dữ liệu này | Căn cứ |
|---|---|---|
| Chỉ là quét trùng | Bị bác bỏ | `Q02` trùng thật nhưng có `Q05`, `Q08` và hai bảng kê cho chặng đi–về |
| Chỉ là bản tin sai thứ tự | Bị bác bỏ | `Q08` lên muộn nhưng xác nhận lần nhận thật, khớp bàn giao `M-BA-19` |
| Địa chỉ hoặc nhãn sai | Bị bác bỏ theo dữ kiện đã xác minh | Địa chỉ và ảnh nhãn cùng là `Z7`, không đổi trong khoảng điều tra |
| Nhân viên đổi làn thủ công | Bị bác bỏ theo nhật ký đã cho | `Q02` là quyết định tự động của `S-A2`, không có thao tác ghi đè |
| Dùng bản tuyến cũ sau giờ chuyển đổi | Được ủng hộ | `Q02` dùng `V31`; bao niêm phong 08:18; `S-A2` chưa xác nhận `V32` |
| `H-B` áp dụng sai ngoại lệ chuyển tiếp | Bị bác bỏ | Bao niêm phong sau 08:00 nên không đủ điều kiện dù được nhận trước 11:00 |
| Lặp hub là hành trình bình thường của kiện này | Bị bác bỏ | Quy tắc đúng tại thời điểm niêm phong yêu cầu đi thẳng `D-C` |

“Bị bác bỏ” ở đây dựa trên các xác minh được đề bài cấp. Trong điều tra thật, thiếu nhật ký thao tác không tự động chứng minh không có thao tác; cần kiểm tra độ đầy đủ của nguồn ghi nhận.

### 5.2. Chuỗi nhân quả

```mermaid
flowchart TD
    A["V32 có hiệu lực 08:00"] --> B["S-A2 tải thất bại, chưa xác nhận"]
    B --> C["Không giữ luồng Z7: tiếp tục dùng V31"]
    C --> D["08:07 chọn kiện sang H-B"]
    D --> E["Chốt bao không kiểm tra hiệu lực tuyến"]
    E --> F["08:18 niêm phong, 08:20 xuất sai chặng"]
    F --> G["H-B không chấp nhận ngoại lệ chuyển tiếp"]
    G --> H["Chuyển điều chỉnh về H-A"]
    H --> I["Kiện ghé H-A lần thứ hai"]
```

- **Nguyên nhân trực tiếp:** `S-A2` chọn tuyến cũ cho kiện thuộc luồng bắt buộc dùng `V32`, dẫn đến chặng `H-A → H-B` không phù hợp.
- **Điều kiện kích hoạt:** lần tải cấu hình tại thời điểm đổi tuyến thất bại. Kết nối lỗi giải thích vì sao điểm này chưa có bản mới, nhưng chưa giải thích vì sao hàng vẫn được cho xuất.
- **Lỗ hổng kiểm soát:** công bố tuyến không ràng buộc việc cho phép vận hành với xác nhận áp dụng tại điểm chia chọn; cảnh báo không tạo bước xử lý bắt buộc; chốt bao không kiểm tra hiệu lực tuyến theo giờ niêm phong. Vì vậy lỗi tải cấu hình đã vượt qua nhiều cơ hội ngăn chặn.

Kết luận ngắn có thể sử dụng:

> Kiện `K-704-1` đi vòng thật qua `H-A → H-B → H-A`. Tại `H-A`, điểm `S-A2` vẫn chọn `V31` sau khi `V32` có hiệu lực và bao được niêm phong lúc 08:18. Luồng chưa xác nhận bản mới không bị giữ, trong khi bước chốt bao không kiểm tra hiệu lực tuyến, nên kiện được xuất sai chặng. Việc tải cấu hình thất bại là điều kiện kích hoạt; thiếu kiểm soát áp dụng và chốt bao khiến sự cố trở thành vận chuyển thật. Bản tin trùng và bản tin offline chỉ làm lịch sử dễ bị hiểu sai, không tạo vòng vận chuyển.

`H-B` thực hiện đúng quy tắc điều chỉnh đã cung cấp. Tuy nhiên, với vận hành thật, vẫn nên đánh giá quy tắc điều chỉnh có tạo quá nhiều quãng đường xử lý lại hay không. Đó là việc cải tiến thiết kế luồng, khác với kết luận `H-B` làm sai ca này.

### 5.3. Trách nhiệm giữ hàng khác với trách nhiệm gây lỗi

| Mốc | Bằng chứng cần bám | Ý nghĩa |
|---|---|---|
| `H-A` giao đi 08:20 | Xác nhận xuất `M-AB-81` | Ghi nhận bàn giao cho bên vận chuyển chặng đầu |
| `H-B` nhận 09:05 | Xác nhận nhận và `Q05` | `H-B` đã nhận thực tế và chịu trách nhiệm xử lý trong phạm vi nhận hàng |
| `H-B` giao điều chỉnh 09:30 | `M-BA-19`, tham chiếu ngoại lệ | Bàn giao cho bên vận chuyển chặng về, có lý do nghiệp vụ |
| `H-A` nhận lại 10:15 | Xác nhận nhận và `Q08` | `H-A` nhận lại để xử lý tiếp, dù bản tin lên muộn |
| `D-C` nhận 11:25 | `M-AC-07`, `Q11` | Chặng hub kết thúc tại trạm giao, chưa phải giao người nhận |

Không suy ra đơn vị cụ thể phải bồi hoàn hoặc chịu toàn bộ chi phí chỉ từ bảng này. Việc phân bổ chi phí còn cần phân quyền thay đổi tuyến, quy trình xử lý cảnh báo, hợp đồng vận chuyển và biên bản xác minh. BA cần làm rõ ai phê duyệt, ai thực thi, ai giám sát và ai có quyền giải phóng kiện khỏi khu chờ.

## 6. Chuyển kết luận thành xử lý và yêu cầu nghiệp vụ

### 6.1. Xử lý kiện và luồng đang chạy

Ở thời điểm bộ dữ liệu kết thúc, kiện đã đến `D-C`. Cần giữ nguyên hành trình thật và gắn hồ sơ sự cố, không tạo lệnh điều chuyển mới chỉ để “sửa” một đường đi đã hoàn tất.

Đối với các kiện còn ở `H-A` trước khi xuất:

1. Khoanh vùng các kiện `Z7` được `S-A2` quyết định bằng `V31` từ 08:00, phân biệt kiện còn rời, đã vào bao chưa niêm phong, đã niêm phong và đã bàn giao đi.
2. Giữ luồng bị ảnh hưởng nếu chưa có xác nhận bản tuyến hợp lệ; chuyển sang điểm đã sẵn sàng chỉ theo quyền và quy trình đã duyệt.
3. Đối chiếu danh sách bao trước khi mở hoặc đổi bao. Nếu sửa bảng kê đã chốt, phải có lịch sử hủy/điều chỉnh và tái niêm phong, không sửa âm thầm danh sách cũ.
4. Với hàng đã bàn giao, xác định cơ sở đang giữ và chọn phương án xử lý được phép. Không mặc định kéo toàn bộ hàng quay về chỉ vì có cùng phiên bản tuyến.
5. Sau khi cập nhật, xác nhận quyết định chia chọn mới và đường đi thực tế của mẫu kiểm tra; thấy màn hình trung tâm có `V32` chưa đủ chứng minh mọi điểm đã dùng bản này.

Không xóa `Q05` hoặc `Q08` để biểu đồ trông thẳng hơn. Không đổi ngoại lệ chuyển điều chỉnh thành “giao thất bại”, không tăng bộ đếm lần giao và không phát sinh dòng COD.

### 6.2. Quy tắc cần đặc tả rõ

| Mã | Quy tắc đề xuất | Giá trị vận hành |
|---|---|---|
| `BR-01` | Điểm chia chọn chưa xác nhận bản tuyến bắt buộc không được tiếp tục quyết định tự động cho vùng bị ảnh hưởng | Giới hạn giữ hàng đúng vùng, tránh dừng cả hub khi không cần thiết |
| `BR-02` | Chốt bao phải kiểm tra tuyến được phép theo vùng đích, thời điểm niêm phong và ngoại lệ chuyển tiếp | Tạo lớp chặn cuối trước bàn giao vật lý |
| `BR-03` | Lưu bản tuyến và lý do quyết định tại từng lần chia chọn; khi đổi quyết định phải giữ lịch sử cũ | Truy nguyên được vì sao kiện vào một chặng cụ thể |
| `BR-04` | Bản tin gửi lại cùng khóa nguồn–sự kiện không làm phát sinh thêm nghiệp vụ | Không nhân đôi số lần qua hub, lượt phân loại hoặc số kiện |
| `BR-05` | Bản tin muộn được bổ sung vào đúng chặng sau kiểm tra; không tự lùi trạng thái hiện hành | Lịch sử đầy đủ mà không gây thao tác kho sai |
| `BR-06` | Kiện quay lại hub sau một chặng xuất phải được so với tuyến được phép và lý do điều chỉnh | Phát hiện vòng bất thường nhưng không cấm luồng quay lại hợp lệ |
| `BR-07` | Quét hub, bàn giao giữa cơ sở và điều chỉnh tuyến không phải bằng chứng giao người nhận hoặc thu tiền | Bảo vệ bộ đếm lần giao, trạng thái giao và sổ đối soát COD |

Với `BR-06`, không chỉ đếm số dòng có cùng mã hub. Cần nhận diện một **lần ghé hub** bằng lần nhận và các hoạt động liên quan cho đến khi xuất; chỉ có lần nhận sau một chặng đã xuất mới là ứng viên lượt quay lại. Cũng không nên chặn cứng mọi vòng `A → B → A`: một đợt thu hồi hoặc điều chỉnh được phê duyệt có thể cho phép đường đó. Khi không khớp kế hoạch, tạo ngoại lệ để người có quyền chọn hướng đi tiếp, tránh tự động xuất lại đúng chặng vừa gây vòng.

### 6.3. Tiêu chí nghiệm thu tham khảo

Các tiêu chí sau là yêu cầu đề xuất để kiểm tra bản sửa, không phải mô tả hệ thống hiện đã có.

| Ca kiểm tra | Dữ kiện và thao tác | Kết quả phải quan sát được |
|---|---|---|
| Điểm chưa sẵn sàng | `V32` có hiệu lực, `S-A2` chưa xác nhận; đưa kiện `Z7` vào điểm này | Kiện được giữ hoặc đưa sang luồng xử lý được phép; không sinh quyết định tự động hợp lệ bằng `V31`; có người phụ trách ngoại lệ |
| Chốt bao sai phiên bản | Bao `Z7` dự kiến niêm phong 08:18, tuyến chọn bằng `V31` | Không cho chốt để xuất theo tuyến cũ; nêu rõ vùng, phiên bản và thời điểm xung đột; thao tác xử lý có lịch sử |
| Kiểm tra điểm biên | Cùng điều kiện, thử thời điểm niêm phong 07:59:59 và 08:00:00 | Trường hợp trước mốc được xét chuyển tiếp; đúng mốc phải theo quy tắc mới; dùng thời điểm nghiệp vụ niêm phong đã xác thực |
| Chuyển tiếp hợp lệ | Bao `V31` niêm phong 07:55, `H-B` nhận 09:05 | Cho tiếp tục `D-C` theo ngoại lệ đã phê duyệt; không tự trả về chỉ vì hiện tại là `V32` |
| Chuyển tiếp hết điều kiện | Bao `V31` niêm phong trước 08:00 nhưng `H-B` nhận sau 11:00 | Không tự áp dụng ngoại lệ cũ; tạo xử lý theo quy định cho trường hợp quá hạn, không tự bịa hướng chuyển tiếp |
| Gửi lại cùng sự kiện | Nhận lại `Q02` cùng khóa và nội dung nhiều lần | Một quyết định nghiệp vụ, không nhân số lượt; có dấu vết nhận lại; nội dung xung đột cùng khóa phải được tách xử lý |
| Nhận sự kiện muộn | Đã nhận `Q09`, sau đó nhận `Q08` có thời điểm nguồn 10:15 và chứng từ phù hợp | Bổ sung lần nhận trước lần chia chọn trong lịch sử; không lùi trạng thái hiện tại, không sinh lại việc đóng bao đã hoàn tất |
| Vòng qua hub bất thường | Kiện có `H-A → H-B → H-A`, không khớp tuyến bình thường | Mở một hồ sơ ngoại lệ liên kết chặng, phiên bản và chứng từ; không xuất lại sang `H-B` khi chưa xác minh đường tiếp |
| Lặp hub được phê duyệt | Tuyến điều chỉnh hợp lệ có cùng hub hai lần, đủ mã lý do và thẩm quyền | Giữ lịch sử hai lần ghé nhưng không kết luận sai là quét trùng hoặc tự động khóa hàng vô thời hạn |
| Giữ ranh giới giao nhận | Phát lại toàn bộ chuỗi quét trong bài | Lần giao người nhận vẫn bằng 0; không sinh POD người nhận, thu COD hoặc bảng kê nộp tiền; chỉ cập nhật nghiệp vụ vận chuyển tương ứng |

Để kiểm tra cải tiến có hiệu quả, theo dõi số kiện thực sự lặp hub ngoài tuyến được phép, số bao bị chặn do phiên bản không hợp lệ và thời gian giữ chờ áp dụng tuyến. Mẫu số, khoảng đo và phạm vi vùng phải được thống nhất; không dùng số bản tin thô làm số kiện lỗi. Cần quan sát cả thời gian giữ hàng để tránh một bản sửa “hết đi vòng” chỉ vì đã giữ mọi kiện vô thời hạn.

## 7. Hồ sơ kết luận tốt cần có gì?

Một kết luận đạt yêu cầu phải trả lời được năm câu hỏi:

1. **Có quay lại thật không?** Có, với quét trực tiếp và bàn giao xác nhận, không chỉ một hub xuất hiện hai lần trên màn hình.
2. **Sai khác với đường chuẩn ở đâu?** Lần chọn và xuất từ `H-A` sang `H-B` theo `V31` cho bao niêm phong sau 08:00.
3. **Vì sao sai khác lọt qua?** Điểm chưa cập nhật vẫn chạy; bước chốt bao không kiểm tra hiệu lực tuyến và cảnh báo chưa dẫn đến xử lý bắt buộc.
4. **Dữ liệu nào chỉ là nhiễu?** Lần gửi lại `Q02` và lần đồng bộ muộn `Q08`; chúng cần xử lý đúng nhưng không phải nguyên nhân của vòng vật lý.
5. **Làm sao biết đã sửa đúng?** Chặn đúng luồng chưa sẵn sàng, giữ được ngoại lệ chuyển tiếp hợp lệ, không làm sai lịch sử, lần giao hay COD, và có bằng chứng kiện tiếp theo đi đúng tuyến.

Nếu hồ sơ thật chưa đủ, cần bổ sung đúng phần còn thiếu: bản quy tắc có hiệu lực và điều kiện chuyển tiếp đã duyệt; lịch sử xác nhận tại điểm chia chọn; danh sách kiện khi niêm phong; quét trực tiếp và xác nhận bàn giao; lịch sử sửa địa chỉ/nhãn và thao tác đổi làn; chất lượng đồng hồ của thiết bị offline. Không thay các khoảng trống đó bằng suy đoán về hành vi của một cá nhân.

Điểm cốt lõi của bài là nối được **kiện nào, ở đâu, khi nào, đi theo quyết định nào, được ai bàn giao và theo phiên bản quy tắc nào**. Khi chuỗi này rõ, việc xử lý sự cố và viết tiêu chí nghiệm thu mới bám vào vận hành thực tế thay vì chỉ sửa hình thức của màn hình theo dõi.

## Lỗi thường gặp và cách sửa

| # | Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|---|
| 1 | Đếm hai dòng có `H-A` rồi kết luận kiện đi vòng | Trộn bản tin, sự kiện và lần ghé; một lần truyền lại cũng làm báo lỗi | Sai: đếm dòng theo hub. Đúng: chuẩn hóa theo khóa nguồn–sự kiện, rồi tìm lần xuất và bằng chứng nhận lại của chính kiện |
| 2 | Gộp mọi lần nhận cùng `parcel_id` và `hub_id` | Xóa luôn lần quay lại thật như `Q08`, khiến hồ sơ mất chặng và mất trách nhiệm bàn giao | Chỉ loại bản tin gửi lại đủ căn cứ; giữ sự kiện mới, liên kết bao, chặng và lần ghé tương ứng |
| 3 | Sắp mọi sự kiện theo `received_at` hoặc tin tuyệt đối vào giờ thiết bị | Dữ liệu offline gây đảo thứ tự hiển thị; đồng hồ sai có thể tạo thứ tự giả | Giữ cả hai thời điểm, kiểm tra độ tin cậy đồng hồ, đối chiếu chứng từ; trong ca mẫu, xếp `Q08` trước `Q09` theo bằng chứng đã xác minh |
| 4 | Cho rằng trung tâm công bố `V32` là mọi điểm đã dùng `V32` | Bỏ qua `S-A2` chưa xác nhận; hàng tiếp tục được chọn theo bản cũ | Kiểm tra xác nhận áp dụng ở đúng điểm, phiên bản ghi tại quyết định và kiểm soát giữ luồng bị ảnh hưởng; không chỉ xem màn hình trung tâm |
| 5 | Dùng giờ nhập hub hoặc giờ tạo nháp để xét ngoại lệ chuyển tiếp | Bao niêm phong sau 08:00 vẫn lọt qua bằng một mốc không có hiệu lực quyết định | So sánh thời điểm niêm phong đã xác thực và hạn nhận ở đích; bao đúng 08:00 không thuộc nhóm “trước 08:00” |
| 6 | Chỉ đọc bảng kê nháp rồi kết luận kiện đã đến hub | Danh sách dự kiến không chứng minh kiện đã được đóng, bàn giao và nhận đủ | Dùng danh sách chốt tại niêm phong, xác nhận giao–nhận và quét trực tiếp; thiếu mắt xích thì ghi rõ khoảng trống cần xác minh |
| 7 | Gán toàn bộ nguyên nhân cho lỗi mạng hoặc bắt `H-B` chịu chi phí vì trả kiện | Nhầm điều kiện kích hoạt với lỗ hổng kiểm soát; nhầm bên giữ hàng với bên gây lỗi | Tách ba tầng nhân quả; đối chiếu quyền xử lý và hợp đồng trước phân bổ chi phí. Trong ca mẫu, `H-B` làm đúng quy tắc đã cho |
| 8 | Sửa lịch sử cho thẳng, tăng lần giao hoặc sinh COD khi kiện quay lại | Làm mất dấu vận chuyển, sai chỉ tiêu giao và đối soát tiền dù chưa giao người nhận | Giữ đủ các lần ghé và hồ sơ điều chỉnh; chỉ sinh lần giao, POD người nhận và COD khi có sự kiện nghiệp vụ cùng chứng cứ tương ứng |

## Bài thực hành

Bốn bài sau **độc lập với nhau và với hồ sơ mẫu**; không cộng các kiện, số lần hoặc thời lượng giữa các bài. Mã và quy tắc đều giả lập cho hàng thông thường. Các mốc giờ trong mỗi bài cùng ngày, đã chuẩn hóa về đồng hồ nghiệp vụ UTC+7 và là giá trị xác thực dùng để so điều kiện; không có bất định đồng hồ ảnh hưởng đến điểm biên.

### Bài 1. Phân biệt bản tin với lần ghé hub

Kiện `P-101` có bốn dòng trong bản trích xuất tại `H-X`:

| Dòng | Nguồn / event_id | occurred_at | received_at | Nội dung |
|---|---|---|---|---|
| 1 | `SC-X` / `E01` | 07:00 | 07:00 | Quét trực tiếp nhận kiện |
| 2 | `SC-X` / `E01` | 07:00 | 07:05 | Truyền lại, toàn bộ nội dung nghiệp vụ giống dòng 1 |
| 3 | `SC-X` / `E02` | 07:08 | 07:08 | Quyết định chia chọn đi `H-Y` |
| 4 | `SC-X` / `E03` | 07:12 | 07:12 | Gắn kiện vào bao nháp `BX-1` |

Bản trích xuất không chứa xác nhận niêm phong, xuất hoặc nhận tại cơ sở khác; chưa biết nguồn có đầy đủ không.

**Yêu cầu đầu ra:** (a) Đếm bản tin và sự kiện duy nhất, chỉ ra dòng gộp cùng căn cứ; (b) nêu số lần nhận có bằng chứng và kết luận có thể đưa ra về việc đi vòng; (c) nêu hai nhóm bằng chứng còn cần thu thập, không suy ra hàng đã xuất chỉ từ quyết định chia chọn.

### Bài 2. Kiểm tra điều kiện chuyển tiếp và điểm biên

Vùng `Z8` đổi từ `R4` sang `R5` lúc 14:00. Theo `R5`, `H-X` phải gửi thẳng `D-V` thay vì qua `H-Y`. Bao theo `R4` chỉ được tiếp tục qua `H-Y` nếu **niêm phong trước 14:00 và được `H-Y` nhận trước 16:00**. Với bao không đủ điều kiện đã đến `H-Y`, quy trình chỉ cho phép giữ ngoại lệ chờ người có quyền duyệt hướng xử lý; chưa có quy tắc tự động gửi ngược về `H-X`.

| Bao | Tạo bảng kê nháp | Niêm phong đã xác thực | `H-Y` nhận |
|---|---|---|---|
| `B21` | 13:50 | 13:59:59 | 15:59:59 |
| `B22` | 13:50 | 14:00:00 | 15:40 |
| `B23` | 13:40 | 13:50 | 16:00:00 |
| `B24` | 13:55 | 14:05 | 15:30 |

**Yêu cầu đầu ra:** Lập bảng bốn dòng kết luận được/không được áp dụng ngoại lệ, dẫn đúng điều kiện. Với từng dòng không đạt, nêu hành động được phép tại `H-Y`. Viết một tiêu chí nghiệm thu Given–When–Then cho trường hợp đúng mốc 14:00.

### Bài 3. Dựng vòng vật lý khi sự kiện offline đến muộn

Kiện `P-303` có các sự kiện nguồn riêng biệt sau:

| Mã | occurred_at | received_at | Sự kiện |
|---|---|---|---|
| `L1` | 09:00 | 09:00 | `H-M` xuất đi `H-N` |
| `L2` | 09:40 | 09:40 | `H-N` quét trực tiếp nhận kiện |
| `L3` | 10:00 | 10:00 | `H-N` xuất điều chỉnh về `H-M` |
| `L4` | 10:45 | 11:10 | `H-M` quét trực tiếp nhận lại; offline |
| `L5` | 10:50 | 10:50 | `H-M` chia chọn đi `D-P` |
| `L6` | 11:00 | 11:00 | `H-M` xuất đi `D-P` |

Ba bảng kê đã chốt khớp kiện, thời điểm xuất và các xác nhận nhận ở hai chặng đầu. Chặng cuối đã có xác nhận giao cho bên vận chuyển, chưa có xác nhận `D-P` nhận. Lần nhận `H-M` trước 09:00 đã được xác minh ở hồ sơ trước; toàn bộ dữ liệu đến 11:10 không có nghiệp vụ giao người nhận hoặc COD. Chưa được cung cấp quy tắc xác định chặng điều chỉnh có được phê duyệt hay không.

**Yêu cầu đầu ra:** (a) Dựng đường đi và số lần nhận có bằng chứng tại `H-M`; (b) mô tả trạng thái hiện hành ngay sau khi nhận `L4` lúc 11:10, kèm bên nhận giữ hàng gần nhất theo chứng từ; (c) tính khoảng giữa hai lần xuất `H-M`; (d) tách kết luận “có quay lại vật lý” khỏi kết luận “đi vòng trái quy tắc”; (e) nêu một tác động không được phát sinh đối với lần giao hoặc COD.

### Bài 4. Thiết kế kiểm soát không tạo vòng lặp mới

Tại `H-R`, vùng `Z9` đổi từ `T7` qua `H-S` sang `T8` đi thẳng `D-T` lúc 12:00. Mọi bao niêm phong từ 12:00 phải theo `T8`; bao cũ niêm phong trước 12:00 chỉ được đi tiếp theo `T7` nếu `H-S` nhận trước 15:00. `H-S` có quy tắc đã duyệt: kiện không đủ điều kiện chuyển tiếp phải lập phiếu điều chỉnh riêng và chuyển về `H-R`.

Điểm `R-2` tải `T8` thất bại, chưa xác nhận nhưng không bị giữ luồng. Kiện `P-404` có địa chỉ `Z9` đúng, được `R-2` chọn `T7` lúc 12:03, vào bao niêm phong 12:05, xuất 12:10, `H-S` nhận 13:00, lập phiếu điều chỉnh và xuất 13:15, `H-R` nhận lại 14:10. Bảng kê từng chặng đã chốt, có xác nhận bàn giao và quét trực tiếp; nhật ký quyết định đầy đủ xác minh không đổi làn thủ công. Bước chốt bao hiện chỉ kiểm tra khớp làn, không kiểm tra hiệu lực bản tuyến. Lúc 14:10, `R-2` vẫn chưa xác nhận `T8`, còn điểm `R-1` đã xác nhận. Quy trình cho phép trưởng ca chuyển kiện sang `R-1` với lịch sử điều chỉnh; chưa có hành động này với `P-404`. Không có hợp đồng phân bổ chi phí hoặc nghiệp vụ giao người nhận, POD người nhận, COD trong hồ sơ.

**Yêu cầu đầu ra:** Tạo một hồ sơ ngắn gồm (a) ba tầng nhân quả và phương án xử lý kiện tại 14:10; (b) các mốc bàn giao và điều chưa thể kết luận về chi phí; (c) ít nhất sáu tiêu chí Given–When–Then bao phủ bản tuyến chưa xác nhận, chốt bao, chuyển tiếp hợp lệ, gửi lại, bản tin muộn và quay lại hub; (d) một chỉ số phát hiện vòng bất thường và một chỉ số phát hiện giữ hàng quá lâu, ghi cách đếm và nguồn dữ liệu. Không chữa bằng cách xóa lần nhận lại hoặc tự động xuất tiếp sang `H-S`.

## Câu hỏi tự kiểm tra

1. Vì sao một đơn hàng có hai kiện không thể được dùng như một thực thể duy nhất để đếm số lần ghé hub của từng kiện?
2. Cùng mã sự kiện nhưng nội dung nghiệp vụ khác nhau có đủ điều kiện để bỏ một bản tin như lần truyền lại bình thường không? Vì sao?
3. Nếu trung tâm đã công bố tuyến mới, bằng chứng nào còn cần để kết luận một điểm chia chọn thực sự đã dùng tuyến đó?
4. Vì sao quy tắc “bao niêm phong trước mốc chuyển đổi” khác với “kiện nhập hub trước mốc chuyển đổi”?
5. Khi bên nhận ký xác nhận giữ hàng, điều đó có đủ để kết luận bên đó gây sai tuyến và phải chịu mọi chi phí không?
6. Khi nào một lần nhận lại tại hub không được làm tăng bộ đếm lần giao hoặc số tiền COD? Nêu loại bằng chứng khác cần có để ghi nhận giao người nhận hoặc thu tiền.

## Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành 1–4</summary>

### Bài 1

- **(a)** Có 4 bản tin, 3 sự kiện nghiệp vụ duy nhất. Dòng 2 là lần truyền lại của dòng 1 vì cùng nguồn `SC-X`, mã `E01` và nội dung; giữ dấu vết truyền lại nhưng không tạo lần nhận mới.
- **(b)** Có bằng chứng cho 1 lần nhận `H-X`. Chưa có bằng chứng đủ về việc quay lại; cũng không được khẳng định chắc chắn chưa từng đi vòng vì bản trích xuất có thể không đầy đủ. `E02` là quyết định và `E03` là liên kết bao nháp, không chứng minh một chặng đã thực hiện.
- **(c)** Cần danh sách bao đã chốt cùng xác nhận xuất/giao–nhận giữa các cơ sở; đồng thời cần quét trực tiếp ở cơ sở đến và lần nhận lại nếu có. Hai nhóm này nối sự hiện diện của kiện với chặng vận chuyển, thay vì chỉ dùng kế hoạch.

### Bài 2

| Bao | Kết luận và lý do | Xử lý tại `H-Y` |
|---|---|---|
| `B21` | Đủ điều kiện: niêm phong trước 14:00, nhận trước 16:00 | Cho tiếp tục `D-V` theo ngoại lệ `R4`, giữ dấu vết căn cứ |
| `B22` | Không đủ: đúng 14:00 không phải trước 14:00 | Giữ ngoại lệ, trình người có quyền chọn hướng xử lý |
| `B23` | Không đủ: nhận đúng 16:00 không phải trước 16:00 | Giữ ngoại lệ, không tự cho tiếp tục tuyến cũ |
| `B24` | Không đủ: niêm phong 14:05; nháp 13:55 không quyết định ngoại lệ | Giữ ngoại lệ, không tự trả về `H-X` vì chưa được cho phép |

**Given** bao `Z8` dự kiến đi theo `R4`, **When** niêm phong được xác thực tại 14:00:00, **Then** tại `H-X` không cho chốt để xuất qua `H-Y` theo ngoại lệ trước giờ chuyển đổi, phải áp dụng `R5` hoặc giữ chờ xử lý đúng thẩm quyền. Nếu kiện đã ở `H-Y`, xử lý theo quy tắc giữ ngoại lệ của đề, không sửa ngược mốc niêm phong để hợp thức hóa. Phép so sánh nghiêm ngặt bảo vệ đúng ranh giới chuyển đổi.

### Bài 3

- **(a)** Đường đi là `H-M → H-N → H-M → đang đi D-P`. Có 2 lần nhận `H-M` có bằng chứng: lần trước 09:00 theo hồ sơ được cấp và `L4` lúc 10:45. Chưa được ghi đã đến `D-P`.
- **(b)** Sau 11:10, lịch sử có thêm lần nhận 10:45 trước chia chọn 10:50. Trạng thái hiện hành vẫn là đã xuất `H-M` lúc 11:00, đang trên chặng đến `D-P`; bên vận chuyển chặng cuối là bên đã nhận giữ theo chứng từ gần nhất. Không trả kiện về danh sách tồn `H-M` hoặc phát lại việc đóng bao chỉ vì `L4` đến muộn.
- **(c)** 11:00 − 09:00 = **2 giờ** giữa hai lần xuất. Đây không tự động là thời gian trễ giao người nhận hoặc phần thời gian tăng thêm so với tuyến đúng, vì chưa có hạn giao và hành trình chuẩn đối sánh.
- **(d)** Bằng chứng quét và bàn giao chứng minh có quay lại vật lý. Chưa đủ dữ liệu đánh giá đúng/sai kế hoạch vì chưa có quy tắc và phê duyệt của chặng điều chỉnh; cần thu thập trước khi gắn nhãn vòng bất thường.
- **(e)** Không tăng lần giao người nhận, không tạo POD người nhận hoặc dòng thu COD. Các sự kiện đã cho chỉ chứng minh vận chuyển giữa cơ sở.

### Bài 4

**(a) Nhân quả và xử lý:** Nguyên nhân trực tiếp là chọn `T7` cho kiện thuộc bao phải dùng `T8`; điều kiện kích hoạt là `R-2` tải cấu hình thất bại; lỗ hổng kiểm soát là không giữ luồng chưa xác nhận và không kiểm tra hiệu lực khi chốt bao. Lúc 14:10, giữ `P-404` khỏi quyết định sai tiếp theo tại `R-2`; trưởng ca có thể chuyển sang `R-1` theo quy trình đã cho, lưu điều chỉnh và xác minh quyết định mới đi `D-T` trước xuất. Chưa được ghi đã chuyển hoặc đã giao khi chưa thực hiện.

**(b) Bàn giao:** 12:10 `H-R` giao cho bên vận chuyển đi; 13:00 `H-S` nhận; 13:15 `H-S` giao cho bên vận chuyển điều chỉnh; 14:10 `H-R` nhận lại. `H-S` làm đúng quy tắc vì bao niêm phong 12:05 không thuộc chuyển tiếp, dù nhận trước 15:00. Các mốc xác định bên giữ hàng; thiếu hợp đồng và phân quyền liên quan nên chưa quy được toàn bộ chi phí cho một bên.

**(c) Sáu tiêu chí nghiệm thu tối thiểu:**

| # | Given | When | Then và lý do |
|---|---|---|---|
| 1 | `T8` có hiệu lực, `R-2` chưa xác nhận | Đưa kiện `Z9` vào chia chọn | Không cho quyết định hợp lệ theo `T7`; giữ hoặc chuyển điểm đã xác nhận theo quyền, để lỗi tải không thành xuất sai |
| 2 | Bao `Z9` dùng `T7` | Chốt niêm phong lúc 12:00 hoặc sau đó | Chặn xuất theo tuyến cũ, nêu điều kiện xung đột và lưu xử lý; đây là lớp kiểm tra cuối trước giao hàng vật lý |
| 3 | Bao `T7` niêm phong 11:55, xác thực được | `H-S` nhận 14:00 | Cho tiếp tục theo ngoại lệ, không trả chỉ vì hiện tại đã là `T8`, tránh tạo vòng không cần thiết |
| 4 | Một sự kiện đã xử lý | Nhận lại cùng nguồn, mã và nội dung | Chỉ một nghiệp vụ; lưu lần nhận lại, không nhân số lượt. Cùng khóa nhưng nội dung khác phải cách ly xác minh |
| 5 | Đã có chia chọn hoặc xuất mới hơn | Sự kiện nhận offline đến muộn, thời gian và chứng từ đã đối chiếu | Bổ sung đúng lần ghé; không lùi trạng thái hay phát lại thao tác kho, vì lịch sử và trạng thái hiện hành có vai trò khác nhau |
| 6 | `P-404` nhận lại `H-R` lúc 14:10, `R-2` chưa sẵn sàng | Xử lý lần quay lại | Liên kết ngoại lệ với hai chặng và giữ khỏi tuyến gây vòng; chỉ giải phóng khi có quyết định hợp lệ tại điểm sẵn sàng. Lần giao vẫn 0, không tạo POD người nhận hoặc COD |

**(d) Theo dõi hai mặt:** Chỉ số vòng bất thường trong một ca = số kiện duy nhất thuộc tập mẫu số, có lần nhận lại hub trong ca sau chặng xuất và đã xác nhận không khớp tuyến được phép / số kiện duy nhất có ít nhất một chặng xuất trong cùng phạm vi ca, hub và vùng. Tử số chỉ lấy kiện thuộc mẫu số, mỗi kiện tính một lần; trường hợp quay lại từ chặng xuất thuộc ca trước được theo dõi riêng, không trộn vào tỷ lệ này; nguồn là quét nhận trực tiếp, bảng kê chốt, xác nhận giao–nhận và quy tắc có hiệu lực. Các trường hợp chưa đủ bằng chứng được theo dõi riêng, không tự tính là đã xác nhận lỗi. Chỉ số giữ hàng là tuổi chờ của từng kiện đang giữ do chưa xác nhận tuyến, tính từ thời điểm giữ đầu tiên đến thời điểm quan sát; đối chiếu thêm số kiện vượt ngưỡng do vận hành phê duyệt. Nguồn là sự kiện giữ, chuyển điểm và giải phóng; không tự đặt một ngưỡng thời gian thành cam kết chung. Cặp chỉ số giúp phát hiện việc giảm vòng bằng cách giữ hàng vô hạn.

</details>

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–6</summary>

1. Đơn hàng là yêu cầu tổng, còn từng kiện có các lần nhận, chia chọn và bàn giao riêng. Gộp theo đơn có thể biến hai kiện đi hai đường thành một kiện quay lại; cần khóa kiện và ánh xạ vận đơn đúng dữ liệu thực tế, không giả định luôn một–một.
2. Không. Nội dung khác cùng khóa có thể là xung đột định danh hoặc sửa dữ liệu sai quy trình; phải giữ hai bản để xác minh, không âm thầm bỏ một bản hoặc tạo hai nghiệp vụ độc lập. Chỉ coi là gửi lại bình thường khi đủ điều kiện trùng đã đặc tả.
3. Cần xác nhận áp dụng tại đúng điểm và bản tuyến được ghi trong quyết định cho vùng, mốc hiệu lực tương ứng. Một thông báo công bố chỉ chứng minh chủ trương ở trung tâm, không chứng minh điểm vận hành đã nhận và dùng bản mới.
4. Đó là hai mốc của hai nghiệp vụ khác nhau. Kiện có thể nhập trước nhưng chờ đến sau mốc mới được đóng và niêm phong; nếu quy tắc lấy mốc niêm phong thì giờ nhập không cho quyền đi tuyến cũ. Phải dùng đúng mốc được phê duyệt.
5. Không. Xác nhận nhận hàng chứng minh chuyển quyền giữ trong phạm vi bàn giao, không tự chứng minh lỗi tuyến hoặc nghĩa vụ chi phí. Cần quy tắc đã duyệt, quyết định tại nguồn, phân quyền và hợp đồng để kết luận phần sau.
6. Một lần nhận tại hub trong luồng trung chuyển hoặc điều chỉnh không phải lần giao người nhận nên không làm tăng lần giao hay COD. Ghi nhận giao cần nghiệp vụ giao nhận và POD người nhận phù hợp; ghi nhận thu cần chứng cứ thu, số tiền, người thu và đối soát/bảng kê COD liên quan, không suy từ việc hàng đến hub.

</details>

## Checklist nghiệm thu

- [ ] Khóa điều tra bám theo kiện; ánh xạ đơn hàng và vận đơn được kiểm tra, không gộp lịch sử các kiện cùng đơn.
- [ ] Bản tin trùng được nhận diện bằng nguồn, mã và nội dung; trường hợp cùng khóa khác nội dung có luồng xác minh riêng.
- [ ] Lưu đủ thời điểm xảy ra và thời điểm nhận bản tin; có căn cứ về đồng hồ trước khi xếp chuỗi offline.
- [ ] Kết luận quay lại vật lý có quét trực tiếp và chặng đi–về được xác nhận, không chỉ dựa trên bảng kê nháp hoặc tên hub lặp.
- [ ] Tuyến chuẩn được chọn theo vùng đích, mốc hiệu lực và điều kiện chuyển tiếp; đã kiểm tra đúng mốc bằng giờ và các trường hợp hết hạn.
- [ ] Mỗi quyết định truy được điểm chia chọn, phiên bản đã dùng và tình trạng xác nhận áp dụng, không lấy công bố trung tâm thay xác nhận tại điểm.
- [ ] Kết luận tách nguyên nhân trực tiếp, điều kiện kích hoạt và kiểm soát bị thiếu; từng tầng có chứng cứ hoặc được ghi là chưa xác minh.
- [ ] Hồ sơ ghi bên giữ hàng qua từng lần giao–nhận và không suy nghĩa vụ chi phí khi thiếu căn cứ hợp đồng, thẩm quyền.
- [ ] Kiện quay lại không được tự xuất lại chặng gây vòng; có người có quyền, hướng xử lý hợp lệ và dấu vết giải phóng khỏi khu chờ.
- [ ] Kiểm thử phát lại và bản tin muộn không làm mất lịch sử, lùi trạng thái, nhân thao tác kho, tăng lần giao, tạo POD người nhận hoặc COD sai.
- [ ] Nghiệm thu giữ được bao chuyển tiếp hợp lệ, đồng thời chặn đúng bao sai phiên bản và vùng bị ảnh hưởng; không dừng toàn hub không cần thiết.
- [ ] Chỉ số dùng kiện/chặng đã chuẩn hóa, có phạm vi và mẫu số rõ; theo dõi tuổi chờ song song với vòng bất thường để không che lỗi bằng giữ hàng vô hạn.

## Tài liệu tham khảo

Các tiêu chuẩn sau hỗ trợ cách định danh và ghi nhận bằng chứng logistics, **không quy định thay doanh nghiệp** về `V31`, `V32`, giờ chuyển đổi, xử lý điều chỉnh hoặc phân bổ chi phí của bài. Với các nguồn dẫn tới danh mục chuẩn, tra theo đúng tên tài liệu nêu trong nhãn liên kết.

1. [GS1 — EPCIS Standard](https://www.gs1.org/standards/epcis): Tra mô hình sự kiện quan sát, thời điểm sự kiện và ghi nhận, địa điểm đọc mã, ngữ cảnh nghiệp vụ và quan hệ đóng gói; dùng để tổ chức chuỗi bằng chứng cho kiện qua nhiều hub.
2. [GS1 — Core Business Vocabulary (CBV), tra trong danh mục tiêu chuẩn GS1](https://www.gs1.org/standards): Tra từ vựng bước nghiệp vụ và trạng thái trong chuỗi cung ứng để phân biệt nhận, xuất, đóng gói và vận chuyển; không coi một mã bước là bằng chứng đủ về toàn bộ hành trình.
3. [GS1 — GS1 Logistic Label Guideline, tra trong danh mục tiêu chuẩn GS1](https://www.gs1.org/standards): Tra nhận dạng đơn vị logistics bằng SSCC và hướng dẫn nhãn; giúp phân biệt mã đơn vị chứa hàng với mã kiện, liên kết quét bao với danh sách kiện và kiểm tra bàn giao.
