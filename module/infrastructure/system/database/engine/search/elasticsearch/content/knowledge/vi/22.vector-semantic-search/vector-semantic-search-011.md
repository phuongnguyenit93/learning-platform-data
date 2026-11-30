# Chi phí bộ nhớ, lượng tử hóa và đo hiệu quả trên dữ liệu thực

## 1. Vì sao vector search cần được tính toán tài nguyên?

Dense vector giúp Elasticsearch tìm document theo quan hệ ngữ nghĩa, nhưng mỗi document có thể mang theo hàng trăm hoặc hàng nghìn số thực. Khi corpus tăng lên hàng triệu vector, chi phí lưu trữ, bộ nhớ và truy vấn trở thành một phần quan trọng của thiết kế hệ thống.

Ví dụ, một triệu vector có 768 chiều, mỗi chiều là float32, cần hơn 3 GB chỉ cho các giá trị vector thô. Con số này chưa bao gồm cấu trúc tìm kiếm gần đúng như HNSW, bản sao quantized, segment, metadata, replica và các field khác của document.

Elasticsearch có các chiến lược như scalar quantization (int8, int4) và Better Binary Quantization (BBQ) để giảm bộ nhớ cần thiết khi tìm kiếm. Các phương pháp này nén vector có mất mát: giảm dung lượng working set nhưng có thể làm thay đổi thứ hạng hoặc bỏ sót một số neighbor. Elasticsearch có thể lấy thêm candidate và rescoring bằng vector gốc để cải thiện recall.

Bài học này hướng dẫn cách ước tính chi phí, hiểu đúng sự khác nhau giữa disk và RAM, lựa chọn quantization, đo chất lượng retrieval và benchmark trên dữ liệu đại diện.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt dung lượng disk, off-heap memory/page cache và JVM heap.
2. Ước tính raw vector storage theo số document, dimensions và element type.
3. Ước tính phần bộ nhớ của HNSW graph và ảnh hưởng của shard/replica.
4. So sánh int8, int4, BBQ và DiskBBQ.
5. Hiểu vì sao quantization giảm RAM nhưng có thể tăng disk.
6. Dùng oversampling và rescoring để phục hồi một phần recall.
7. Đọc vector statistics và kiểm tra segment/index size.
8. Thiết kế benchmark có ground truth và relevance judgments.
9. Đo Recall@k, nDCG, latency, throughput, ingest và chi phí vận hành.
10. Chọn cấu hình theo dữ liệu, truy vấn, SLO và phiên bản Elasticsearch thực tế.

## 2. Ba khái niệm tài nguyên cần tách biệt

Khi sizing vector search, không gộp mọi con số thành “bộ nhớ Elasticsearch”. Cần phân biệt ba lớp:

| Thành phần | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Disk storage | Dữ liệu và cấu trúc đã ghi trên đĩa | Raw vector, quantized vector, HNSW graph, Lucene segment |
| Off-heap working set | Các file vector cần nằm trong OS filesystem cache để tìm kiếm ổn định | Vector codes, HNSW graph hoặc cấu trúc cluster của DiskBBQ |
| JVM heap | Bộ nhớ heap dành cho Elasticsearch/JVM | Query execution, metadata, cluster state, aggregation và các object Java |

Vector files được memory-map. Phần working set phục vụ tìm kiếm thường nằm trong **filesystem cache của hệ điều hành**, tức off-heap memory, không phải JVM heap. HNSW hoạt động hiệu quả khi graph và dữ liệu vector cần thiết được giữ trong bộ nhớ. Nếu working set vượt khả năng cache, hệ thống phải đọc từ disk và latency có thể tăng mạnh.

### 2.1. Disk không bằng RAM cần thiết

Quantization có thể giảm lượng vector phải giữ trong RAM, nhưng Elasticsearch vẫn giữ vector gốc trên disk để phục vụ rescoring, reindex và các thao tác liên quan. Vì vậy, disk usage có thể tăng trong khi off-heap RAM giảm.

### 2.2. Không cấp toàn bộ RAM cho JVM heap

Node còn cần filesystem cache cho Lucene và vector files. Khi sizing, dành đủ RAM cho heap, hệ điều hành, filesystem cache và các workload khác trên node. Không lấy dung lượng vector dự kiến rồi cộng toàn bộ vào JVM heap.

### 2.3. Tính theo từng shard copy

Primary shard và replica shard đều lưu bản sao dữ liệu của shard. Disk cluster-wide tăng theo số bản sao. Off-heap working set được phân bố theo các shard copy trên data nodes; cần tính tải theo từng node dựa trên vị trí shard thực tế.

## 3. Tính dung lượng vector thô

Với vector có `D` dimensions và `N` document, dung lượng raw vector phụ thuộc số byte mỗi chiều.

Công thức tổng quát:

```text
raw_vector_bytes = N * D * bytes_per_dimension
```

Bảng element type:

| Element type | Byte mỗi chiều | Raw bytes mỗi vector |
| --- | ---: | --- |
| float | 4 | D * 4 |
| bfloat16 | 2 | D * 2 |
| byte | 1 | D |
| bit | 1/8 | ceil(D / 8) |

`float` là định dạng phổ biến khi embedding model trả về float32. `bfloat16` giảm một nửa số byte raw so với float32 nhưng giảm độ chính xác lưu trữ. `byte` và `bit` chỉ nên dùng khi model hoặc pipeline đã tạo biểu diễn tương ứng; chúng không phải cách ép kiểu tùy tiện cho mọi embedding float.

### 3.1. Ví dụ một vector

Với 768 dimensions:

```text
float32:   768 * 4 = 3,072 bytes
bfloat16:  768 * 2 = 1,536 bytes
byte:      768 * 1 = 768 bytes
bit:       ceil(768 / 8) = 96 bytes
```

Đây là dung lượng vector thô, chưa gồm metadata và cấu trúc phục vụ search.

### 3.2. Ví dụ một triệu vector

Với một triệu vector 768 chiều, float32:

\[
1{,}000{,}000 \times 768 \times 4
= 3{,}072{,}000{,}000 \text{ bytes}
\]

Tương đương khoảng 3.072 GB theo đơn vị thập phân, hay khoảng 2.86 GiB. Nếu corpus tăng gấp đôi mà dimensions không đổi, raw vector storage cũng tăng gần gấp đôi.

### 3.3. Dùng số document có vector thực tế

Không lấy tổng số document trong index làm số vector nếu một phần document không có embedding. Ngược lại, một index có nhiều field vector riêng sẽ cần tính từng field. Hãy lấy số vector thực tế theo từng field và model version.

## 4. HNSW graph cũng chiếm tài nguyên

Khi bật approximate kNN với HNSW, Elasticsearch tạo graph để tìm các vector gần nhau mà không phải so sánh exhaustive với toàn bộ corpus.

Một ước tính sơ bộ cho phần graph HNSW là:

```text
hnsw_graph_bytes ~= N * 4 * m
```

Trong đó `m` là số kết nối tối đa được cấu hình cho graph; giá trị mặc định thường là 16. Đây là công thức ước tính cho sizing, không phải tổng kích thước index chính xác. Cấu trúc thực tế còn có overhead và phụ thuộc implementation, segment, phiên bản.

Với một triệu vector và `m = 16`:

