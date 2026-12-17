# Truyền đạt nguyên nhân thành công, thất bại và hậu quả

> Người chơi cần nhận ra điều vừa xảy ra, điều kiện nào của luật đã tạo ra kết quả ấy và trạng thái nào sẽ tiếp tục từ đây. Nguyên tắc cốt lõi là để phản hồi diễn đạt một kết quả đã được xác nhận, không để hiệu ứng tự suy ra nguyên nhân hoặc đổ lỗi cho ý định mà hệ thống không biết.

## Mục tiêu học tập

- Phân biệt hành động được chấp nhận, mục tiêu đã hoàn thành và ván chơi đã kết thúc.
- Viết phản hồi nối được hành động, điều kiện luật, thay đổi trạng thái và lựa chọn tiếp theo.
- Tách thông tin cần để chơi tiếp khỏi phần giải thích có thể xem lại sau.
- Thiết kế dấu vết sự kiện để giao diện, âm thanh và báo cáo kết quả không mâu thuẫn nhau.
- Kiểm tra người chơi có giải thích được nguyên nhân hay chỉ nhận biết màu sắc, âm thanh của kết quả.

## 1. “Đã xảy ra gì” khác với “vì sao xảy ra”

Một con số giảm từ 5 xuống 4 cho biết trạng thái đã đổi. Nó chưa cho biết vì sao giảm: chi phí hành động, hao hụt theo thời gian hay một hiệu ứng khác. Một màn hình ghi “Thất bại” cho biết kết quả của ván, nhưng không giúp người chơi phân biệt hết lượt, thiếu vật phẩm và rời khu vực quá sớm.

Truyền đạt nguyên nhân không phải là thêm lời giảng sau mọi thao tác. Đó là làm cho mối quan hệ giữa lựa chọn và hệ quả đủ quan sát được để người chơi xây dựng một mô hình có thể dùng cho lần sau.

### Ba câu hỏi cần tách riêng

| Câu hỏi | Ví dụ | Điều hệ thống phải biết |
| --- | --- | --- |
| Ý định có được tiếp nhận không? | Bấm “Giao hộp” nhưng đang ở ngoài trạm | Lệnh nhận được và điều kiện từ chối |
| Hành động hợp lệ gây ra thay đổi gì? | Đi một ô làm pin giảm 1 | Trạng thái trước, hành động được chấp nhận và chênh lệch sau |
| Mục tiêu hoặc ván có kết quả gì? | Đã giao hộp nên thắng, dù pin còn 0 | Điều kiện kết thúc và thứ tự ưu tiên của luật |

“Giao hộp bị từ chối” không đồng nghĩa với “thua ván”. Nếu lệnh bị từ chối không mất pin, phản hồi phải nói rõ điều đó. Nếu ván đã kết thúc, thông báo phải nêu điều kiện kết thúc thay vì để người chơi tiếp tục thử một nút không còn tác dụng.

Cũng cần phân biệt **nguyên nhân trực tiếp trong luật** và **lý do của cả hành trình**:

- Trực tiếp: sau hành động vừa được chấp nhận, pin bằng 0 và hộp chưa giao, nên ván kết thúc.
- Cả hành trình: người chơi đã dùng hai pin cho đoạn đi vòng. Đây là một phần dấu vết có thể xem lại.
- Ý định: người chơi đi vòng vì nhầm vị trí hay muốn kiểm tra một giả thuyết. Hệ thống không biết nếu không hỏi hoặc quan sát thêm.

Vì vậy, “Hết pin trước khi giao hộp” là mô tả có căn cứ. “Bạn quá chậm”, “Bạn không hiểu luật” hoặc “Bạn chọn sai chiến thuật” có thể là kết luận không được dữ liệu hỗ trợ.

### Thành công cũng cần nguyên nhân

Chỉ cho biết thất bại mà không cho biết thành công sẽ làm người chơi khó nhận ra hành vi nào nên giữ lại. Một âm thanh vui có thể đánh dấu kết quả, nhưng không tự giải thích vật phẩm nào đã đủ, cổng nào đã mở hoặc phần thưởng được cấp cho việc gì.

Ví dụ, thay vì chỉ hiện “Tuyệt!”, có thể thể hiện:

- Hộp chuyển từ tay người chơi sang trạm.
- Dòng tiến độ đổi từ “Chưa giao” sang “Đã giao 1/1 hộp”.
- Thông báo ngắn: “Đã giao hộp ở trạm 3. Hoàn tất mục tiêu.”
- Bảng kết quả cho biết pin còn lại, không biến pin thừa thành điều kiện thắng nếu luật không quy định.

Cần dùng cùng tiêu chí trên cả hai phía: một lần di chuyển hợp lệ là thành công của thao tác, không nhất thiết là thành công của nhiệm vụ.

## 2. Thiết kế hợp đồng thông tin trước, trong và sau hành động

Một phản hồi tốt bắt đầu trước lúc kết quả xuất hiện. Nếu người chơi không biết chi phí hoặc điều kiện quan trọng, một lời giải thích chính xác sau thất bại vẫn có thể đến quá muộn để họ đưa ra quyết định có thông tin.

### Trước hành động: cho phép dự đoán có căn cứ

Các dữ kiện nên được truyền đạt theo phạm vi trò chơi:

- Đối tượng nào đang được tác động.
- Điều kiện cơ bản để thực hiện hành động.
- Chi phí chắc chắn phát sinh và thời điểm tính chi phí.
- Điều kiện hoàn thành mục tiêu, nếu đó là luật công khai.
- Những phần bất định mà người chơi được phép biết trước.

Không phải game nào cũng phải đưa ra đáp án. Một câu đố có thể giấu cách mở cửa nhưng vẫn cần nhất quán về phản hồi: chìa đã được dùng chưa, cửa có nhận tương tác không, vật phẩm có bị mất không. **Giấu lời giải** khác với **giấu việc hệ thống vừa làm gì với dữ liệu của người chơi**.

Nút “Đi tới trạm” dễ khiến người chơi tưởng rằng đến nơi là tự giao vật phẩm. Nếu game yêu cầu hành động giao riêng, hãy thể hiện mục tiêu “Mang hộp tới trạm 3 rồi chọn Giao hộp” và cho thấy nút đó khi phù hợp. Đây là vấn đề hợp đồng điều khiển, không chỉ là vấn đề viết thông báo thua.

### Trong hành động: phân biệt đang chờ với đã thành công

Với một thao tác tức thời ở máy cục bộ, kết quả có thể được cập nhật trong cùng một lượt xử lý. Với hành động dài hoặc kết quả cần nơi khác xác nhận, cần phân biệt:

1. Đã nhận thao tác.
2. Đang thực hiện hoặc đang chờ kết quả.
3. Đã xác nhận thành công, thất bại hoặc bị từ chối.

Hiệu ứng nhấn nút chỉ chứng minh nút nhận đầu vào. Không nên dùng nó như bằng chứng phần thưởng đã được cấp. Nếu phát trước một chuyển động nhằm làm điều khiển đáp ứng nhanh, thiết kế phải có cách biểu thị hoặc sửa lại khi kết quả có thẩm quyền khác với dự đoán. Bài này dùng nguyên mẫu cục bộ, không triển khai cơ chế dự đoán mạng.

### Sau hành động: ghép bốn mảnh thông tin

