# Shrink, Split, Clone và các điều kiện thực hiện

Số lượng primary shard của một index Elasticsearch được xác định khi tạo index. Khi index đã chứa dữ liệu, ta không thể đổi trực tiếp số primary shard bằng cách cập nhật setting. Nếu cần giảm shard để tiết kiệm tài nguyên, tăng shard để phân phối tải hoặc tạo một bản index độc lập với cùng dữ liệu, Elasticsearch cung cấp ba thao tác: **shrink**, **split** và **clone**.

Cả ba thao tác đều tạo ra một index đích mới từ index nguồn. Chúng giữ nguyên document và mapping của nguồn, đồng thời có thể kế thừa phần lớn cấu hình index. Điểm khác biệt nằm ở số primary shard của index đích và các điều kiện phân bổ shard. Vì vậy, trước khi chạy cần xác định mục tiêu, kiểm tra routing và allocation, khóa ghi nguồn, sau đó xác minh index đích trước khi chuyển ứng dụng sang sử dụng.

## 1. Phân biệt ba thao tác

| Thao tác | Thay đổi primary shard | Mục đích thường gặp | Điều kiện riêng quan trọng |
|---|---|---|---|
| Shrink | Giảm số shard | Gộp index cũ có nhiều shard nhỏ thành index ít shard hơn | Các primary shard của nguồn phải nằm trên cùng một node; số shard đích phải là ước số của số shard nguồn |
| Split | Tăng số shard | Tạo index có nhiều shard hơn để phân phối dữ liệu và tải | Số shard đích phải phù hợp với `index.number_of_routing_shards` và là bội số của số shard nguồn |
| Clone | Giữ nguyên số shard | Tạo một index độc lập có cùng cấu trúc shard, ví dụ để đổi một số setting hoặc phục vụ một mục đích khác | Không đổi số primary shard; vẫn cần nguồn ở trạng thái read-only và khỏe mạnh |

Ví dụ, một index có 12 primary shard có thể shrink thành 6, 4, 3, 2 hoặc 1 shard. Một index có 2 primary shard và `number_of_routing_shards` bằng 8 có thể split thành 4 hoặc 8 shard. Clone index đó vẫn có 2 primary shard.

Các thao tác này không thay thế Reindex. Shrink, Split và Clone sao chép dữ liệu cùng cấu trúc mapping hiện có; nếu cần đổi kiểu field, analyzer, cấu trúc document hoặc lọc/chuyển đổi dữ liệu thì cần tạo index mới và dùng Reindex hoặc một luồng ingest phù hợp.

## 2. Các điều kiện chung trước khi thực hiện

Trước khi chạy shrink, split hoặc clone, cần kiểm tra những điều kiện sau:

1. **Index nguồn không còn nhận ghi.** Đặt `index.blocks.write` thành `true` để ngăn request ghi mới trong lúc tạo index đích. Với index đang nhận dữ liệu liên tục, hãy rollover hoặc chuyển writer sang index khác trước khi khóa nguồn.
2. **Cluster và shard ở trạng thái ổn định.** Kiểm tra cluster health, primary shard đã active, không có recovery hoặc relocation bất thường. Các thao tác này thường yêu cầu nguồn có health `green`; hãy xử lý shard `unassigned` trước khi tiếp tục.
3. **Index đích chưa tồn tại.** Tên đích phải là một tên index hợp lệ và chưa được sử dụng.
4. **Có đủ dung lượng và năng lực xử lý.** Elasticsearch có thể dùng hard link đến segment hiện có nếu điều kiện filesystem cho phép. Nếu không thể dùng hard link, dữ liệu có thể phải được sao chép, làm tăng dung lượng đĩa và I/O cần thiết.
5. **Kiểm tra allocation và routing.** Shrink có yêu cầu đặt các primary shard nguồn trên cùng một node. Split bị giới hạn bởi routing shard đã xác định khi tạo nguồn. Clone giữ nguyên số primary shard.
6. **Lập kế hoạch chuyển alias và khôi phục.** Giữ index nguồn để đối chiếu hoặc rollback cho đến khi xác nhận index đích và ứng dụng hoạt động đúng.