```text
1,000,000 * 4 * 16 = 64,000,000 bytes
                         ~= 64 MB
```

### 4.1. m ảnh hưởng đến graph

- `m` lớn hơn có thể tạo graph dày hơn và cải thiện khả năng tìm neighbor.
- Graph lớn hơn cần thêm disk và off-heap memory.
- Quá trình xây graph và merge segment cũng có thể tốn thêm CPU, thời gian.

Không tăng `m` chỉ vì muốn tăng recall. Hãy benchmark trên cùng corpus và query set.

### 4.2. ef_construction ảnh hưởng quá trình xây graph

`ef_construction` điều khiển số candidate được xem xét khi xây các liên kết graph. Giá trị lớn hơn có thể cải thiện chất lượng graph nhưng làm ingest/indexing nặng hơn. Nó là tham số xây index, khác với `num_candidates` được dùng khi truy vấn.

### 4.3. Mỗi segment có cấu trúc vector riêng

Elasticsearch/Lucene lưu vector theo segment. HNSW search phải duyệt graph của các segment liên quan rồi hợp nhất kết quả. Quá nhiều segment nhỏ có thể làm tăng công việc truy vấn. Refresh thường xuyên trong lúc ingest có thể tạo nhiều segment; merge giúp gộp chúng nhưng cũng tiêu thụ tài nguyên.

## 5. Ước tính tổng disk và off-heap RAM

Một ước tính đầy đủ hơn cần tính:

```text
disk_per_shard_copy =
    raw_vector_bytes
  + quantized_vector_bytes
  + vector_index_structure_bytes
  + other_index_data

cluster_disk =
    disk_per_shard_copy * (1 + number_of_replicas)
```

Với HNSW, cấu trúc index bao gồm graph. Với DiskBBQ, cấu trúc gồm centroids và các cluster chứa vector đã lượng tử hóa. Cách tính chi tiết phụ thuộc loại index.

Off-heap RAM là working set cần được giữ trong filesystem cache để có latency ổn định. Với HNSW, graph phải ở trong memory; vector codes được dùng để tìm kiếm cũng cần được cache. Khi quantization được bật, raw float vectors có thể nằm trên disk và chỉ được đọc khi cần rescoring.

### 5.1. Vì sao không lấy disk usage làm RAM sizing?

Disk lưu cả raw vector và các thành phần khác. Nhưng search thường không cần giữ mọi raw vector trong RAM nếu truy vấn sử dụng quantized representation và không rescoring raw vector thường xuyên. Ngược lại, HNSW graph và quantized codes cần working set phù hợp với cache.

Hãy sizing riêng cho từng loại index thay vì giả định disk và RAM bằng nhau.

## 6. Ví dụ sizing: một triệu vector 768 chiều

Giả sử:

- 1.000.000 document có vector.
- Mỗi vector có 768 dimensions.
- Raw element type là float32.
- HNSW dùng `m = 16`.
- Chưa tính metadata, segment overhead, field khác và replica.
- Quantized vector size dùng công thức sizing hiện hành của Elastic.

Raw vector:

```text
1,000,000 * 768 * 4 = 3.072 GB
HNSW graph:           1,000,000 * 4 * 16 = 0.064 GB
```

Ước tính quantized copy theo mỗi vector:

- int8: `D + 16` bytes = 784 bytes.
- int4: `ceil(D / 2) + 16` bytes = 400 bytes.
- BBQ: `ceil(D / 64) * 8 + 14` bytes = 110 bytes.

Bảng tổng hợp gần đúng:

| Cấu hình HNSW | Quantized copy | Off-heap working set ước tính | Disk vector + quantized + graph |
| --- | ---: | ---: | ---: |
| Float không quantize | — | 3.136 GB | 3.136 GB |
| int8 | 0.784 GB | 0.848 GB | 3.920 GB |
| int4 | 0.400 GB | 0.464 GB | 3.536 GB |
| BBQ 1-bit | 0.110 GB | 0.174 GB | 3.246 GB |

Các số trong bảng chỉ là phép tính sizing minh họa. Off-heap working set cộng vector representation dùng để search và graph HNSW; disk cộng raw vector, quantized copy và graph. Chưa tính segment metadata, Lucene overhead, translog, source fields, các field khác, dung lượng trống cho merge và các bản sao replica. Cấu hình thực tế có thể khác theo phiên bản, loại index và element type.

### 6.1. Đọc bảng đúng cách

- Quantization làm giảm mạnh phần working set phải cache.
- Raw float vector vẫn nằm trên disk, nên tổng disk không giảm theo cùng tỷ lệ RAM.
- int4 và BBQ nén mạnh hơn int8 nhưng có thể làm recall giảm nhiều hơn.
- Graph vẫn chiếm bộ nhớ; tỷ lệ tiết kiệm tổng thể không đúng tuyệt đối 4x, 8x hoặc 32x vì graph và metadata không được nén theo cùng tỷ lệ.

### 6.2. Tính replica

Nếu index có một replica, cluster giữ hai bản sao của mỗi shard. Với ví dụ trên, disk vector và cấu trúc ước tính cho int8 là:

```text
3.920 GB * (1 + 1 replica) = 7.840 GB
```

Con số này vẫn chưa bao gồm overhead khác. Với nhiều replica, nhân theo tổng số bản sao. Off-heap memory phải được tính trên từng node theo shard copies được phân bổ trên node đó.

## 7. Quantization là gì?

Quantization (lượng tử hóa) giảm số bit dùng để biểu diễn từng chiều của vector. Đây là phép nén có mất mát: nhiều giá trị float được ánh xạ sang một biểu diễn gọn hơn.

Mục đích:

- Giảm working set cần giữ trong RAM.
- Giảm chi phí tính similarity trong giai đoạn approximate retrieval.
- Tăng số vector có thể phục vụ trên cùng hạ tầng.
- Đánh đổi một phần độ chính xác và recall.

Elasticsearch có thể giữ vector gốc trên disk cùng bản quantized để rescoring, reindex hoặc cải thiện chiến lược lượng tử hóa sau này.

### 7.1. Quantization khác element_type

Hai khái niệm không giống nhau:

- `element_type` xác định kiểu dữ liệu của vector được lưu/nhận, ví dụ float, bfloat16, byte hoặc bit.
- `index_options.type` xác định chiến lược vector index và quantization cho approximate kNN, ví dụ int8_hnsw, int4_hnsw hoặc bbq_hnsw.

Ví dụ, embedding model trả float32 vẫn có thể được index bằng chiến lược int8 quantization. Elasticsearch giữ raw vector để có thể rescoring bằng độ chính xác gốc.

Các chiến lược quantization tự động cho vector float/bfloat16 tạo thêm quantized representation. Field byte và bit là kiểu vector đầu vào riêng; chúng không được tự động quantize theo cùng cơ chế.

### 7.2. Không tự cast float sang byte

Nếu model trả float vector, không cast từng giá trị sang integer để tiết kiệm RAM. Việc cast tùy tiện làm mất scale và thông tin của embedding. Hãy dùng quantization mà Elasticsearch hỗ trợ hoặc một pipeline quantization được thiết kế, đánh giá và quản lý rõ ràng.

Dùng `element_type: byte` khi embedding/pipeline thực sự tạo vector byte theo hợp đồng đã định; mỗi giá trị và query vector phải là số nguyên trong phạm vi [-128, 127].