Một mẫu làm việc hữu ích là:

**Kết quả quan sát được → điều kiện hoặc lý do → thay đổi còn hiệu lực → bước có thể làm tiếp.**

Không nhất thiết viết đủ bốn mảnh thành một câu dài. Có thể phân chia cho thế giới, HUD, thông báo và nhật ký:

| Mảnh thông tin | Kênh phù hợp trong nguyên mẫu giao hộp |
| --- | --- |
| Vị trí mới | Dấu vị trí trên đường và số ô hiện tại |
| Chi phí | Nhãn hành động “−1 pin” và bộ đếm trước/sau |
| Lệnh bị từ chối vì sai vị trí | Thông báo ngắn nêu cần đứng ở trạm 3 |
| Mục tiêu đã đạt | Dòng “Đã giao”, trạng thái thắng và hộp ở trạm |
| Lý do kết thúc | Thông báo kết quả giữ lại tới khi người chơi bắt đầu lại |
| Xem lại chuỗi đã dùng pin | Nhật ký có thứ tự, không tự biến mất |

Ví dụ ngắn nhưng đủ nghĩa:

- **Thiếu điều kiện:** “Chưa giao: cần đứng ở trạm 3. Pin và vị trí không đổi.”
- **Hành động đã xảy ra:** “Đã đi từ ô 1 tới ô 2, dùng 1 pin; còn 2 pin.”
- **Thắng:** “Đã giao hộp tại trạm 3. Mục tiêu hoàn tất; pin còn 0.”
- **Thua:** “Hết pin khi hộp chưa giao. Ô cuối: 2; hộp vẫn đang mang. Chọn Bắt đầu lại để thử tuyến khác.”

Một câu “Thử lại nhé” chỉ nói hành động tiếp theo, chưa thay thế lý do thất bại. Ngược lại, một mã nội bộ như `ENERGY_EMPTY` hữu ích trong log kỹ thuật nhưng cần được diễn đạt theo từ vựng người chơi đã học.

### Khi nhiều điều kiện cùng đúng

Một sự kiện có thể vừa dùng pin cuối vừa hoàn tất nhiệm vụ. Không để giao diện tự chọn thông báo dựa trên thứ tự callback của thanh pin và bảng nhiệm vụ.

Phải chốt thứ tự ở luật. Trong ví dụ của bài:

1. Xác minh lệnh hợp lệ.
2. Áp dụng hành động và trừ 1 pin.
3. Nếu hộp đã giao thì thắng.
4. Nếu chưa giao và pin bằng 0 thì thua.
5. Nếu không thuộc hai trường hợp trên thì tiếp tục.

Do đó, giao hộp bằng pin cuối là thắng. Theo cùng luật, nếu một ca kiểm tra đặt nhân vật ở ô 2, đang mang hộp và chỉ còn 1 pin, đi tới trạm bằng pin cuối vẫn thua vì chưa giao. Ca trạng thái này kiểm tra ranh giới của luật, không phải một tuyến được khẳng định là đạt tới từ cấu hình khởi đầu 5 pin. Hai kết quả khác nhau do điều kiện đã công bố, không do trò chơi “ưu ái” một hiệu ứng nào.

## 3. Phản hồi phải dễ nhận ra mà không làm mất ngữ cảnh

### Ưu tiên thông tin theo quyết định kế tiếp

Không phải mọi thay đổi đều cần một hộp thoại. Có thể chia thông tin thành ba lớp:

| Lớp | Mục đích | Ví dụ |
| --- | --- | --- |
| Tức thời | Nhận ra hệ thống có phản hồi | Nút có trạng thái nhấn, nhân vật bước tới ô mới |
| Tác vụ | Hiểu điều kiện và tiến độ | Pin còn lại, hộp đang mang, lý do chưa được giao |
| Tổng kết | Học từ cả chuỗi và chọn lần thử tiếp | Điều kiện kết thúc, nhật ký dùng pin, tuyến đã đi |

Nếu mọi lần giảm 1 pin đều bật hộp thoại che đường đi, người chơi có thể hiểu luật nhưng mất nhịp chơi. Nếu chỉ có âm thanh rất ngắn, họ có thể nhận ra “có chuyện xảy ra” mà không biết chuyện gì. Mức chi tiết phải hợp với tần suất sự kiện, thời gian người chơi có thể dành để đọc và tầm quan trọng của quyết định.

Không dùng một ngưỡng thời gian thông báo cố định cho mọi game. Với game theo lượt, thông báo kết quả có thể giữ tới hành động sau. Với game thời gian thực, thông tin cần thiết có thể xuất hiện tại điểm tác động rồi được lưu để xem lại khi an toàn. Hãy kiểm tra trên thiết bị và tình huống chơi đại diện.

### Đa kênh không chỉ là nhiều hiệu ứng

Âm thanh, chuyển động, chữ và hình dạng phải cùng diễn đạt một ý nghĩa, không chỉ làm màn hình “có cảm giác”. Nếu thanh pin chuyển đỏ còn câu thông báo nói “Đã hoàn tất” trong một tình huống thua, thêm tiếng chuông không giải quyết được mâu thuẫn.

Các hướng dẫn XAG 103 của Microsoft đặt trọng tâm vào việc không để thông tin quan trọng phụ thuộc vào một kênh cảm nhận. Trong thực hành:

- Nếu màu biểu thị trạng thái, bổ sung nhãn hoặc ký hiệu có nghĩa rõ.
- Nếu tiếng báo biểu thị một sự kiện quan trọng, có thông tin tương ứng cho người không nghe được.
- Nếu toàn bộ trạng thái chỉ có ở hình ảnh, cần thiết kế cách tiếp cận không chỉ dựa vào thị giác cho nhóm người chơi mục tiêu.
- Rung có thể hỗ trợ, nhưng không mặc định thiết bị nào cũng có hoặc ai cũng bật.

Bản HTML ở dưới dùng chữ thật, nút gốc của trình duyệt và một vùng `role="status"` cho thông báo động. Đây là nền để thử với công nghệ hỗ trợ, **không phải chứng nhận rằng nguyên mẫu đã tiếp cận đầy đủ**. Cần kiểm thử thực tế với trình đọc màn hình, bàn phím, kích thước chữ và người chơi phù hợp. Đổi màu đỏ sang xanh không tự làm một trải nghiệm tiếp cận được.

### Cho phép xem lại điều đã biết

Người chơi có thể bỏ lỡ một thông báo do đang nhìn vị trí khác hoặc vừa quay lại sau khi bị gián đoạn. Bảng mục tiêu hiện tại và lịch sử kết quả giúp họ trở về ngữ cảnh mà không bắt đầu lại chỉ để đọc luật. XAG 109 nhấn mạnh khả năng xem lại mục tiêu và tiến độ; trong ví dụ này, luật luôn hiện và nhật ký giữ chuỗi hành động của ván hiện tại.

Nhật ký dành cho người chơi khác với log gỡ lỗi:

- Người chơi cần “Đã nhặt hộp ở ô 1; còn 3 pin”.
- Người phát triển còn cần mã ván, thứ tự lệnh, trạng thái trước/sau và mã điều kiện.
- Hai nơi nên dùng chung sự kiện nguồn, nhưng không bắt người chơi đọc toàn bộ dữ liệu kỹ thuật.