Có thể bắt đầu bằng các API kiểm tra:

```http
GET _cluster/health/orders-logs-000001?wait_for_status=green&timeout=5m
GET _cat/indices/orders-logs-000001?v
GET _cat/shards/orders-logs-000001?v
GET orders-logs-000001/_settings?flat_settings=true&include_defaults=true
```

Trong kết quả, chú ý số primary shard, replica, trạng thái từng shard, `index.number_of_routing_shards`, các setting allocation và các write block đang tồn tại. Không nên chạy thao tác chỉ dựa vào việc API tạo index trả về `acknowledged: true`; vẫn cần chờ shard đích được khởi tạo và kiểm tra trạng thái của nó.

## 3. Shrink: giảm số primary shard

Shrink tạo index mới có ít primary shard hơn index nguồn. Thao tác này phù hợp với dữ liệu đã ổn định, ít hoặc không còn ghi, chẳng hạn log của tuần trước hoặc dữ liệu lịch sử đã rollover. Giảm số shard giúp giảm overhead quản lý shard, nhưng mỗi shard đích sẽ chứa nhiều dữ liệu hơn.

### Điều kiện riêng của Shrink

- Index nguồn phải read-only.
- Cluster health của nguồn phải `green` tại thời điểm thực hiện.
- Tất cả primary shard của nguồn phải được cấp phát trên **cùng một node**. Replica không thể nằm trên cùng node với primary tương ứng; có thể tạm giảm replica về 0 trong quy trình chuẩn bị rồi cấu hình lại replica trên index đích.
- Số primary shard đích phải nhỏ hơn số shard nguồn và phải chia hết số shard nguồn. Ví dụ 12 có thể giảm về 6, 4, 3, 2 hoặc 1; 12 không thể shrink trực tiếp về 5.
- Node chứa các primary shard cần đủ dung lượng và tài nguyên để tạo index đích.

### Quy trình thực hiện

Giả sử `orders-logs-000001` có 12 primary shard. Ta muốn shrink thành index có 2 primary shard. Trước tiên khóa ghi, giảm replica để có thể gom các primary shard về một node:

```http
PUT orders-logs-000001/_settings
{
  "index.blocks.write": true,
  "index.number_of_replicas": 0,
  "index.routing.allocation.require._name": "es-data-02"
}
```

`es-data-02` là ví dụ tên node; hãy thay bằng node thực tế có đủ dung lượng. Setting allocation buộc các shard nguồn được phân bổ theo node đã chọn. Theo dõi cho đến khi tất cả primary shard nằm trên node đó và index trở lại trạng thái `green`:

```http
GET _cat/shards/orders-logs-000001?v
GET _cluster/health/orders-logs-000001?wait_for_status=green&timeout=10m
```

Khi điều kiện đã đạt, gọi Shrink API:

```http
POST orders-logs-000001/_shrink/orders-logs-000001-shrunk
{
  "settings": {
    "index.number_of_shards": 2,
    "index.number_of_replicas": 0,
    "index.codec": "best_compression"
  }
}
```

Index đích được tạo trên node chứa các primary shard nguồn. Sau khi thao tác hoàn tất, bỏ ràng buộc allocation trên index đích và đặt lại số replica mong muốn:

```http
PUT orders-logs-000001-shrunk/_settings
{
  "index.routing.allocation.require._name": null,
  "index.number_of_replicas": 1
}
```

Chờ replica được cấp phát và kiểm tra index đích có health `green`. Nếu muốn tiếp tục ghi vào index đích, kiểm tra `index.blocks.write` của nó và bỏ write block sau khi đã sẵn sàng chuyển writer. Giữ nguồn read-only để có thể đối chiếu trong thời gian nghiệm thu.

Trong môi trường có nhiều node, nên xem trước dung lượng đĩa, disk watermark và các ràng buộc allocation. Nếu node đích không đủ chỗ hoặc shard không thể tập trung về node được chọn, Shrink sẽ chờ hoặc thất bại. Việc giảm replica chỉ là bước chuẩn bị; cần khôi phục mức replica phù hợp sau khi index đích đã được phân bổ bình thường.

## 4. Split: tăng số primary shard