## 8. So sánh int8, int4 và BBQ

| Chiến lược | Biểu diễn index | Mức giảm RAM gần đúng so với float không quantize | Đánh đổi chất lượng thường gặp |
| --- | --- | ---: | --- |
| int8 | 8 bit mỗi chiều | Khoảng 4x | Mất mát nhỏ nhất trong ba loại |
| int4 | 4 bit mỗi chiều | Khoảng 8x | Mất mát lớn hơn int8 |
| BBQ | 1 bit mỗi chiều | Khoảng 32x | Mất mát lớn hơn, thường cần oversampling/rescoring |

Các tỷ lệ là hướng dẫn so sánh từ tài liệu Elastic; chúng mô tả phần vector representation phục vụ search, không phải tổng RAM của cả cluster. Graph, metadata và workload khác vẫn cần tài nguyên.

### 8.1. int8

int8 lượng tử hóa mỗi chiều thành một byte. Đây thường là điểm bắt đầu hợp lý khi muốn giảm memory nhưng vẫn giữ recall gần với float vector.

### 8.2. int4

int4 dùng nửa byte cho mỗi chiều. Nó nén mạnh hơn int8 nhưng có thể làm thay đổi thứ tự các neighbor nhiều hơn. Mapping int4 yêu cầu số dimensions chẵn.

### 8.3. BBQ

Better Binary Quantization (BBQ) biểu diễn chiều vector bằng bit. Đây là lựa chọn nén mạnh cho corpus lớn. BBQ yêu cầu số dimensions lớn hơn 64 theo các ràng buộc được tài liệu hóa; cần kiểm tra phiên bản Elasticsearch cụ thể.

BBQ có các biến thể như `bbq_hnsw` và `bbq_disk`. BBQ HNSW dùng graph; DiskBBQ dùng chiến lược phân cụm để truy vấn với working set nhỏ hơn trong một số workload.

### 8.4. DiskBBQ và điều kiện phiên bản/license

`bbq_disk` có yêu cầu hỗ trợ theo phiên bản và subscription của Elastic Stack. Theo tài liệu Elastic Stack hiện hành, tính năng này yêu cầu Enterprise subscription. Trước khi chọn, xác minh license và phiên bản cluster. Không giả định một mapping chạy được trên mọi bản Elasticsearch hoặc mọi gói triển khai.

DiskBBQ có thể dùng `visit_percentage` để điều chỉnh tỷ lệ vector/cluster được thăm khi search. Tăng tỷ lệ thường cải thiện recall nhưng tăng latency. Khi `visit_percentage` khác 0, tham số này điều khiển ngân sách truy vấn của DiskBBQ thay cho `num_candidates` theo semantics hiện hành.

## 9. Chọn chiến lược theo workload

| Tình huống | Điểm bắt đầu để benchmark | Lý do |
| --- | --- | --- |
| Corpus vừa, RAM đủ và ưu tiên recall | float/HNSW hoặc int8 HNSW | Giữ chất lượng tốt, vận hành đơn giản |
| Corpus lớn, cần giảm RAM rõ rệt | int8 HNSW | Mức nén vừa phải, thường ít mất recall |
| RAM hạn chế, chấp nhận tuning kỹ | int4 HNSW | Nén mạnh hơn int8 |
| Corpus rất lớn, cần nén mạnh | BBQ HNSW | Working set nhỏ, cần đo recall |
| Corpus lớn hơn khả năng RAM HNSW | DiskBBQ nếu phiên bản/license hỗ trợ | Có thể truy vấn với một phần dữ liệu được cache |

Đây là các điểm bắt đầu, không phải quy tắc cứng. Kết quả phụ thuộc model, corpus, phân bố vector, filter, số shard, segment và query traffic.

## 10. Khai báo mapping cho các index benchmark

Để so sánh công bằng, tạo các index riêng nhưng dùng cùng corpus, cùng embedding và cùng mapping metadata. Chỉ thay chiến lược vector index.

### 10.1. Float HNSW làm baseline không quantize

```http
PUT /knowledge-vectors-float
{
  "mappings": {
    "properties": {
      "document_id": {
        "type": "keyword"
      },
      "tenant_id": {
        "type": "keyword"
      },
      "content": {
        "type": "text"
      },
      "embedding": {
        "type": "dense_vector",
        "element_type": "float",
        "dims": 768,
        "index": true,
        "similarity": "cosine",
        "index_options": {
          "type": "hnsw"
        }
      }
    }
  }
}
```

Chỉ định `hnsw` tường minh để benchmark baseline không bị thay đổi do default quantization của phiên bản.

### 10.2. int8 HNSW

```http
PUT /knowledge-vectors-int8
{
  "mappings": {
    "properties": {
      "document_id": {
        "type": "keyword"
      },
      "tenant_id": {
        "type": "keyword"
      },
      "content": {
        "type": "text"
      },
      "embedding": {
        "type": "dense_vector",
        "element_type": "float",
        "dims": 768,
        "index": true,
        "similarity": "cosine",
        "index_options": {
          "type": "int8_hnsw"
        }
      }
    }
  }
}
```

### 10.3. int4 HNSW

```http
PUT /knowledge-vectors-int4
{
  "mappings": {
    "properties": {
      "document_id": {
        "type": "keyword"
      },
      "tenant_id": {
        "type": "keyword"
      },
      "content": {
        "type": "text"
      },
      "embedding": {
        "type": "dense_vector",
        "element_type": "float",
        "dims": 768,
        "index": true,
        "similarity": "cosine",
        "index_options": {
          "type": "int4_hnsw"
        }
      }
    }
  }
}
```

768 là số chẵn nên đáp ứng điều kiện dimensions của int4.

### 10.4. BBQ HNSW

```http
PUT /knowledge-vectors-bbq
{
  "mappings": {
    "properties": {
      "document_id": {
        "type": "keyword"
      },
      "tenant_id": {
        "type": "keyword"
      },
      "content": {
        "type": "text"
      },
      "embedding": {
        "type": "dense_vector",
        "element_type": "float",
        "dims": 768,
        "index": true,
        "similarity": "cosine",
        "index_options": {
          "type": "bbq_hnsw"
        }
      }
    }
  }
}
```

### 10.5. DiskBBQ

Nếu cluster hỗ trợ `bbq_disk` theo phiên bản và license:

```http
PUT /knowledge-vectors-diskbbq
{
  "mappings": {
    "properties": {
      "document_id": {
        "type": "keyword"
      },
      "tenant_id": {
        "type": "keyword"
      },
      "content": {
        "type": "text"
      },
      "embedding": {
        "type": "dense_vector",
        "element_type": "float",
        "dims": 768,
        "index": true,
        "similarity": "cosine",
        "index_options": {
          "type": "bbq_disk"
        }
      }
    }
  }
}
```

Nếu cluster không hỗ trợ DiskBBQ, bỏ cấu hình này khỏi benchmark. Không diễn giải lỗi license hoặc version như lỗi dữ liệu embedding.

### 10.6. Kiểm tra mapping sau khi tạo

```http
GET /knowledge-vectors-int8/_mapping
GET /knowledge-vectors-int4/_mapping
GET /knowledge-vectors-bbq/_mapping
```