## 4. Để luật cung cấp lý do, để trình bày lựa chọn cách diễn đạt

Một lỗi kiến trúc thường gặp là mỗi phần tự suy nguyên nhân từ trạng thái hiện tại:

- HUD thấy pin bằng 0 nên báo thua.
- Mục tiêu thấy `delivered = true` nên báo thắng.
- Âm thanh nghe callback nhặt đồ nên phát tiếng thưởng, dù lệnh đã bị từ chối trước đó.

Nếu các phần xử lý vào những thời điểm khác nhau, người chơi có thể nhận nhiều câu chuyện trái nhau về cùng một hành động.

Một cấu trúc rõ hơn là để **lõi luật tạo một sự kiện kết quả**, chứa dữ kiện cần trình bày. Giao diện không quyết định lại luật. Nó chọn thông điệp, biểu tượng, âm lượng hoặc độ dài diễn giải cho sự kiện đó.

```mermaid
flowchart LR
    A["Ý định của người chơi"] --> B["Xác minh điều kiện lệnh"]
    B -->|"Không hợp lệ"| C["Tạo lý do từ chối; giữ trạng thái"]
    B -->|"Hợp lệ"| D["Áp dụng chi phí và hệ quả"]
    D --> E["Chốt kết quả theo ưu tiên luật"]
    C --> F["Sự kiện có dữ kiện trước và sau"]
    E --> F
    F --> G["Cập nhật thế giới và HUD"]
    F --> H["Thông báo ngắn"]
    F --> I["Nhật ký xem lại"]
    H --> A
    G --> A
```

Một sự kiện minh họa có thể gồm:

```json
{
  "round": 2,
  "order": 5,
  "action": "deliver",
  "accepted": true,
  "reason": "DELIVERED",
  "before": { "position": 3, "energy": 1, "carrying": true },
  "after": { "position": 3, "energy": 0, "carrying": false },
  "outcome": "won"
}
```

Dữ kiện này cho phép giải thích vì sao pin bằng 0 nhưng vẫn thắng. Nếu chỉ truyền `outcome: "won"`, giao diện không đủ thông tin để nêu chi phí hoặc điều kiện đã thỏa.

Trong game dùng engine, signals hoặc một cơ chế sự kiện khác có thể nối lõi luật với giao diện và âm thanh. Tài liệu signals của Godot minh họa cách một phần phản ứng khi phần khác phát sự kiện. Cơ chế kết nối không tự bảo đảm đúng nghĩa: vẫn phải quyết định ai có quyền phát kết quả cuối và dữ liệu nào đi cùng.

### Bảo vệ ngữ cảnh khi phản hồi tới muộn

Giả sử hoạt ảnh của ván 2 kết thúc sau khi người chơi đã bắt đầu ván 3. Callback không được sửa kết quả của ván 3 hoặc phát lại phần thưởng cũ. Cách xử lý phụ thuộc kiến trúc, nhưng hợp đồng nên xác định:

- Kết quả thuộc ván và hành động nào.
- Phần nào chỉ là trình bày, không được thay số dư hay kết quả.
- Phản hồi cũ cần bỏ qua, hủy hay đưa vào lịch sử tương ứng.
- Một sự kiện được phép trình bày mấy lần trong mỗi kênh.

Nguyên mẫu dưới đây cố ý không có callback bất đồng bộ, lưu mạng hoặc animation kết thúc. Mã ván và thứ tự lệnh dùng để đọc dấu vết, không phải một cơ chế đồng bộ mạng hoàn chỉnh. Khi mở rộng, cần kiểm thử riêng việc phản hồi tới muộn thay vì tin rằng thêm một trường `round` đã giải quyết mọi trường hợp.

## 5. Ví dụ hoàn chỉnh: phản hồi có nguyên nhân trong “Giao hộp cuối pin”

### 5.1. Bối cảnh và luật của bản thử

Người chơi ở trên đường gồm bốn ô đánh số 0, 1, 2, 3. Một hộp ở ô 1, trạm nhận ở ô 3. Mục tiêu là nhặt hộp, tới trạm rồi giao hộp bằng một hành động riêng.

Đây là nguyên mẫu dạy học tự xây dựng. Không có ngẫu nhiên, thời gian thực, mạng hay vật phẩm trả phí. Mục đích là so sánh **thông báo chỉ nêu kết quả** với **thông báo có chuỗi nguyên nhân** trên cùng một bộ luật, không kết luận phương án nào được mọi người ưa thích.

| Thành phần | Quy ước |
| --- | --- |
| Khởi đầu | Ô 0, pin 5, chưa mang hộp, hộp còn ở ô 1 |
| Đi trái/phải | Di chuyển 1 ô trong khoảng 0–3; mỗi lần hợp lệ mất 1 pin |
| Nhặt | Chỉ ở ô 1 khi hộp còn đó; mất 1 pin; chuyển hộp sang trạng thái đang mang |
| Giao | Chỉ ở ô 3 khi đang mang hộp; mất 1 pin; hoàn thành mục tiêu |
| Lệnh bị từ chối | Không đổi vị trí, pin, vật phẩm hay kết quả ván |
| Thắng | Giao hộp được chấp nhận, kể cả dùng pin cuối |
| Thua | Sau một hành động hợp lệ, pin bằng 0 mà chưa giao hộp |
| Sau kết thúc | Không thực hiện hành động game; có thể đọc lại nhật ký hoặc bắt đầu ván mới |

Nhặt và giao cũng tốn pin. Vì vậy, đi thẳng từ 0 tới 3 mà không nhặt không phải một tuyến thắng. Một tuyến thắng dùng đủ 5 pin là:

`Đi phải → Nhặt hộp → Đi phải → Đi phải → Giao hộp`.

### 5.2. Bản HTML tự chứa

Lưu đoạn dưới thành một tệp HTML để tự chạy bằng trình duyệt. Không cần cài thư viện. Người học có thể dùng Tab và Enter/Space với các nút; không phải nhớ phím tắt riêng. Đường đi và trạng thái được ghi bằng chữ thay vì chỉ dựa vào màu hoặc hình minh họa.