Split tạo index đích có nhiều primary shard hơn index nguồn. Thao tác hữu ích khi index được tạo ban đầu với ít shard và sau đó lưu lượng truy vấn hoặc khối lượng dữ liệu tăng. Split không phải là cách tăng shard tùy ý: khả năng chia đã được giới hạn bởi `index.number_of_routing_shards` của index nguồn.

### Lập kế hoạch routing shard

`index.number_of_routing_shards` xác định không gian routing mà index có thể dùng để split trong tương lai. Setting này cần được xác định khi tạo index; không thể tăng tùy ý sau khi index đã tồn tại.

Ví dụ tạo index với 2 primary shard và 8 routing shard:

```http
PUT orders-events-000001
{
  "settings": {
    "index.number_of_shards": 2,
    "index.number_of_routing_shards": 8,
    "index.number_of_replicas": 1
  },
  "mappings": {
    "properties": {
      "@timestamp": { "type": "date" },
      "order_id": { "type": "keyword" },
      "status": { "type": "keyword" }
    }
  }
}
```

Với ví dụ này, index có thể split từ 2 lên 4 hoặc 8 primary shard. Số shard đích phải là bội số của số primary shard nguồn và là ước số hợp lệ của `number_of_routing_shards`. Nếu không thiết kế đủ routing shard từ đầu, index có thể không split được đến số shard mong muốn; khi đó cần cân nhắc Reindex sang index mới được tạo với routing phù hợp.

### Thực hiện Split

Đảm bảo index nguồn không còn ghi và cluster đã ổn định:

```http
PUT orders-events-000001/_settings
{
  "index.blocks.write": true
}

GET _cluster/health/orders-events-000001?wait_for_status=green&timeout=5m
```

Sau đó split thành 4 primary shard:

```http
POST orders-events-000001/_split/orders-events-000001-split
{
  "settings": {
    "index.number_of_shards": 4,
    "index.number_of_replicas": 1
  }
}
```

Chờ các shard đích được khởi tạo, kiểm tra cluster health, mapping, settings và số document. Nếu index đích vẫn có write block, chỉ bỏ block sau khi xác nhận thao tác hoàn tất và chuẩn bị chuyển writer.

Split giúp tăng khả năng phân phối shard và song song hóa một số thao tác, nhưng không bảo đảm mọi truy vấn sẽ nhanh hơn. Quá nhiều shard làm tăng chi phí heap, metadata và quản lý cluster. Hãy chọn số shard dựa trên dung lượng dữ liệu, kích thước shard, throughput, số node và kiểu truy vấn.

## 5. Clone: tạo bản index cùng số shard

Clone tạo một index mới có cùng số primary shard và dữ liệu với nguồn. Đây là lựa chọn khi cần một bản index độc lập nhưng không cần thay đổi số shard. Ví dụ, ta muốn thử một số setting index khác, đổi codec cho dữ liệu cũ hoặc tạo bản sao phục vụ kiểm thử mà không ghi lên index đang dùng.

Điều kiện chính:

- Index nguồn phải read-only và cluster phải ở trạng thái khỏe mạnh.
- Primary shard nguồn cần active để quá trình clone có thể thực hiện.
- Tên index đích chưa tồn tại.
- Index đích giữ nguyên số primary shard của nguồn; có thể ghi đè một số setting được phép như số replica hoặc codec.

Ví dụ clone index:

```http
PUT orders-events-000001/_settings
{
  "index.blocks.write": true
}

POST orders-events-000001/_clone/orders-events-000001-copy
{
  "settings": {
    "index.number_of_replicas": 0,
    "index.codec": "best_compression"
  }
}
```

Sau khi clone, kiểm tra trạng thái shard và cấu hình của index đích. Nếu cần đưa index đích vào phục vụ truy vấn, có thể cấu hình replica và alias theo mục đích sử dụng. Clone tạo một index độc lập trong cùng cluster; nó không phải snapshot backup và không bảo vệ dữ liệu khi toàn bộ cluster hoặc storage gặp sự cố. Muốn sao lưu và khôi phục cần dùng Snapshot and Restore.

## 6. Chọn đúng thao tác