Xác minh dimensions, similarity và index options thực tế. Không chỉ dựa vào cấu hình gửi lên; kiểm tra mapping đã lưu trên cluster.

### 10.7. Index lab 4 chiều cho các request minh họa

Các request kNN và exact scoring ở phần sau dùng vector bốn chiều để ví dụ ngắn và dễ đọc. Tạo hai index lab tương ứng:

```http
PUT /knowledge-vectors-int8-lab
{
  "mappings": {
    "properties": {
      "document_id": { "type": "keyword" },
      "tenant_id": { "type": "keyword" },
      "content": { "type": "text" },
      "embedding": {
        "type": "dense_vector",
        "dims": 4,
        "index": true,
        "similarity": "cosine",
        "index_options": { "type": "int8_hnsw" }
      }
    }
  }
}

PUT /knowledge-vectors-float-lab
{
  "mappings": {
    "properties": {
      "document_id": { "type": "keyword" },
      "tenant_id": { "type": "keyword" },
      "content": { "type": "text" },
      "embedding": {
        "type": "dense_vector",
        "dims": 4,
        "index": true,
        "similarity": "cosine",
        "index_options": { "type": "hnsw" }
      }
    }
  }
}
```

Nạp dữ liệu mẫu giống nhau vào hai index lab:

```http
PUT /knowledge-vectors-int8-lab/_doc/doc-01
{
  "document_id": "doc-01",
  "tenant_id": "tenant-a",
  "content": "Tai nghe chống ồn cho văn phòng",
  "embedding": [0.90, 0.10, 0.20, 0.05]
}

PUT /knowledge-vectors-int8-lab/_doc/doc-02
{
  "document_id": "doc-02",
  "tenant_id": "tenant-a",
  "content": "Loa Bluetooth cho phòng khách",
  "embedding": [0.82, 0.18, 0.15, 0.10]
}

PUT /knowledge-vectors-float-lab/_doc/doc-01
{
  "document_id": "doc-01",
  "tenant_id": "tenant-a",
  "content": "Tai nghe chống ồn cho văn phòng",
  "embedding": [0.90, 0.10, 0.20, 0.05]
}

PUT /knowledge-vectors-float-lab/_doc/doc-02
{
  "document_id": "doc-02",
  "tenant_id": "tenant-a",
  "content": "Loa Bluetooth cho phòng khách",
  "embedding": [0.82, 0.18, 0.15, 0.10]
}
```

Khi benchmark index 768 chiều ở các mục mapping, query vector phải có đủ 768 phần tử.

Để minh họa DiskBBQ, tạo index lab 65 chiều nếu cluster hỗ trợ tính năng theo phiên bản và license:

```http
PUT /knowledge-vectors-diskbbq-lab
{
  "mappings": {
    "properties": {
      "embedding": {
        "type": "dense_vector",
        "dims": 65,
        "index": true,
        "similarity": "cosine",
        "index_options": { "type": "bbq_disk" }
      }
    }
  }
}
```

Index một vector mẫu 65 chiều trước khi chạy query DiskBBQ:

```http
PUT /knowledge-vectors-diskbbq-lab/_doc/doc-01
{
  "embedding": [0.01, 0.02, 0.03, 0.04, 0.05, 0.06, 0.07, 0.08, 0.09, 0.10, 0.11, 0.12, 0.13, 0.01, 0.02, 0.03, 0.04, 0.05, 0.06, 0.07, 0.08, 0.09, 0.10, 0.11, 0.12, 0.13, 0.01, 0.02, 0.03, 0.04, 0.05, 0.06, 0.07, 0.08, 0.09, 0.10, 0.11, 0.12, 0.13, 0.01, 0.02, 0.03, 0.04, 0.05, 0.06, 0.07, 0.08, 0.09, 0.10, 0.11, 0.12, 0.13, 0.01, 0.02, 0.03, 0.04, 0.05, 0.06, 0.07, 0.08, 0.09, 0.10, 0.11, 0.12, 0.13]
}
```

## 11. Query quantized vector và rescoring

Quantization có thể làm giảm recall vì candidate generation dùng vector đã nén. Rescoring lấy thêm candidate, sau đó tính lại score bằng vector gốc cho nhóm candidate đó.

Ví dụ kNN với oversampling:

```http
POST /knowledge-vectors-int8-lab/_search
{
  "size": 10,
  "knn": {
    "field": "embedding",
    "query_vector": [0.12, -0.08, 0.31, 0.04],
    "k": 10,
    "num_candidates": 200,
    "rescore_vector": {
      "oversample": 2.0
    },
    "filter": [
      {
        "term": {
          "tenant_id": "tenant-a"
        }
      }
    ]
  },
  "_source": [
    "document_id",
    "content"
  ]
}
```

Request dùng index lab bốn chiều ở mục 10.7. Khi truy vấn index 768 chiều ở mục 10.2, query vector phải có đủ 768 giá trị do cùng embedding model tạo ra.

### 11.1. Oversampling hoạt động thế nào?

Nếu `k = 10` và `oversample = 2.0`, hệ thống có thể lấy thêm candidate để rescoring, sau đó xếp hạng lại bằng raw vector và trả top 10. Số candidate thực tế còn phụ thuộc query và các giới hạn của Elasticsearch.

### 11.2. Rescoring không khôi phục candidate đã bị bỏ qua

Rescoring chỉ sắp xếp lại các candidate đã được retrieval tìm thấy. Nếu neighbor đúng không lọt vào candidate set, rescoring không thể tự tạo lại kết quả đó.

Vì vậy cần đo cả:

- Candidate recall trước rescoring.
- Recall sau rescoring.
- Latency tăng thêm do oversampling.
- Tài nguyên và disk read khi raw vectors được dùng để chấm điểm.

### 11.3. Không dùng một oversample cho mọi model

Compression mạnh hơn thường cần oversampling nhiều hơn để phục hồi recall, nhưng cũng tăng latency và công việc rescoring. Thử nhiều mức trên query set thật và chọn theo SLO.

## 12. Điều chỉnh query-time candidate

Với HNSW, `num_candidates` điều khiển số candidate được xem xét trên mỗi shard/segment theo cách triển khai của phiên bản. Tăng candidate thường cải thiện recall nhưng tăng latency và CPU.

Ví dụ:

```http
POST /knowledge-vectors-int8-lab/_search
{
  "size": 10,
  "knn": {
    "field": "embedding",
    "query_vector": [0.12, -0.08, 0.31, 0.04],
    "k": 10,
    "num_candidates": 300
  }
}
```

### 12.1. Chọn candidate theo dữ liệu

Thử một dải giá trị tăng dần, ví dụ 50, 100, 200 và 300, nếu chúng phù hợp với k và giới hạn phiên bản. Đo recall và latency ở từng mức. Không mặc định candidate lớn nhất là tốt nhất.

### 12.2. DiskBBQ dùng visit_percentage

Với DiskBBQ, có thể điều khiển lượng dữ liệu được thăm bằng `visit_percentage`:

```http
POST /knowledge-vectors-diskbbq-lab/_search
{
  "size": 10,
  "knn": {
    "field": "embedding",
    "query_vector": [0.01, 0.02, 0.03, 0.04, 0.05, 0.06, 0.07, 0.08, 0.09, 0.10, 0.11, 0.12, 0.13, 0.01, 0.02, 0.03, 0.04, 0.05, 0.06, 0.07, 0.08, 0.09, 0.10, 0.11, 0.12, 0.13, 0.01, 0.02, 0.03, 0.04, 0.05, 0.06, 0.07, 0.08, 0.09, 0.10, 0.11, 0.12, 0.13, 0.01, 0.02, 0.03, 0.04, 0.05, 0.06, 0.07, 0.08, 0.09, 0.10, 0.11, 0.12, 0.13, 0.01, 0.02, 0.03, 0.04, 0.05, 0.06, 0.07, 0.08, 0.09, 0.10, 0.11, 0.12, 0.13],
    "k": 10,
    "visit_percentage": 3
  }
}
```

Vector query có 65 thành phần, khớp mapping lab 65 chiều. Tỷ lệ lớn hơn thường thăm nhiều dữ liệu hơn, cải thiện recall nhưng tăng latency. Nếu cấu hình `visit_percentage` khác 0, không giả định `num_candidates` còn điều khiển cùng ngân sách truy vấn.

## 13. Dimensions là một nút giảm chi phí

Chi phí raw vector và phép tính similarity tăng gần tuyến tính theo dimensions. Nếu giảm từ 1024 xuống 512 chiều, raw vector float32 và số phép nhân/cộng cho mỗi lần so sánh giảm xấp xỉ một nửa.

Tuy nhiên, giảm dimensions có thể làm giảm khả năng phân biệt ngữ nghĩa. Chỉ dùng output dimension nhỏ hơn nếu model hỗ trợ, hoặc dùng dimensionality reduction đã được fit và kiểm chứng.

### 13.1. Không cắt vector tùy tiện

Không lấy 512 phần tử đầu của vector 768 chiều chỉ để giảm memory. Các chiều không được sắp xếp theo mức độ quan trọng đơn giản như vậy. Việc cắt tùy tiện có thể phá hỏng vector space.

### 13.2. Matryoshka và output dimensions

Một số embedding model được huấn luyện để hỗ trợ nhiều kích thước vector, chẳng hạn Matryoshka representation. Khi nhà cung cấp hỗ trợ, dùng đúng cơ chế rút gọn được mô tả và đánh giá lại chất lượng retrieval.

### 13.3. PCA và transform riêng

PCA có thể giảm chiều nhưng cần fit transform trên dữ liệu phù hợp. Áp dụng cùng transform cho document vectors và query vectors. Lưu phiên bản transform và benchmark trên tập query chưa dùng để fit.

## 14. Element type và dung lượng raw

Ngoài quantization của index, element type ảnh hưởng dung lượng raw vector:

| Element type | Raw bytes/dimension | Khi cân nhắc |
| --- | ---: | --- |
| float | 4 | Model trả float32 và cần giữ precision gốc |
| bfloat16 | 2 | Chấp nhận độ chính xác bfloat16, muốn giảm raw storage |
| byte | 1 | Pipeline đã tạo embedding byte có scale/range xác định |
| bit | 1/8 | Biểu diễn nhị phân và metric/operation tương thích |

### 14.1. bfloat16

bfloat16 lưu mỗi chiều bằng hai byte. Khi index float vào field bfloat16, Elasticsearch làm tròn về độ chính xác bfloat16. Giá trị đọc lại có thể hơi khác giá trị đầu vào.

Đo chất lượng retrieval sau khi chuyển đổi; đừng chỉ dựa trên việc dung lượng giảm một nửa.

### 14.2. byte

Với `element_type: byte`, giá trị vector và query vector phải là số nguyên trong phạm vi byte có dấu mà Elasticsearch hỗ trợ. Dùng khi model hoặc pipeline quantization tạo sẵn vector byte có hợp đồng rõ ràng.

### 14.3. bit

Bit vector dùng biểu diễn nhị phân. Không thể đưa float embedding thông thường vào field bit mà không có bước biến đổi và metric phù hợp. Đánh giá như một representation khác, không xem nó là float vector nén tự động.

## 15. Dung lượng _source và payload indexing

Vector có nhiều chiều làm document JSON lớn. Có hai vấn đề riêng:

- Payload truyền từ ứng dụng đến Elasticsearch.
- Dung lượng lưu trữ và dữ liệu trả về khi search.

Một số phiên bản Elasticsearch hỗ trợ nhập dense vector bằng Base64-encoded binary string, giúp giảm kích thước JSON payload so với mảng float. Cách này giảm chi phí truyền và parse request, không tự động loại bỏ raw vector storage hoặc quantized index storage.

### 15.1. Tránh trả vector trong mọi search response

Ứng dụng thường chỉ cần document ID, title, content và metadata; không cần trả lại hàng trăm hoặc hàng nghìn giá trị embedding. Dùng source filtering hoặc fields phù hợp để tránh payload không cần thiết.

### 15.2. Exclude vector khỏi _source theo phiên bản

Các phiên bản mới có setting chuyên biệt để loại vector khỏi `_source` và hỗ trợ rehydrate cho các thao tác như reindex/recovery. Khả năng mặc định và setting cụ thể thay đổi theo phiên bản.

Nếu cần loại vector khỏi _source, ưu tiên cơ chế vector-aware được phiên bản cluster hỗ trợ. Không tùy tiện dùng generic _source.excludes mà chưa kiểm tra ảnh hưởng đến reindex, update và recovery.

### 15.3. Không nhầm payload nhỏ với index nhỏ

Base64 có thể giảm request bytes. Exclude vector khỏi response có thể giảm network bytes. Quantization giảm working set search. Đây là ba tác động khác nhau, không thay thế lẫn nhau.

## 16. Segment, refresh và merge ảnh hưởng hiệu năng

Mỗi segment có thể mang cấu trúc vector riêng. Khi index liên tục và refresh thường xuyên, nhiều segment nhỏ được tạo ra. Search cần thăm nhiều cấu trúc hơn và merge phải xử lý vector graph.

Các nguyên tắc:

- Tránh tạo quá nhiều segment nhỏ.
- Bulk index theo batch phù hợp.
- Theo dõi merge và segment count.
- Tránh chạy reindex nặng cùng lúc với search latency-sensitive nếu có thể.
- Không force merge tùy tiện trên index đang phục vụ traffic.

### 16.1. Bulk indexing ban đầu

Với đợt nạp dữ liệu lớn mà chưa mở search traffic, có thể cân nhắc tạm tăng hoặc tắt refresh theo kế hoạch ingest, sau đó bật lại và kiểm tra segment. Chỉ áp dụng khi ứng dụng chấp nhận dữ liệu chưa searchable trong giai đoạn đó.

### 16.2. Re-embedding model

Khi đổi embedding model, thường cần re-embed corpus. Tạo index version mới và nạp dữ liệu mới giúp tránh cập nhật hàng loạt document trên index đang phục vụ search. Sau khi benchmark đạt yêu cầu, chuyển alias hoặc routing sang index mới.

## 17. Shard và replica trong sizing vector

Shard chia corpus thành các phần để phân phối trên data nodes. Replica tạo thêm bản sao cho khả năng chịu lỗi và tăng năng lực đọc.

Khi sizing:

1. Tính tổng số document có vector.
2. Chọn số primary shard và tính số vector trung bình trên mỗi shard.
3. Ước tính raw, quantized và index structure trên từng shard.
4. Nhân số bản sao để ước tính disk cluster-wide.
5. Kiểm tra shard copies phân bố trên từng node.
6. Dành headroom cho merge, recovery và tăng trưởng.