```html
<!doctype html>
<html lang="vi">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Giao hộp cuối pin</title>
<style>
  body { font: 1.1rem/1.55 system-ui, sans-serif; max-width: 50rem;
         margin: 2rem auto; padding: 0 1rem; }
  button, select { font: inherit; padding: .55rem .8rem; margin: .25rem; }
  button:focus-visible, select:focus-visible { outline: .2rem solid #245bc1; }
  #state { border: 2px solid #555; padding: .7rem; }
  #message { min-height: 4rem; border-left: .3rem solid #555; padding: .7rem; }
  #history { padding-left: 1.7rem; }
  #history li { margin-block: .6rem; }
</style>
<h1>Giao hộp cuối pin</h1>
<p>Đường: ô 0 → ô 1 có hộp → ô 2 → ô 3 là trạm.</p>
<p>Nhặt hộp tại ô 1, tới ô 3 rồi chọn Giao hộp. Mỗi hành động hợp lệ
   tốn 1 pin, kể cả Nhặt và Giao. Lệnh bị từ chối không tốn pin.
   Giao thành công bằng pin cuối vẫn thắng; hết pin trước khi giao thì thua.</p>
<p id="state"></p>
<div aria-label="Hành động">
  <button type="button" data-action="left">Đi trái: −1 pin</button>
  <button type="button" data-action="right">Đi phải: −1 pin</button>
  <button type="button" data-action="pick">Nhặt hộp: −1 pin</button>
  <button type="button" data-action="deliver">Giao hộp: −1 pin</button>
</div>
<p>
  <label for="mode">Cách diễn đạt thông báo: </label>
  <select id="mode">
    <option value="explained">Có lý do và hệ quả</option>
    <option value="brief">Chỉ kết quả, để đối chiếu</option>
  </select>
</p>
<div id="message" role="status" aria-atomic="true"></div>
<button id="restart" type="button">Bắt đầu lại</button>
<h2>Nhật ký ván hiện tại</h2>
<p>Nhật ký luôn giữ bản có giải thích, dù thông báo đang ở chế độ ngắn.</p>
<ol id="history"></ol>
<script>
"use strict";

const LABEL = Object.freeze({
  left: "Đi trái", right: "Đi phải", pick: "Nhặt hộp", deliver: "Giao hộp"
});

function initial() {
  return { position: 0, energy: 5, carrying: false,
           boxAtOne: true, delivered: false, phase: "playing" };
}

function step(state, action, round, order) {
  const before = { ...state };
  let reason = "";
  if (state.phase !== "playing") reason = "ROUND_FINISHED";
  else if (!Object.hasOwn(LABEL, action)) reason = "UNKNOWN_ACTION";
  else if (action === "left" && state.position === 0) reason = "LEFT_EDGE";
  else if (action === "right" && state.position === 3) reason = "RIGHT_EDGE";
  else if (action === "pick" && state.position !== 1) reason = "NOT_AT_BOX";
  else if (action === "pick" && !state.boxAtOne) reason = "BOX_ALREADY_PICKED";
  else if (action === "deliver" && state.position !== 3) reason = "NOT_AT_STATION";
  else if (action === "deliver" && !state.carrying) reason = "NO_BOX";

  if (reason) {
    return { state, event: { round, order, action, accepted: false,
      reason, before, after: { ...state }, outcome: state.phase } };
  }

  const next = { ...state, energy: state.energy - 1 };
  if (action === "left") next.position -= 1;
  if (action === "right") next.position += 1;
  if (action === "pick") {
    next.boxAtOne = false;
    next.carrying = true;
  }
  if (action === "deliver") {
    next.carrying = false;
    next.delivered = true;
  }

  if (next.delivered) {
    next.phase = "won";
    reason = "DELIVERED";
  } else if (next.energy === 0) {
    next.phase = "lost";
    reason = "ENERGY_EMPTY";
  } else {
    next.phase = "playing";
    reason = action === "pick" ? "BOX_PICKED" : "MOVED";
  }
  return { state: next, event: { round, order, action, accepted: true,
    reason, before, after: { ...next }, outcome: next.phase } };
}

function explain(event) {
  const { before, after, action, accepted, reason } = event;
  const name = Object.hasOwn(LABEL, action)
    ? LABEL[action] : "Hành động không có trong luật";
  if (!accepted) {
    const why = {
      ROUND_FINISHED: "Ván đã kết thúc. Chọn Bắt đầu lại nếu muốn chơi ván mới.",
      UNKNOWN_ACTION: "Lệnh không thuộc tập hành động của bản thử.",
      LEFT_EDGE: "Đang ở ô 0 nên không thể đi trái ra ngoài đường.",
      RIGHT_EDGE: "Đang ở ô 3 nên không thể đi phải ra ngoài đường.",
      NOT_AT_BOX: "Cần đứng ở ô 1 để nhặt hộp.",
      BOX_ALREADY_PICKED: "Hộp ở ô 1 đã được nhặt; không có hộp thứ hai.",
      NOT_AT_STATION: "Cần đứng ở trạm ô 3 để giao hộp.",
      NO_BOX: "Chưa mang hộp nên chưa thể giao. Hộp bắt đầu ở ô 1."
    };
    return name + " không được thực hiện. " + why[reason] +
      " Pin, vị trí và vật phẩm không đổi.";
  }

  let fact;
  if (action === "left" || action === "right") {
    fact = "Đã đi từ ô " + before.position + " tới ô " + after.position + ".";
  } else if (action === "pick") {
    fact = "Đã nhặt hộp ở ô 1; hộp chuyển sang trạng thái đang mang.";
  } else {
    fact = "Đã giao hộp tại trạm ô 3; bạn không còn mang hộp.";
  }
  const cost = " Dùng 1 pin (" + before.energy + " → " + after.energy + ").";
  if (reason === "DELIVERED") {
    return fact + cost + " THẮNG: hộp đã được giao. " +
      "Ưu tiên hoàn tất mục tiêu, kể cả khi pin còn 0.";
  }
  if (reason === "ENERGY_EMPTY") {
    return fact + cost + " THUA: không còn pin và hộp chưa được giao. " +
      (after.carrying ? "Hộp vẫn đang mang. " : "Bạn chưa mang hộp. ") +
      "Ván dừng ở ô " + after.position + ". Có thể xem nhật ký và bắt đầu lại.";
  }
  return fact + cost + (after.carrying
    ? " Hãy tới ô 3 rồi dùng Giao hộp; thao tác giao cũng cần 1 pin."
    : " Hãy nhặt hộp ở ô 1 trước khi tới trạm nhận.");
}

function brief(event) {
  if (!event.accepted) return "Không thực hiện.";
  if (event.outcome === "won") return "Thắng.";
  if (event.outcome === "lost") return "Thua.";
  return "Đã thực hiện.";
}

// Giao diện chỉ dùng kết quả; không tự đánh giá lại điều kiện thắng/thua.
let state = initial();
let round = 1;
let order = 0;
let latest = null;
const stateView = document.querySelector("#state");
const message = document.querySelector("#message");
const history = document.querySelector("#history");
const mode = document.querySelector("#mode");
const phaseName = { playing: "Đang chơi", won: "Thắng", lost: "Thua" };

function renderState() {
  const box = state.delivered ? "đã giao tại trạm"
    : state.carrying ? "đang mang" : "còn ở ô 1";
  stateView.textContent = "Ván " + round + ". " + phaseName[state.phase] +
    ". Vị trí: ô " + state.position + ". Pin: " + state.energy +
    "/5. Hộp: " + box + ".";
}

function renderMessage() {
  message.textContent = latest
    ? (mode.value === "brief" ? brief(latest) : explain(latest))
    : "Bắt đầu ở ô 0 với 5 pin. Mục tiêu: nhặt hộp và giao ở trạm ô 3.";
}

function dispatch(action) {
  const result = step(state, action, round, ++order);
  state = result.state;
  latest = result.event;
  renderState();
  renderMessage();
  const item = document.createElement("li");
  item.textContent = "Ván " + round + ", lệnh " + order + ": " + explain(latest);
  history.append(item);
}

for (const button of document.querySelectorAll("[data-action]")) {
  button.addEventListener("click", () => dispatch(button.dataset.action));
}
mode.addEventListener("change", renderMessage);
document.querySelector("#restart").addEventListener("click", () => {
  round += 1;
  order = 0;
  state = initial();
  latest = null;
  history.replaceChildren();
  renderState();
  renderMessage();
});
renderState();
renderMessage();
</script>
</html>
```