| Nhu cầu | Lựa chọn | Ví dụ |
|---|---|---|
| Index lịch sử có 12 shard nhưng mỗi shard quá nhỏ, muốn giảm overhead | Shrink | 12 primary shard thành 2 hoặc 1 |
| Index có 2 shard và đã dự trù 8 routing shard, cần tăng khả năng phân phối | Split | 2 primary shard thành 4 hoặc 8 |
| Cần một index độc lập với cùng số shard và document | Clone | 4 primary shard thành một index mới vẫn có 4 shard |
| Cần đổi mapping, analyzer hoặc biến đổi document | Reindex | Tạo index mới với mapping và pipeline mới rồi chuyển dữ liệu |
| Cần bản sao lưu có thể phục hồi khi cluster hỏng | Snapshot and Restore | Tạo snapshot vào repository bên ngoài cluster |

Shrink, Split và Clone đều yêu cầu tạo index đích mới. Chúng không đổi số shard của index nguồn tại chỗ. Khi cần chuyển ứng dụng sang index đích, alias là cách hữu ích để giảm thời gian gián đoạn.

## 7. Chuyển đổi bằng alias sau khi xác minh

Giả sử ứng dụng đang đọc và ghi qua alias `orders-logs-current` trỏ đến index nguồn. Sau khi index đích đã có đủ shard, mapping và dữ liệu, có thể chuyển alias bằng một request `_aliases` duy nhất:

```http
POST _aliases
{
  "actions": [
    {
      "remove": {
        "index": "orders-logs-000001",
        "alias": "orders-logs-current"
      }
    },
    {
      "add": {
        "index": "orders-logs-000001-shrunk",
        "alias": "orders-logs-current",
        "is_write_index": true
      }
    }
  ]
}
```

Thao tác alias được Elasticsearch áp dụng nguyên tử: client không nhìn thấy trạng thái trung gian trong đó alias đã bị xóa nhưng chưa được thêm lại. Trước khi chuyển, hãy xác nhận alias hiện tại, đặc biệt nếu alias trỏ đến nhiều index hoặc được dùng cho cả đọc và ghi.

Sau khi chuyển alias:

1. Xác nhận alias trỏ đến index đích và `is_write_index` đúng với mô hình ghi.
2. Kiểm tra write block của index đích; bỏ block nếu cần nhận ghi.
3. Chạy các truy vấn đại diện, so sánh số document, mapping, kết quả tìm kiếm và độ trễ.
4. Theo dõi lỗi ghi, bulk rejection, shard allocation và dung lượng node.
5. Giữ index nguồn trong khoảng thời gian rollback đã thống nhất. Nếu index đích đã nhận dữ liệu ghi mới, cần tính đến việc đồng bộ các thay đổi đó trước khi chuyển ngược alias.

Không xóa index nguồn ngay sau khi chuyển alias. Chỉ xóa khi đã xác nhận dữ liệu, ứng dụng và chính sách lưu trữ đều đáp ứng yêu cầu.

## 8. Kết hợp Shrink với Index Lifecycle Management

Shrink thường có ích trong giai đoạn warm của vòng đời index: dữ liệu đã rollover, ít ghi và không cần số shard lớn như giai đoạn hot. Index Lifecycle Management (ILM) có thể tự thực hiện shrink khi index đạt điều kiện của phase. Ví dụ phần policy sau rollover đưa index vào warm sau 7 ngày, shrink còn một primary shard rồi chuyển sang delete sau 30 ngày:

```http
PUT _ilm/policy/orders-logs-lifecycle
{
  "policy": {
    "phases": {
      "hot": {
        "actions": {
          "rollover": {
            "max_primary_shard_size": "50gb",
            "max_age": "1d"
          }
        }
      },
      "warm": {
        "min_age": "7d",
        "actions": {
          "shrink": {
            "number_of_shards": 1
          },
          "forcemerge": {
            "max_num_segments": 1
          }
        }
      },
      "delete": {
        "min_age": "30d",
        "actions": {
          "delete": {}
        }
      }
    }
  }
}
```