### 17.1. Quá nhiều shard có thể làm search nặng hơn

Nhiều shard và segment làm tăng số cấu trúc vector cần tìm kiếm và hợp nhất. Chia shard quá nhỏ không tự động giúp vector search nhanh hơn.

### 17.2. Replica không làm giảm tổng dữ liệu cần lưu

Replica giúp phân tải search và sẵn sàng khi node gặp sự cố, nhưng mỗi replica vẫn giữ bản sao dữ liệu và vector index. Tính disk và off-heap working set theo shard copy thực tế.

### 17.3. Phân bố shard trên node

Không chỉ tính tổng RAM cluster. Một node có thể nhận nhiều shard vector hơn các node khác. Kiểm tra allocation và dung lượng theo node để tránh một node bị thiếu filesystem cache trong khi node khác còn dư.

## 18. Benchmark phải dùng embedding và query đại diện

Benchmark trên vector ngẫu nhiên chỉ kiểm tra được một phần hiệu năng kỹ thuật. Nó không cho biết semantic retrieval có còn hữu ích với người dùng thật hay không.

Một benchmark tốt cần:

- Corpus thực tế hoặc bản sao đã ẩn danh có cùng phân bố.
- Embedding được tạo từ đúng model và pipeline production.
- Query đại diện theo ngôn ngữ, độ dài và ý định người dùng.
- Tập relevance judgments do người đánh giá hoặc hệ thống đánh giá đáng tin cậy tạo.
- Filter thực tế như tenant, category, language và permission.
- Tỷ lệ document thiếu vector và phân bố số vector theo shard giống production.

### 18.1. Tách hai câu hỏi đánh giá

**ANN recall:** approximate kNN có tìm được các neighbor mà exact vector search tìm thấy không?

**Semantic relevance:** các document được trả về có thực sự hữu ích cho câu hỏi không?

Recall so với exact baseline đo chất lượng thuật toán ANN. nDCG/MRR hoặc đánh giá con người đo mức liên quan nghiệp vụ. Một cấu hình có recall cao so với exact vector ranking vẫn có thể có semantic relevance kém nếu model embedding hoặc chunking chưa tốt.

## 19. Tạo exact baseline

Để đo ANN recall, cần một kết quả tham chiếu từ exact scoring trên cùng tập dữ liệu, cùng metric và cùng filter.

Ví dụ dùng `script_score` trên tập document đã lọc:

```http
POST /knowledge-vectors-float-lab/_search
{
  "size": 10,
  "query": {
    "script_score": {
      "query": {
        "term": {
          "tenant_id": "tenant-a"
        }
      },
      "script": {
        "source": "cosineSimilarity(params.query_vector, 'embedding') + 1.0",
        "params": {
          "query_vector": [0.12, -0.08, 0.31, 0.04]
        }
      }
    }
  },
  "_source": [
    "document_id"
  ]
}
```

Request dùng index lab bốn chiều ở mục 10.7 để minh họa exact scoring. Khi tạo baseline cho corpus production, query vector phải có đúng dimensions của index và cùng model với document vectors.

### 19.1. Exact scoring tốn tài nguyên

`script_score` phải tính similarity trên mọi document trong tập query chọn. Dùng nó trên corpus lớn có thể rất tốn kém. Có thể tạo benchmark subset đại diện, chạy exact baseline offline hoặc dùng công cụ evaluation phù hợp phiên bản cluster.

### 19.2. Cùng metric và filter

Baseline và ANN phải dùng cùng model, query vector, similarity metric, tenant filter, permission filter và tập document. Nếu các điều kiện khác nhau, phép so sánh recall không còn hợp lệ.

### 19.3. Không nhầm exact vector neighbors với nhãn relevance

Exact baseline trả top-k theo metric embedding. Nó không phải “đáp án đúng” do con người xác nhận. Cần thêm relevance judgments nếu muốn đánh giá chất lượng tìm kiếm theo nghiệp vụ.

## 20. Các chỉ số cần đo

| Chỉ số | Ý nghĩa | Dùng để trả lời |
| --- | --- | --- |
| Recall@k | Tỷ lệ exact top-k xuất hiện trong approximate top-k | ANN có bỏ sót neighbor không? |
| Precision@k | Tỷ lệ kết quả top-k được đánh giá liên quan | Kết quả đầu có hữu ích không? |
| MRR | Reciprocal rank của kết quả liên quan đầu tiên | Kết quả tốt đầu tiên xuất hiện sớm không? |
| nDCG@k | Chất lượng thứ hạng có xét mức độ liên quan | Ranking có ưu tiên kết quả tốt hơn không? |
| p50 latency | Thời gian ở trung vị | Trải nghiệm thông thường |
| p95/p99 latency | Đuôi phân bố thời gian | SLO khi tải cao |
| QPS/throughput | Số query xử lý mỗi giây | Khả năng phục vụ |
| CPU và page-cache hit | Tài nguyên tìm kiếm | Node có bị nghẽn không? |
| Off-heap vector size | Working set vector index | Có vừa filesystem cache không? |
| Disk usage | Dung lượng dữ liệu và cấu trúc | Cần bao nhiêu storage? |
| Indexing throughput | Vector được index mỗi giây | Nạp corpus mất bao lâu? |
| Merge/recovery time | Chi phí vận hành | Cluster phục hồi và bảo trì ra sao? |

### 20.1. Công thức Recall@k

Nếu exact top-k là tập `E` và approximate top-k là tập `A`:

\[
Recall@k = \frac{|A \cap E|}{k}
\]

Ví dụ exact top 10 và approximate trả đúng 8 document trong tập đó thì Recall@10 bằng 0.8.

### 20.2. Đo p95 và p99

Không chỉ đo latency trung bình. Một cấu hình có average tốt nhưng p99 rất cao có thể làm trải nghiệm người dùng không ổn định. Đo cả tải thấp, tải mục tiêu và tải đỉnh.

### 20.3. Đo trong điều kiện cache khác nhau

Chạy riêng warm-cache và cold-cache nếu ứng dụng có thể trải qua restart hoặc cache eviction. Không so sánh một cấu hình đã warm với cấu hình vừa restart rồi kết luận cấu hình thứ hai chậm hơn.

## 21. Thiết kế thí nghiệm có kiểm soát

Để so sánh quantization, giữ cố định mọi yếu tố ngoài cấu hình đang kiểm tra.

Giữ nguyên:

- Cùng corpus và số document.
- Cùng model, version, preprocessing và chunking.
- Cùng query vector và query set.
- Cùng dimensions và similarity.
- Cùng shard count, replica count và hardware.
- Cùng filter selectivity.
- Cùng số request đồng thời và thời gian warm-up.
- Cùng refresh/merge state khi đo.

Thay đổi lần lượt:

1. Index type: float HNSW, int8, int4, BBQ.
2. Query candidate: num_candidates hoặc visit_percentage.
3. Oversample/rescore.
4. Số dimensions nếu model hỗ trợ.
5. Shard/segment strategy sau khi đã có baseline.

Không thay đồng thời dimensions, metric, quantization và candidate count trong một lần thử; sẽ khó biết yếu tố nào làm chất lượng hoặc latency thay đổi.