Các nút vẫn có thể nhận yêu cầu sau kết thúc. Khi đó lõi trả lý do `ROUND_FINISHED`, không sửa dữ liệu game. Đây là lựa chọn để bản thử cho thấy cả trường hợp lệnh không được thực hiện. Trong một sản phẩm khác, có thể vô hiệu hóa hoặc ẩn hành động, nhưng vẫn cần cho người chơi biết ván đã chốt và cách bắt đầu lại; chỉ làm nút xám mà không có ngữ cảnh là chưa đủ.

Vùng `role="status"` dành cho cập nhật thông báo, không tự chuyển focus mỗi khi đổi chữ. Tốc độ đọc và cách xử lý chuỗi cập nhật còn phụ thuộc trình duyệt cùng công nghệ hỗ trợ. Nhật ký không nằm trong live region để tránh đọc cả lịch sử mỗi lần thêm dòng; nó vẫn có thể được đọc lại theo điều hướng thông thường.

### 5.3. Dấu vết để tự đối chiếu

**Tuyến thắng bằng pin cuối:**

| Lệnh | Vị trí sau | Pin sau | Hộp sau | Kết quả |
| --- | ---: | ---: | --- | --- |
| Đi phải | 1 | 4 | Ở ô 1 | Tiếp tục |
| Nhặt | 1 | 3 | Đang mang | Tiếp tục |
| Đi phải | 2 | 2 | Đang mang | Tiếp tục |
| Đi phải | 3 | 1 | Đang mang | Tiếp tục, chưa giao |
| Giao | 3 | 0 | Đã giao | Thắng |

Thông báo cuối phải nối việc giao đã xác nhận với điều kiện thắng. Nó không được chỉ nói “Còn 0 pin” hoặc phát tiếng thua từ thanh pin.

**Tuyến thua do dùng pin cho đoạn đi vòng:**

| Lệnh | Vị trí sau | Pin sau | Hộp sau | Kết quả |
| --- | ---: | ---: | --- | --- |
| Đi phải | 1 | 4 | Ở ô 1 | Tiếp tục |
| Nhặt | 1 | 3 | Đang mang | Tiếp tục |
| Đi trái | 0 | 2 | Đang mang | Tiếp tục |
| Đi phải | 1 | 1 | Đang mang | Tiếp tục |
| Đi phải | 2 | 0 | Đang mang | Thua vì hết pin trước khi giao |

Thông báo không gọi lần đi phải cuối là “đầu vào sai”. Đó là lệnh hợp lệ, có di chuyển và có chi phí. Lý do ván thua là điều kiện cuối bước. Người chơi có thể dùng nhật ký để nhận ra đoạn đi vòng đã tiêu pin, nhưng hệ thống không được tự khẳng định họ đi vòng vì thiếu kỹ năng.

**Lệnh bị từ chối:** ở trạng thái đầu, chọn Giao hộp. Kết quả vẫn là ô 0, pin 5, hộp ở ô 1, đang chơi. Nguyên nhân được báo là chưa đứng ở trạm 3, theo thứ tự kiểm tra hiện tại. Sau đó, ở trạm nhưng không mang hộp, lý do phải là thiếu hộp. Không liệt kê mọi điều kiện thất bại nếu điều đó làm câu ngắn quá tải; lời giải thích chi tiết hoặc mục luật có thể cung cấp phần còn lại.

### 5.4. Vì sao chọn cấu trúc này?

1. **Luật và thông báo cùng dựa vào một kết quả.** `step` chốt `reason` và `outcome`; `explain` không tính lại thắng/thua từ các widget đang hiển thị.
2. **Từ chối được tách khỏi hậu quả của hành động hợp lệ.** Điều này ngăn việc báo một lệnh bị chặn như thể người chơi đã mất pin hoặc thua.
3. **Chi phí xuất hiện trước và sau quyết định.** Nhãn nút giúp dự đoán; thông báo và trạng thái giúp kiểm tra việc tính chi phí có đúng hay không.
4. **Bản ngắn chỉ thay cách trình bày.** Chuyển chế độ không chạy lại lệnh, không tính lại phần thưởng và không đổi pin. Có thể đối chiếu mức thông tin mà không đổi luật.
5. **Thông tin bền hơn hiệu ứng.** Người chơi có thể đọc lại cả mục tiêu lẫn chuỗi hành động. Không cần nhớ một câu chỉ lóe lên tại thời điểm thua.

Mẫu này không có nhân vật đồ họa, hiệu ứng âm thanh, trình đọc màn hình tích hợp, lưu tiến độ hoặc hỗ trợ mạng. Nó chứng minh một luồng dữ liệu và thông báo có thể chạy được. Không suy ra rằng giao diện này phù hợp cho mọi game hoặc đã được người chơi xác nhận là dễ hiểu.

## 6. Kiểm tra người chơi có học được nguyên nhân không

### Tách kiểm tra luật khỏi kiểm tra hiểu

Có hai loại câu hỏi, cần hai loại bằng chứng khác nhau:

| Cần kiểm tra | Bằng chứng phù hợp | Không đủ để kết luận |
| --- | --- | --- |
| Pin và kết quả được tính đúng | Kiểm thử đầu vào, dấu vết trạng thái và bất biến | Một người nói game “có vẻ ổn” |
| Thông báo nói đúng nguyên nhân luật | So sánh `reason`, trạng thái và câu xuất ra cho từng ca | Chỉ kiểm tra không có lỗi JavaScript |
| Người chơi nhận ra hành động đã xảy ra | Quan sát, hỏi lại sự kiện vừa xảy ra | Có tiếng báo hoặc hiệu ứng đẹp |
| Người chơi hiểu cách thay đổi lần thử sau | Yêu cầu dự đoán một ca mới rồi quan sát | Họ thuộc lòng câu thông báo vừa đọc |
| Phản hồi hỗ trợ các cách cảm nhận mục tiêu | Thử không âm thanh, bàn phím, công nghệ hỗ trợ và người chơi phù hợp | Mô phỏng màu hoặc gắn một thuộc tính ARIA đơn lẻ |

Một thử nghiệm nhỏ cho bản mẫu:

1. Cho người thử đọc luật và chơi một ván, không giải thích thêm trong lúc họ quyết định.
2. Khi lệnh bị từ chối, hỏi sau đó: “Theo bạn, vị trí và pin có đổi không? Vì sao?”
3. Khi đến trạm còn 1 pin, yêu cầu họ dự đoán kết quả của Giao hộp.
4. Sau ván thua do đi vòng, hỏi “Điều gì làm ván kết thúc?” và “Nếu chơi lại bạn sẽ đổi điều gì?”
5. Cho một ca khác, chẳng hạn tới trạm mà chưa mang hộp, để phân biệt việc hiểu luật với việc nhớ đúng một tuyến.

Câu hỏi nên trung tính. “Bạn có thấy thông báo giải thích rất rõ không?” đã gợi sẵn đánh giá. Một người nói “thua vì tôi dở” cũng chưa chỉ ra họ hiểu pin đã mất ở đâu. Có thể hỏi tiếp “Bạn chỉ vào thay đổi nào trong ván vừa rồi giúp mình được không?”

### Ghi dữ liệu mà không suy quá mức

Một bảng quan sát có thể gồm:

| Phiên thử | Ca đã gặp | Người thử giải thích thế nào | Hành động tiếp theo | Diễn giải cần kiểm chứng |
| --- | --- | --- | --- | --- |
| T01 | Giao ở ô 0 bị từ chối | “Mất pin vì bấm sai” | Bắt đầu lại dù pin còn 5 | Có thể chưa nhìn bộ đếm hoặc chữ “không đổi” chưa nổi bật |
| T02 | Giao bằng pin cuối | “Đủ hộp và đúng trạm thì thắng” | Dự đoán đúng ca tương tự | Có bằng chứng hiểu ưu tiên luật trong phạm vi ca đã thử |
| T03 | Đến trạm không có hộp | “Chắc phải chờ thêm” | Tiếp tục bấm Giao | Có thể chưa hiểu bước nhặt hoặc trạng thái hộp chưa rõ |

Đây là ví dụ ghi chép giả định, không phải kết quả nghiên cứu thực. Đừng biến ba dòng này thành tỷ lệ thành công của sản phẩm.

Nếu muốn so sánh bản ngắn và bản giải thích, cần tính đến hiệu ứng học: người chơi đã đọc bản giải thích có thể hiểu bản ngắn dễ hơn ở lượt sau. Có thể dùng nhóm khác nhau hoặc đổi thứ tự với các ca tương đương, đồng thời ghi rõ giới hạn mẫu. Dấu vết `order` chỉ chứng minh thứ tự lệnh trong mô phỏng; nó không tự chứng minh thông báo là nguyên nhân duy nhất khiến hành vi thay đổi.

### Một ma trận hồi quy tối thiểu

Các ca sau đều cần đối chiếu **trạng thái** và **câu thông báo**, không chỉ một trong hai:

- Đi ra ngoài biên ở ô 0: không đổi dữ liệu, không dùng từ “đã đi”.
- Nhặt ở ô khác 1: không mất pin, nêu đúng vị trí nhặt.
- Nhặt lại hộp đã nhặt: không tạo hộp thứ hai hoặc trừ pin.
- Giao ở ô 3 khi không mang: không thắng, không nói đã giao.
- Giao bằng pin cuối: thắng và giữ pin 0, không đồng thời báo thua.
- Hết pin sau di chuyển hợp lệ: vị trí mới đã có hiệu lực; thông báo không giả vờ rằng bước đó bị hủy.
- Gửi lệnh sau kết thúc: không thay pin, vật phẩm hoặc kết quả đã chốt.
- Đổi chế độ diễn đạt: chỉ đổi câu thông báo, không tạo sự kiện hành động mới.
- Bắt đầu lại: xóa lịch sử ván cũ khỏi khu vực ván hiện tại, về pin 5 và ô 0.

## Lỗi thường gặp và cách sửa

| Cách làm | Hệ quả đối với việc hiểu luật | Cách sửa cụ thể |
| --- | --- | --- |
| Dùng chung “Thất bại” cho lệnh không hợp lệ và thua ván | Người chơi tưởng thao tác bị chặn đã tiêu tài nguyên hoặc làm kết thúc ván | Tách “Không thực hiện” và kết quả ván; ghi rõ dữ liệu nào không đổi |
| Chỉ hiện số dư mới, không gắn với sự kiện | Không biết thay đổi do hành động vừa làm hay cơ chế khác | Gắn chi phí hoặc thưởng với hành động đã xác nhận, giữ dấu vết khi có nhiều nguồn |
| Thanh pin tự báo thua còn bảng mục tiêu tự báo thắng | Hai kênh diễn đạt hai luật ưu tiên khác nhau | Một nơi chốt kết quả cuối; các kênh đọc cùng sự kiện |
| Gọi mọi thất bại là “phản ứng quá chậm” | Đổ lỗi sai khi nguyên nhân thật là thiếu vật phẩm, input bị từ chối hoặc luật khác | Dùng mã nguyên nhân từ logic và dữ kiện trước/sau; chỉ kết luận về thời gian nếu luật và dữ liệu thực sự cho phép |
| Hiệu ứng thưởng tự tăng tài nguyên khi kết thúc | Hủy, lặp hoặc tới muộn callback làm thay kết quả game | Cập nhật tài nguyên trong luật; hiệu ứng chỉ trình bày sự kiện đã có |
| Thông báo đúng nhưng biến mất trước khi đọc hoặc chỉ có màu | Người chơi bỏ lỡ lý do rồi phải đoán | Giữ trạng thái có nhãn, cho xem lại và thiết kế kênh thay thế phù hợp |
| Sau khi thua, một câu gợi ý tiết lộ toàn bộ lời giải | Mất chủ đích khám phá, dù lỗi chỉ là thiếu thông tin về chi phí | Nêu hệ quả và điều kiện công khai; đặt lời giải sâu hơn vào gợi ý tùy chọn |

Không sửa mọi vấn đề bằng cách tăng độ dài văn bản. Nếu trạng thái hộp khó nhìn, làm rõ trạng thái có thể hữu ích hơn viết một đoạn giải thích dài sau mỗi lần bấm. Nếu luật tự mâu thuẫn, cần sửa luật hoặc thứ tự xử lý trước khi biên tập câu chữ.

## Bài thực hành

### Bài 1. Phân biệt từ chối, tiến độ và kết thúc

Dùng luật “Giao hộp cuối pin”. Bắt đầu từ trạng thái đầu và thực hiện lần lượt:

`Giao → Đi phải → Nhặt → Nhặt → Đi phải → Đi phải → Giao → Đi trái`.

Lập bảng sau mỗi lệnh gồm vị trí, pin, trạng thái hộp, loại sự kiện và kết quả ván. Viết một thông báo cho lần Nhặt thứ hai và một thông báo cho Giao thành công. Không tự bỏ qua lệnh bị từ chối trong bảng.

### Bài 2. Sửa một phản hồi có dữ kiện nhưng sai nguyên nhân

Trong một game giả định khác, người chơi ở trạm, mang 2 kiện hàng, có 1 lượt. Luật công khai: Giao hợp lệ chuyển cả 2 kiện vào kho, tốn 1 lượt; nếu đủ 2 kiện thì thắng trước khi xét hết lượt. Kết quả đã ghi: kiện đang mang 0, kho 2, lượt 0, ván thắng.

Giao diện hiện “Hết lượt. Bạn cần di chuyển nhanh hơn!” và phát âm thanh thắng. Hãy:

1. Nêu ít nhất ba điểm mâu thuẫn hoặc không có căn cứ.
2. Viết thông báo ngắn chính xác.
3. Đề xuất dữ kiện sự kiện đủ để HUD và âm thanh không tự đánh giá lại luật.

### Bài 3. Xác định điều một thử nghiệm chưa chứng minh

Bản A chỉ hiện “Thua”. Bản B hiện số pin còn lại, lý do hết pin và lịch sử hành động. Có 6 người thử A trước rồi B sau trên cùng một đường đi. 2 người giải thích đúng lý do sau A, 5 người giải thích đúng sau B. Không có nhóm khác và chưa ghi việc người hướng dẫn can thiệp.

Viết một kết luận trong phạm vi dữ liệu, hai yếu tố có thể gây nhiễu và một thiết kế thử tiếp để kiểm tra khả năng hiểu trong tình huống mới. Không kết luận B tăng khả năng hiểu một tỷ lệ nhân quả đã xác lập.