Đây là policy minh họa; cần gắn policy vào index template hoặc data stream template tương ứng và điều chỉnh ngưỡng theo tốc độ ingest, dung lượng shard, tài nguyên node và yêu cầu lưu trữ. `min_age` của phase warm được tính từ thời điểm index rollover theo cơ chế ILM. ILM điều phối các bước cần thiết cho shrink, nhưng vẫn phải có node phù hợp, dung lượng đủ và cluster đáp ứng điều kiện allocation.

Đối với data stream, rollover tạo backing index mới cho dữ liệu tiếp tục được ghi. Các backing index cũ có thể đi qua warm phase và được shrink theo policy. Cách này giúp shard count của index đang ghi được giữ phù hợp với throughput, trong khi index lịch sử được tối ưu để lưu trữ và truy vấn.

## 9. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân thường gặp | Hướng kiểm tra |
|---|---|---|
| Shrink không bắt đầu hoặc chờ allocation | Primary shard nguồn chưa nằm trên cùng node | Dùng `_cat/shards`, kiểm tra `index.routing.allocation.require._name` và node được chọn |
| Shrink báo số shard đích không hợp lệ | Số shard nguồn không chia hết cho số shard đích hoặc đích không nhỏ hơn nguồn | Tính lại ước số hợp lệ trước khi gọi API |
| Split thất bại do số shard | Target không phải bội số của shard nguồn hoặc không phù hợp `number_of_routing_shards` | Đọc settings nguồn, tính số shard đích hợp lệ; nếu routing shard không đủ, cân nhắc Reindex |
| API từ chối thao tác vì index đang ghi | Chưa bật write block hoặc vẫn còn writer hoạt động | Dừng/chuyển writer, sau đó đặt `index.blocks.write: true` |
| Index đích không `green` | Replica chưa được cấp phát, allocation bị ràng buộc hoặc thiếu tài nguyên | Kiểm tra `_cluster/health`, `_cat/shards` và allocation explain API |
| Tạo index đích thiếu dung lượng hoặc chạy chậm | Hard link không khả dụng, cần copy segment hoặc node thiếu I/O/disk | Kiểm tra filesystem, disk watermark, dung lượng trống và tải node |
| Ứng dụng không thấy dữ liệu sau khi chuyển | Alias trỏ sai index, sai write index hoặc query vào tên index cũ | Kiểm tra `_cat/aliases`, mapping, thời gian và truy vấn qua alias |

Khi cần biết vì sao một shard không được cấp phát, có thể dùng Allocation Explain:

```http
POST _cluster/allocation/explain
{
  "index": "orders-logs-000001-shrunk",
  "shard": 0,
  "primary": true
}
```

API này trả về lý do shard không thể được phân bổ và các quyết định allocation liên quan. Kết hợp kết quả với cluster health, disk watermark và cấu hình node để xác định bước xử lý tiếp theo.

## 10. Checklist trước khi chạy trên production

- [ ] Đã xác định rõ mục tiêu: giảm shard, tăng shard hay tạo bản index cùng shard count.
- [ ] Đã kiểm tra số primary shard nguồn, replica và `number_of_routing_shards`.
- [ ] Đã xác nhận quy tắc shard đích hợp lệ cho Shrink hoặc Split.
- [ ] Đã rollover hoặc chuyển writer, rồi bật write block trên nguồn.
- [ ] Cluster health và primary shard đáp ứng điều kiện; riêng Shrink đã gom primary shard về cùng node.
- [ ] Node có đủ disk, I/O và tài nguyên; allocation không bị ràng buộc ngoài dự kiến.
- [ ] Đã chờ index đích hoàn tất recovery, kiểm tra mapping, settings, document count và truy vấn đại diện.
- [ ] Đã chuẩn bị alias cutover, write index và phương án rollback.
- [ ] Đã giữ index nguồn cho đến khi hoàn tất nghiệm thu và thời gian rollback.

Việc chọn đúng thao tác ngay từ đầu giúp tránh tạo index đích không phù hợp. Shrink phục vụ tối ưu dữ liệu cũ, Split giải quyết nhu cầu tăng shard đã được dự trù bằng routing shard, còn Clone tạo bản index độc lập với shard count giữ nguyên. Trong mọi trường hợp, hãy xem điều kiện allocation, write block và xác minh index đích là các phần bắt buộc của quy trình vận hành.