## 22. Quy trình benchmark từ đầu đến cuối

Một quy trình có thể thực hiện theo các bước:

### Bước 1 — Chốt dữ liệu và phiên bản

Ghi lại phiên bản Elasticsearch, license, model ID/version, dimensions, số vector, số shard, replica, element type và mapping.

### Bước 2 — Tạo baseline

Tạo index float/HNSW hoặc exact-scoring baseline. Lưu top-k cho mỗi query và relevance judgments nếu có.

### Bước 3 — Tạo index quantized

Tạo index riêng cho int8, int4 hoặc BBQ. Index cùng vector gốc và metadata. Kiểm tra lỗi Bulk API và document count.

### Bước 4 — Warm up

Chạy tập query warm-up trước khi đo. Tách số liệu cold start và warm cache nếu cả hai đều quan trọng.

### Bước 5 — Quét candidate và oversample

Với HNSW, thử num_candidates theo dải phù hợp. Với quantized vector, thử thêm rescore_vector. Với DiskBBQ, thử visit_percentage nếu tính năng được hỗ trợ.

### Bước 6 — Đo quality và performance

Với mỗi cấu hình, lưu Recall@k, nDCG/MRR, p50/p95/p99, QPS, CPU, off-heap size, disk usage và indexing throughput.

### Bước 7 — Lặp lại

Chạy nhiều lần với cùng workload và cùng trạng thái cluster. Báo cáo median/percentile và độ dao động, không chọn cấu hình từ một lần chạy đơn lẻ.

### Bước 8 — Chọn cấu hình và kiểm tra tải đồng thời

Chạy thử với traffic hỗn hợp: search, ingest, refresh, merge và replica recovery nếu đó là hoạt động production. Cấu hình đạt latency trong benchmark search-only vẫn có thể chậm khi cluster đang ingest lớn.

## 23. Quan sát tài nguyên bằng Elasticsearch APIs

Kiểm tra vector field statistics:

```http
GET /knowledge-vectors-int8/_stats?filter_path=indices.*.primaries.dense_vector
```

Response có thể cung cấp số lượng vector và thống kê kích thước các cấu trúc vector/off-heap tùy phiên bản.

Kiểm tra segment:

```http
GET /_cat/segments/knowledge-vectors-int8?v
```

Kiểm tra node stats:

```http
GET /_nodes/stats/fs,indices,os,process
```

Các API này giúp quan sát index, segment, filesystem và node. Đối chiếu với metric hệ điều hành và monitoring của cluster để biết filesystem cache có đủ hay không.

### 23.1. Đọc off_heap statistics

Tùy phiên bản, vector stats có thể hiển thị các kích thước như:

- Tổng off-heap vector index.
- Raw vector file size.
- Quantized vector file size.
- HNSW graph size.
- DiskBBQ centroid/cluster size.

Không giả định mọi phiên bản trả đúng cùng tên field. Đọc response thực tế của cluster và đối chiếu API docs theo phiên bản.

### 23.2. Theo dõi segment count

Mỗi segment có thể chứa vector structure riêng. Nếu segment count tăng nhanh, kiểm tra refresh interval, ingest pattern và merge backlog. Đừng force merge để chữa mọi vấn đề vì merge lớn có thể tiêu tốn disk I/O và CPU.

### 23.3. Dùng profile có mục đích

Search Profile API giúp phân tích thành phần thời gian query nhưng bản thân profiling tạo thêm overhead. Dùng để chẩn đoán, không lấy kết quả profile làm latency benchmark đại diện cho traffic bình thường.

### 23.4. Thu thập benchmark từ Java/Spring Data

Có thể xây benchmark harness bằng Elasticsearch Java API Client hoặc lớp truy cập đang dùng trong Spring Data Elasticsearch. Điều quan trọng là harness phải gửi cùng request shape và cùng query set như workload production.

Pseudocode:

```java
for (BenchmarkQuery query : querySet) {
    long startedAt = System.nanoTime();

    SearchResponse<KnowledgeChunk> response =
        executeKnnSearch(query.vector(), k, candidateCount, trustedFilters);

    long elapsedNanos = System.nanoTime() - startedAt;
    latencyHistogram.record(elapsedNanos);
    resultCollector.record(query.id(), response.hits());
}
```

Đây là pseudocode, không phải API builder cụ thể của một phiên bản client. Trong harness thật, thêm warm-up, concurrency có kiểm soát, timeout, retry policy và ghi nhận lỗi. Dùng histogram để tính percentile; không lấy trung bình của các batch percentile để suy ra p95 toàn bộ.

## 24. Chọn cấu hình theo ngân sách và SLO

Có thể dùng bảng quyết định ban đầu:

| Ưu tiên | Cấu hình nên thử | Điều phải xác minh |
| --- | --- | --- |
| Recall cao, corpus vừa | float/HNSW hoặc int8 | RAM, latency và quality |
| Giảm RAM, ít mất recall | int8 HNSW | Recall@k và p95 |
| Giảm RAM mạnh hơn | int4 HNSW | Mức giảm recall và rescoring |
| Nén tối đa cho corpus lớn | BBQ HNSW | Recall, oversampling, latency |
| Working set lớn hơn RAM | DiskBBQ nếu khả dụng | visit_percentage, page cache, disk latency |
| Corpus nhỏ hoặc filter rất chọn lọc | Exact scoring/flat phù hợp | CPU và latency exhaustive |
| Muốn giảm raw vector disk | bfloat16 nếu model/pipeline chấp nhận | Chất lượng sau rounding |

Cấu hình tốt nhất là cấu hình đáp ứng ngưỡng relevance và SLO trong ngân sách, không phải cấu hình có compression ratio lớn nhất.

## 25. Lab: so sánh quantization trên dữ liệu thực

Mục tiêu là so sánh một baseline float với các chiến lược quantized.

### Chuẩn bị

- Chọn một tập corpus đại diện, ví dụ 100.000 đến 1.000.000 document có embedding thật.
- Dùng cùng model/version và dimensions.
- Chuẩn bị ít nhất vài trăm query đại diện cho traffic.
- Tạo exact top-k baseline cho query set.
- Xác định filter và quyền truy cập giống production.

### Bài A — Tạo các index

Tạo index float, int8, int4 và BBQ theo mục 10. Nếu cluster không hỗ trợ một loại, ghi rõ version/license và bỏ cấu hình đó.

### Bài B — Index cùng dữ liệu

Bulk index cùng document ID, metadata và vector gốc vào từng index. Xác minh:

- Document count bằng nhau.
- Vector dimensions bằng nhau.
- Model version giống nhau.
- Không có lỗi item trong Bulk API.

### Bài C — Chạy query cố định

Chạy cùng query vector và cùng filter trên từng index. Bắt đầu với cùng k và candidate budget phù hợp.

### Bài D — Bật rescoring

Với quantized index, thử nhiều mức oversample. So sánh Recall@k trước và sau rescoring cùng latency tăng thêm.

### Bài E — Đo tài nguyên

Lưu vector stats, segment count, disk size, node memory, CPU và indexing throughput.

### Bài F — Thử tải đồng thời

Chạy search cùng ingest/refresh giống workload production. Kiểm tra p95/p99 và recall khi cluster có cạnh tranh tài nguyên.