### Bài 4. Bàn giao phản hồi khi người chơi bắt đầu ván mới

Một nguyên mẫu vườn theo lượt có mục tiêu thu hoạch khi đủ **3 mầm**. Một lần Tưới hợp lệ dùng 1 nước và tạo 1 mầm; đủ mầm chưa tự kết thúc, phải chọn Thu hoạch riêng. Thu hoạch khi chưa đủ 3 mầm bị từ chối, không mất nước. Các kết quả dưới đây đã được lõi luật xác minh; callback chỉ cập nhật **bản trình bày**, không được cấp thêm mầm hoặc trừ nước lần nữa.

Ván hiện tại là **12**, bảng trình bày ban đầu có **4 nước, 0/3 mầm, đang chơi**, chưa hiển thị sự kiện nào. Quy ước bản thử: chỉ trình bày sự kiện của ván hiện tại với `order` lớn hơn thứ tự đã xử lý; mỗi cặp `(round, order)` chỉ được thông báo một lần. Gặp sự kiện cũ hoặc trùng thì giữ bảng và câu thông báo hiện tại. Thứ tự đầu vào:

| Callback | Ván / thứ tự | Kết quả đã xác nhận |
| --- | --- | --- |
| A | 11 / 7 | Thu hoạch được chấp nhận, nước 2 → 2, mầm 3 → 3, ván 11 thắng |
| B | 12 / 1 | Tưới được chấp nhận, nước 4 → 3, mầm 0 → 1, tiếp tục |
| C | 12 / 1 | Bản sao nguyên vẹn của B |
| D | 12 / 2 | Thu hoạch bị từ chối vì mới có 1/3 mầm; nước 3 → 3, mầm 1 → 1, tiếp tục |

Lập bảng sau mỗi callback gồm xử lý hay bỏ qua, thứ tự đã xử lý, nước, mầm, kết quả ván và có phát thông báo mới không. Viết câu cho B và D, đồng thời giải thích tại sao A không được phát tiếng thắng trên ván 12. Nêu hai ca hồi quy để phát hiện cập nhật tài nguyên lần hai hoặc bỏ sót lý do từ chối. Không biến quy ước đơn giản này thành khẳng định đã giải quyết đồng bộ mạng.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** Bảng đúng theo thứ tự kiểm tra của mã:

| Lệnh | Ô | Pin | Hộp | Sự kiện | Ván |
| --- | ---: | ---: | --- | --- | --- |
| Giao | 0 | 5 | Còn ở ô 1 | Từ chối: chưa ở trạm | Đang chơi |
| Đi phải | 1 | 4 | Còn ở ô 1 | Chấp nhận: di chuyển | Đang chơi |
| Nhặt | 1 | 3 | Đang mang | Chấp nhận: nhặt hộp | Đang chơi |
| Nhặt | 1 | 3 | Đang mang | Từ chối: hộp đã nhặt | Đang chơi |
| Đi phải | 2 | 2 | Đang mang | Chấp nhận: di chuyển | Đang chơi |
| Đi phải | 3 | 1 | Đang mang | Chấp nhận: di chuyển | Đang chơi |
| Giao | 3 | 0 | Đã giao | Chấp nhận: hoàn tất mục tiêu | Thắng |
| Đi trái | 3 | 0 | Đã giao | Từ chối: ván đã kết thúc | Thắng |

Nhặt thứ hai: “Không nhặt thêm: hộp ở ô 1 đã được nhặt. Pin còn 3 và vị trí không đổi.” Giao cuối: “Đã giao hộp tại trạm 3, dùng pin cuối 1 → 0. Thắng vì mục tiêu đã hoàn tất.” Lệnh bị từ chối vẫn có sự kiện phản hồi, nhưng không có thay đổi dữ liệu game.

**Bài 2.** Câu chữ gọi tình huống thắng là thất bại; “di chuyển nhanh hơn” không được mô hình theo lượt chứng minh; câu này bỏ qua việc 2 kiện đã được giao và luật ưu tiên hoàn tất mục tiêu. Âm thanh thắng đúng với kết quả nhưng mâu thuẫn với chữ, làm người chơi không biết tin kênh nào.

Có thể viết: “Đã giao 2/2 kiện vào kho, dùng lượt cuối. Mục tiêu hoàn tất: thắng.” Sự kiện cần có lệnh Giao, chấp nhận hay không, mã lý do hoàn thành, kho trước/sau, kiện mang trước/sau, lượt trước/sau, kết quả cuối và định danh ván/thứ tự. Cả HUD lẫn âm thanh dùng kết quả cuối ấy; không để âm thanh đọc số kiện còn HUD chỉ đọc lượt.

**Bài 3.** Trong nhóm nhỏ và thứ tự thử này, số người giải thích đúng sau B cao hơn sau A. Chưa tách được tác động của việc chơi lần hai, đọc lại cùng luật hoặc được hướng dẫn. Cũng chưa biết họ dự đoán được ca mới hay chỉ nhắc lại lời thông báo.

Lần thử tiếp có thể dùng các nhóm hoặc thứ tự được phân bổ phù hợp, cùng kịch bản hướng dẫn, các ca tương đương và một tình huống chuyển giao chưa gặp trước. Ghi lại câu giải thích và dự đoán, không chỉ câu trả lời “dễ hiểu”. Nếu nguồn lực chỉ đủ thử thăm dò, báo kết quả như dấu hiệu để chỉnh thiết kế, không như ước lượng chắc chắn cho toàn bộ người chơi.


**Bài 4.** Xử lý theo định danh ván trước, sau đó mới so thứ tự; A không thuộc ván hiện tại nên không được làm tăng thứ tự của ván 12.

| Callback | Xử lý | Thứ tự đã xử lý của ván 12 | Nước | Mầm | Ván 12 | Thông báo mới |
| --- | --- | ---: | ---: | ---: | --- | --- |
| A | Bỏ qua vì thuộc ván 11 | 0 | 4 | 0/3 | Đang chơi | Không |
| B | Trình bày snapshot đã xác nhận | 1 | 3 | 1/3 | Đang chơi | Có |
| C | Bỏ qua vì trùng `(12, 1)` | 1 | 3 | 1/3 | Đang chơi | Không |
| D | Trình bày lý do từ chối | 2 | 3 | 1/3 | Đang chơi | Có |

B: “Đã tưới, dùng 1 nước (4 → 3); mầm tăng 0 → 1/3. Vườn đang tiếp tục.” D: “Chưa thu hoạch: cần 3 mầm, hiện có 1/3. Nước vẫn 3 và mầm không đổi; bạn có thể tiếp tục tưới.” Không phát tiếng thắng của A vì đó là kết quả của ván 11; nói đúng một kết quả nhưng gắn vào ván 12 vẫn truyền sai nguyên nhân và ngữ cảnh.

Ca hồi quy thứ nhất: gửi B hai lần; bảng luôn là nước 3, mầm 1 và chỉ có một thông báo mới cho B. Không lấy `delta = +1` trong callback để cộng vào số mầm đã được luật xác nhận. Ca thứ hai: sau B gửi D; vẫn phải có câu từ chối mới dù snapshot tài nguyên không đổi, và không được báo thua hay phát tiếng thu hoạch thành công. Có thể kiểm tra thêm A sau D: D vẫn là câu hiện tại, không xuất hiện kết quả thắng của ván cũ.

Chính sách này mô tả một luồng trình bày đã có kết quả đáng tin. Chỉ thêm `round` và `order` không thay thế xác thực nguồn, xử lý snapshot thiếu hoặc giao thức đồng bộ trong một game mạng thật.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “hành động bị từ chối”, “hành động thành công” và “thắng ván” cần ba cách diễn đạt khác nhau?
2. Khi giao hộp dùng pin cuối và đồng thời hoàn tất mục tiêu, phần nào phải quyết định thắng/thua? Vì sao HUD không nên tự xét lại?
3. Một thông báo nêu đúng pin trước/sau có đủ để kết luận người chơi hiểu vì sao họ thua không? Cần thêm bằng chứng nào?
4. Tại sao đổi từ bản có giải thích sang bản ngắn không được chạy lại hành động hoặc cấp lại phần thưởng?
5. Thông tin quan trọng được thể hiện bằng màu đỏ và một biểu tượng đỏ đã bảo đảm người không nhìn thấy nhận được thông tin chưa? Vì sao?
6. Nếu ván đã đổi nhưng callback cũ nêu một kết quả hoàn toàn đúng của ván trước, tại sao vẫn phải kiểm tra ngữ cảnh trước khi phát thông báo?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Từ chối nghĩa là ý định chưa tạo chuyển trạng thái; hành động được chấp nhận có thể chỉ tạo tiến độ hoặc thậm chí dẫn tới thua; thắng là kết quả của điều kiện mục tiêu ở cấp ván. Gọi cả ba là “thành công/thất bại” khiến người chơi đoán sai tài nguyên đã bị dùng hay ván có còn tiếp tục.
2. Lõi luật phải áp dụng thứ tự ưu tiên đã công bố và chốt một kết quả. Trong bản thử, hoàn tất giao được xét trước hết pin nên vẫn thắng. HUD và âm thanh cùng đọc sự kiện đó; tự xét lại từ từng widget có thể tạo chữ thua nhưng tiếng thắng.
3. Chưa. Dấu vết số học chỉ xác nhận phần hệ thống làm và câu xuất ra. Cần quan sát, hỏi người thử giải thích hoặc dự đoán một ca mới để biết họ đã nối hành động với hệ quả; không suy ra cảm xúc hay ý định từ số pin.
4. Hai bản chỉ là hai cách diễn đạt cùng một sự kiện đã xác nhận. Chạy lại lệnh sẽ đổi dữ kiện so sánh, có thể trừ chi phí hoặc cấp thưởng lần hai; khi ấy không còn đang kiểm tra cách truyền đạt trên cùng bộ luật.
5. Chưa. Hai dấu hiệu đều chỉ thuộc kênh thị giác; người không nhìn thấy vẫn có thể bỏ lỡ toàn bộ thông tin. Cần thiết kế kênh phù hợp như nội dung chữ có ngữ nghĩa để công nghệ hỗ trợ đọc được hoặc âm thanh có nghĩa, rồi kiểm thử; không gọi việc thêm màu hay ARIA đơn lẻ là chứng nhận tiếp cận.
6. Tính đúng của sự kiện không bảo đảm tính đúng của nơi và thời điểm trình bày. Tiếng thắng cũ có thể khiến người chơi tưởng ván mới đã hoàn tất; cần gắn phản hồi với ván và định danh sự kiện, hủy hoặc bỏ qua theo hợp đồng, không cho callback sửa trạng thái ván mới.

</details>

## Checklist nghiệm thu phản hồi có nguyên nhân

- [ ] Mỗi hành động có phân biệt rõ được chấp nhận hay bị từ chối, và thông báo khớp với dữ liệu trước/sau.
- [ ] Ca từ chối giữ nguyên pin, vị trí và vật phẩm; không bị gọi nhầm là mất lượt hoặc thua ván.
- [ ] Tuyến giao hộp bằng pin cuối chỉ có một kết quả thắng, không đồng thời phát chữ hoặc âm thanh thua.
- [ ] Ca hết pin sau bước di chuyển hợp lệ giữ đúng vị trí mới và nêu nguyên nhân kết thúc, không mô tả như bước bị hủy.
- [ ] Thành công của thao tác, tiến độ mục tiêu và kết quả ván có nhãn không gây nhầm lẫn.
- [ ] HUD, thông báo và nhật ký dùng cùng sự kiện có lý do và snapshot, không tự suy luật từ widget riêng.
- [ ] Đổi độ chi tiết thông báo không đổi trạng thái game, thứ tự hành động hoặc số tài nguyên.
- [ ] Ván mới không nhận thông báo, hiệu ứng hoặc phần thưởng của callback thuộc ván cũ; sự kiện trùng không được tính lại.
- [ ] Luật và mục tiêu đang áp dụng cùng kết quả gần nhất có thể xem lại; thông tin quan trọng không chỉ dựa vào màu hoặc âm thanh.
- [ ] Bàn phím, focus và vùng thông báo động đã có kế hoạch thử trên trình duyệt và công nghệ hỗ trợ thật; kết quả mô phỏng không bị ghi thành kiểm chứng tiếp cận thực tế.
- [ ] Phiên chơi thử ghi riêng sự kiện quan sát được, lời giải thích và dự đoán của người chơi; kết luận không vượt quá mẫu và điều kiện thử.

## Ghi nhớ khi ghép phản hồi vào nguyên mẫu

Phản hồi có nguyên nhân giúp người chơi nối được lựa chọn với hệ quả, không chỉ biết mình vừa được khen hay bị phạt. Hãy giữ bốn ranh giới:

- Hành động bị từ chối khác với hành động hợp lệ có hệ quả bất lợi.
- Thành công của một thao tác khác với hoàn tất mục tiêu hoặc thắng ván.
- Dấu vết luật cho biết điều hệ thống làm; nó không tự giải thích ý định và cảm xúc của con người.
- Trình bày có thể đổi độ chi tiết, nhưng không được tự thay kết quả đã chốt.

Khi không biết người chơi hiểu sai vì đâu, quan sát và hỏi lại trong một tình huống cụ thể. Đừng dùng một hiệu ứng mạnh hơn để che việc thông tin nguồn còn sai hoặc thiếu.

## Tài liệu tham khảo

- [Microsoft XAG 103 — Additional cues](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-103-additional-cues): tra cách bổ sung kênh cho thông tin quan trọng, không dựa vào màu hay âm thanh đơn lẻ khi thiết kế phản hồi.
- [Microsoft XAG 109 — Objective clarity](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-109-objective-clarity): tra khả năng xem lại mục tiêu và tiến độ, giúp người chơi khôi phục ngữ cảnh sau một kết quả hoặc gián đoạn.
- [Godot Engine — Using signals](https://docs.godotengine.org/en/stable/getting_started/step_by_step/signals.html): ví dụ chính thức về nối phần phát sự kiện với phần phản ứng; dùng để học cách tách nguồn kết quả khỏi giao diện và phản hồi.
- [MDN — ARIA: status role](https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Roles/status_role): tra ngữ nghĩa vùng thông báo động không khẩn cấp và cách tránh tự chuyển focus mỗi lần cập nhật trong bản HTML.