### Bài G — Tổng hợp

| Index | Compression | Recall@10 | nDCG@10 | p95 ms | p99 ms | QPS | Off-heap | Disk |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Float/HNSW | none | … | … | … | … | … | … | … |
| int8/HNSW | int8 | … | … | … | … | … | … | … |
| int4/HNSW | int4 | … | … | … | … | … | … | … |
| BBQ/HNSW | BBQ | … | … | … | … | … | … | … |

Điền số đo thực tế. Không lấy con số sizing lý thuyết ở mục 6 làm kết quả benchmark.

## 26. Những lỗi thường gặp

| Lỗi | Vì sao sai | Cách xử lý |
| --- | --- | --- |
| Coi disk size là RAM cần thiết | Disk gồm raw vectors và nhiều cấu trúc không nhất thiết phải cache toàn bộ | Tính off-heap working set riêng |
| Cộng vector bytes vào JVM heap | Vector files dùng filesystem cache/off-heap | Theo dõi heap và OS page cache riêng |
| Nghĩ quantization giảm disk | Raw vector vẫn được giữ; quantized copy làm disk tăng | Tính raw + quantized + graph |
| Nhân replica vào RAM một cách mù quáng | Shard copies được phân bố theo node | Tính từng node theo allocation thực tế |
| Chỉ đo average latency | Không thấy tail latency | Đo p50/p95/p99 |
| Dùng vector random để kết luận relevance | Không đại diện embedding và query thật | Benchmark với model output và query thực |
| So sánh khác model hoặc metric | Kết quả không còn kiểm soát biến | Giữ model, dimensions và similarity cố định |
| Tăng num_candidates vô hạn | Tăng CPU và latency | Quét dải candidate và chọn theo SLO |
| Rescore với oversample quá lớn | Tốn thời gian đọc raw vector và tính lại score | Đo recall gain trên mỗi mức oversample |
| Nghĩ rescoring phục hồi mọi neighbor | Rescore chỉ xếp hạng lại candidate đã tìm được | Cải thiện candidate recall trước |
| Cast float sang byte thủ công | Mất scale và sai embedding | Dùng quantization hỗ trợ hoặc byte embedding được thiết kế |
| Giảm dimensions bằng cách cắt vector | Làm hỏng vector space | Dùng model hỗ trợ dimension reduction hoặc transform đã đánh giá |
| Tạo quá nhiều segment nhỏ | Nhiều graph/segment cần được search | Tối ưu ingest, refresh và merge |
| Preload mọi vector file | Có thể đẩy working set cần thiết ra khỏi cache | Chỉ preload file cần thiết theo loại index |
| Force merge liên tục | Tốn I/O, CPU và disk headroom | Để merge policy hoạt động, chỉ can thiệp có lý do |
| Bỏ qua version/license | Mapping và default quantization thay đổi | Kiểm tra docs theo cluster đang chạy |

## 27. Checklist trước khi đưa vector search vào production

- [ ] Đếm số document thực sự có vector cho từng field.
- [ ] Xác nhận model ID/version và dimensions.
- [ ] Tính raw vector bytes theo element type.
- [ ] Ước tính HNSW graph hoặc DiskBBQ structure.
- [ ] Tính quantized copy và raw vector disk.
- [ ] Nhân disk theo số replica.
- [ ] Tính off-heap working set theo từng data node.
- [ ] Dành headroom cho filesystem cache, JVM, merge và workload khác.
- [ ] Chọn index type phù hợp phiên bản và license.
- [ ] Xác nhận điều kiện dimensions của int4/BBQ.
- [ ] Giữ raw float vectors nếu cần rescoring/reindex.
- [ ] Đo recall trước và sau rescoring.
- [ ] Benchmark candidate/visit budget và oversample.
- [ ] Dùng query set và relevance judgments đại diện.
- [ ] Đo Recall@k, nDCG/MRR, p95/p99, QPS và ingest throughput.
- [ ] Kiểm tra shard allocation và segment count.
- [ ] Thử search đồng thời với ingest/merge.
- [ ] Theo dõi vector stats, disk, filesystem cache và node metrics.
- [ ] Có kế hoạch reindex khi đổi model, dimensions hoặc quantization strategy.
- [ ] Ghi lại phiên bản Elasticsearch, mapping, model và benchmark configuration.

## 28. Câu hỏi tự kiểm tra

1. Raw vector storage được tính theo dimensions và element type như thế nào?
2. Một triệu vector float32 768 chiều cần bao nhiêu raw bytes?
3. Disk usage khác off-heap RAM ở điểm nào?
4. Vì sao vector search cần filesystem cache?
5. JVM heap có phải nơi chứa toàn bộ HNSW graph không?
6. HNSW graph ảnh hưởng memory và disk ra sao?
7. Tham số m ảnh hưởng cấu trúc graph thế nào?
8. int8, int4 và BBQ khác nhau ra sao về compression và recall?
9. Vì sao quantization có thể giảm RAM nhưng tăng disk?
10. Vì sao Elasticsearch giữ raw vectors sau quantization?
11. Oversampling và rescoring phối hợp như thế nào?
12. Rescoring có khôi phục candidate đã bị bỏ qua không?
13. Khi nào dùng byte element type?
14. Vì sao không cast float embedding sang byte tùy tiện?
15. Dimensions giảm có ảnh hưởng semantic relevance không?
16. Số shard và replica ảnh hưởng sizing thế nào?
17. Nhiều segment nhỏ ảnh hưởng approximate kNN ra sao?
18. Recall@k khác nDCG@k thế nào?
19. Vì sao cần exact baseline và relevance judgments?
20. Cần đo p95/p99 thay vì chỉ average latency vì sao?
21. num_candidates và visit_percentage khác nhau thế nào?
22. Cần kiểm tra gì khi chọn DiskBBQ?
23. Vì sao phải benchmark với traffic ingest/search đồng thời?
24. Những metric nào giúp quyết định cấu hình production?

**Ghi nhớ:** Sizing vector search cần tách raw disk, quantized copy, index structure và off-heap working set. Quantization int8, int4 và BBQ có thể giảm đáng kể RAM nhưng vẫn giữ raw vectors trên disk và có thể làm recall giảm. Hãy dùng exact baseline, query set thật và relevance judgments để đo chất lượng; đồng thời đo p95/p99, throughput, disk, page cache, ingest và merge. Chọn cấu hình đáp ứng SLO với chi phí chấp nhận được, rồi xác minh lại trên đúng phiên bản và license Elasticsearch đang triển khai.

## Tài liệu tham khảo

- [Dense vector field type — Elasticsearch Reference](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/dense-vector)
- [Tune approximate kNN search — Elastic production guidance](https://www.elastic.co/docs/deploy-manage/production-guidance/optimize-performance/approximate-knn-search)
- [Optimize approximate kNN search performance and accuracy — Elastic Docs](https://www.elastic.co/docs/solutions/search/vector/knn/optimize-performance-accuracy)
- [Better Binary Quantization (BBQ) — Elasticsearch Reference](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/bbq)
- [Evaluate kNN search settings — Elasticsearch API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-knn-eval)

Các default, loại index, giới hạn dimensions và điều kiện license có thể thay đổi theo phiên bản. Luôn xác nhận tài liệu khớp với cluster trước khi triển khai.
